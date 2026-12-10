"""Runner for the aigen CP-SAT model, with the same interface as
ortools_version.planner_spec.plan_courses, so it can be benchmarked alongside
OR-Tools and clingo (benchmarks/run_bm.py):

    checked, planned, metrics = plan_courses(taken, check=False,
                                             start_sem=(2024, 3), end_sem=(2028, 4))

  taken     iterable of Taken(id, credits, grade, when, where) records
  checked   {item: (satisfied, witness)} for each degree requirement, plus
            "degree": (satisfied, []); from python_version's checker run on
            taken + plan, i.e. an independent check of what the model produced
  planned   {course id: (year, term)} for each planned course ({} in check mode)
  metrics   solver stats; "user_time_s" / "wall_time_s" as in planner_spec

check=True asks whether `taken` alone meets the degree: the model is solved
with no new courses allowed. In plan mode, planned courses are limited to
start_sem..end_sem, inside the model's own window (after the last semester
taken, up to 10 years). The model treats standing as met, drops permission,
placement and unsupported requisites, and takes major as CSE, so *student_reqs
is accepted for compatibility and ignored.
"""

import contextlib
import io
import time

from ortools.sat.python import cp_model

from ortools_version.aigen import model as aigen

with contextlib.redirect_stdout(io.StringIO()):  ## the module runs its tests on import
  import python_version.cs_reqs_2024 as checker

Taken = aigen.Taken

DEFAULT_TIME_LIMIT_S = 600  ## same as clingo's run_clingo default


def check_degree(courses):
  """python_version's per-requirement check of a set of Taken records."""
  checker.w.clear()  ## its witness dict is global; drop witnesses from earlier calls
  with contextlib.redirect_stdout(io.StringIO()):
    return checker.degree_reqs({checker.Taken(*c) for c in courses})


def _metrics(solver, status, build_s, objective):
  return {
    "status": solver.status_name(status),
    "objective": objective,
    "conflicts": solver.num_conflicts,
    "branches": solver.num_branches,
    "booleans": solver.num_booleans,
    "wall_time_s": round(solver.wall_time, 3),
    "user_time_s": round(solver.user_time, 3),
    "det_time": solver.response_proto.deterministic_time,
    "build_time_s": round(build_s, 3),
  }


def print_schedule(plan):
  by_sem = {}
  for c in plan:
    by_sem.setdefault(c.when, []).append(c)
  print(f"New courses to take ({len(plan)}):")
  for (yr, sn), cs in sorted(by_sem.items()):
    total = sum(c.credits for c in cs)
    names = ", ".join(f"{c.id} ({c.grade})" for c in sorted(cs))
    print(f"  year:{yr} semester:{sn} ({total} cr): {names}")


def plan_courses(
  taken,
  *student_reqs,
  must_exclude=frozenset(),
  must_include=frozenset(),
  check=False,
  start_sem=(1, 1),
  end_sem=None,
  debug_print=False,
  time_limit=DEFAULT_TIME_LIMIT_S,
  num_workers=0,  ## 0 = all cores; 1 = deterministic, comparable timings
):
  given = {Taken(*c) for c in taken}
  model = cp_model.CpModel()

  start = time.perf_counter()
  ok, plan_vars = aigen.build(model, given, frozenset(must_include), frozenset(must_exclude))
  if isinstance(ok, bool):
    ok = model.new_constant(int(ok))
  model.add(ok == 1)
  ## plan: {cid: (selected, slot, credits, grade)}; slot i >= 1 is terms[i - 1], 0 = not taken
  planned_vars, terms = plan_vars
  if check:
    for selected, *_ in planned_vars.values():  ## no new courses: a check of `taken` alone
      model.add(selected == 0)
  else:
    allowed = [
      i for i, t in enumerate(terms, 1)
      if t >= tuple(start_sem) and (end_sem is None or t <= tuple(end_sem))
    ]
    for selected, slot, *_ in planned_vars.values():
      if allowed:  ## terms are sorted, so the allowed ones are a range of slots
        model.add(slot >= allowed[0]).only_enforce_if(selected)
        model.add(slot <= allowed[-1]).only_enforce_if(selected)
      else:
        model.add(selected == 0)
  build_s = time.perf_counter() - start

  solver = cp_model.CpSolver()
  solver.parameters.max_time_in_seconds = time_limit
  solver.parameters.num_workers = num_workers
  status = solver.solve(model)
  found = status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
  objective = solver.objective_value if found and model.has_objective() else None
  metrics = _metrics(solver, status, build_s, objective)

  plan = aigen.extract(solver, plan_vars) if found and not check else set()
  checked = check_degree(given | plan)
  metrics["model_satisfied"] = found  ## the aigen model's own verdict
  metrics["checker_degree"] = checked["degree"][0]

  if debug_print:
    print(f"Status: {metrics['status']}")
    if plan:
      print_schedule(plan)
  if found != checked["degree"][0]:
    print(
      f"aigen: model says {'satisfied' if found else 'not satisfied'} "
      f"({metrics['status']}) but python_version's checker says degree={checked['degree'][0]}"
    )
  if not found and not check:
    print("No solution:", metrics["status"])

  planned = {c.id: c.when for c in plan}
  return checked, planned, metrics
