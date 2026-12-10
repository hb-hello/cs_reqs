"""CP-SAT planner for the 2024 CSE requirements."""

from collections import namedtuple

from ortools.sat.python import cp_model
from ortools_version.aigen import kb_load as kb

Taken = namedtuple("Taken", "id credits grade when where")
POINTS = dict(
  zip(
    "A A- B+ B B- C+ C C- D+ D F I/F Q".split(),
    (400, 367, 333, 300, 267, 233, 200, 167, 133, 100, 0, 0, 0),
  )
)

prog = {"CSE 114", "CSE 214", "CSE 216"}
prog2 = {"CSE 160", "CSE 161", "CSE 260", "CSE 261"}
dmath = {"CSE 215"}
dmath2 = {"CSE 150"}
sys = {"CSE 220"}
intro_courses = prog | prog2 | dmath | dmath2 | sys
theory = {"CSE 303"}
theory2 = {"CSE 350"}
algo = {"CSE 373"}
algo2 = {"CSE 385"}
other = {"CSE 310", "CSE 316", "CSE 320", "CSE 416"}
adv_courses = theory | theory2 | algo | algo2 | other
elect_exclude = {"CSE 475", "CSE 495", "CSE 300", "CSE 301", "CSE 312"}
calc = {"AMS 151", "AMS 161"}
calc2 = {"MAT 125", "MAT 126", "MAT 127"}
calc3 = {"MAT 131", "MAT 132"}
alg = {"MAT 211"}
alg2 = {"AMS 210"}
fmath = {"AMS 301"}
sta = {"AMS 310"}
sta2 = {"AMS 311"}
bio = {"BIO 201", "BIO 204"}
bio2 = {"BIO 202", "BIO 204"}
bio3 = {"BIO 203", "BIO 204"}
che = {"CHE 131", "CHE 133"}
che2 = {"CHE 152", "CHE 154"}
phy = {"PHY 126", "PHY 133"}
phy2 = {"PHY 131", "PHY 133"}
phy3 = {"PHY 141", "PHY 133"}
sci_combs = [bio, bio2, bio3, che, che2, phy, phy2, phy3]
sci_more = {
  "AST 203",
  "AST 205",
  "CHE 132",
  "CHE 321",
  "CHE 322",
  "CHE 331",
  "CHE 332",
  "GEO 102",
  "GEO 103",
  "GEO 112",
  "GEO 123",
  "GEO 122",
  "PHY 125",
  "PHY 127",
  "PHY 132",
  "PHY 134",
  "PHY 142",
  "PHY 251",
  "PHY 252",
}
ethics_courses = {"CSE 312"}
writing_courses = {"CSE 300"}


def build(model: cp_model.CpModel, given, must_include=(), must_exclude=()):
  # source: check, in_time. Zero denotes history (or an absent course).
  given = set(given)
  history = {c.id: c for c in given}
  last = max((c.when for c in given), default=(2022, 1))
  end = (last[0] + 10, last[1])
  catalog = {cid: kb.get_kb_for_cid(cid) for cid in sorted(kb.get_cids())}
  terms = sorted(
    {
      (year, t)
      for year in range(last[0], end[0] + 1)
      for course in catalog.values()
      for t in course.offered_terms
      if last < (year, t) <= end
    }
  )
  ok = model.new_bool_var("check")

  def literal(condition, opposite, name):
    b = model.new_bool_var(name)
    model.add(condition).only_enforce_if(b)
    model.add(opposite).only_enforce_if(~b)
    return b

  def combine(values, all_needed):
    values = list(values)
    b = model.new_bool_var("all" if all_needed else "any")
    if all_needed:
      model.add_min_equality(b, values)
    else:
      model.add_max_equality(b, values)
    return b

  def require(condition):
    model.add(condition).only_enforce_if(ok)

  # source: one_attempt_per_course, in_domain, within_credit_limit
  require(len(history) == len(given))
  present, time, credits, grade, passed = {}, {}, {}, {}, {}
  intervals, demands, plan = [], [], {}
  max_credits = {}
  for cid in sorted(history.keys() | catalog.keys()):
    if cid in history:
      c = history[cid]
      present[cid], time[cid] = 1, 0
      max_credits[cid] = c.credits
      credits[cid], grade[cid] = c.credits, POINTS.get(c.grade, -1)
    else:
      course = catalog[cid]
      selected = present[cid] = model.new_bool_var(cid)
      slots = [
        i for i, (_, t) in enumerate(terms, 1) if t in course.offered_terms
      ]
      slot = time[cid] = model.new_int_var_from_domain(
        cp_model.Domain.from_values([0, *slots]), cid + " term"
      )
      model.add(slot >= 1).only_enforce_if(selected)
      model.add(slot == 0).only_enforce_if(~selected)
      bounds = course.credits
      lo, hi = (bounds, bounds) if isinstance(bounds, int) else bounds
      max_credits[cid] = hi
      cr = credits[cid] = model.new_int_var(0, hi, cid + " credits")
      model.add(cr >= lo * selected)
      model.add(cr <= hi * selected)
      intervals.append(
        model.new_optional_fixed_size_interval_var(slot, 1, selected, cid)
      )
      demands.append(cr)
      g = grade[cid] = model.new_int_var_from_domain(
        cp_model.Domain.from_values(sorted(set(POINTS.values()))),
        cid + " grade",
      )
      model.add(g <= 400 * selected)
      plan[cid] = (selected, slot, cr, g)
    # source: C_or_higher
    passed[cid] = literal(grade[cid] >= 200, grade[cid] < 200, cid + " passed")
  model.add_cumulative(intervals, demands, kb.CREDIT_LIMIT)

  # source: must_sat
  for cid in must_include:
    require(present.get(cid, 0) == 1)
  for cid in must_exclude:
    require(present.get(cid, 0) == 0)

  # source: eval, major, taken_in, before, same, up_to, grade_at_least
  def evaluate(expr, owner, field):
    if expr is None:
      return 1
    if isinstance(expr, (kb.And, kb.Or)):
      vals = [evaluate(op, owner, field) for op in expr.operands]
      vals = [v for v in vals if v is not None]
      return combine(vals, isinstance(expr, kb.And)) if vals else None
    if isinstance(expr, kb.Not):
      v = evaluate(expr.negated_expr, owner, field)
      return None if v is None else 1 - v
    if isinstance(expr, kb.Major):
      return int(tuple(expr.arguments) == ("CSE",))
    if isinstance(expr, kb.Standing):
      return 1
    if isinstance(
      expr, (kb.Permission, kb.MathPlacement, kb.UnsupportedRequirement)
    ):
      return None
    cid = expr.course_id if isinstance(expr, kb.Passed) else expr.arguments[0]
    if cid == owner or cid not in present:
      return 0
    a, b = time[cid], time[owner]
    if field == "coreq" or isinstance(expr, kb.Coregister):
      window = literal(a == b, a != b, "same")
    elif field == "pre_or_coreq":
      window = literal(a <= b, a > b, "up_to")
    else:
      window = literal(a < b, a >= b, "before")
    vals = [present[cid], window]
    if isinstance(expr, kb.Passed):
      threshold = POINTS[expr.min_grade]
      vals.append(
        literal(
          grade[cid] >= threshold, grade[cid] < threshold, "minimum grade"
        )
      )
    return combine(vals, True)

  # source: reqs_sat
  for cid in plan:
    for field in ("prereq", "coreq", "pre_or_coreq", "anti_req"):
      value = evaluate(getattr(catalog[cid], field), cid, field)
      if value is not None:
        model.add(value == 1).only_enforce_if([ok, present[cid]])

  # source: degree_requirements, intro_req, adv_req, calc_req, alg_req,
  # sta_req, ethics_req, writing_req
  def alternatives(groups, flags):
    return combine(
      (combine((flags.get(cid, 0) for cid in group), True) for group in groups),
      False,
    )

  for groups in (
    [prog, prog2],
    [dmath, dmath2],
    [sys],
    [theory, theory2],
    [algo, algo2],
    [other],
    [calc, calc2, calc3],
    [alg, alg2],
    [fmath],
    [sta, sta2],
    [ethics_courses],
    [writing_courses],
  ):
    require(alternatives(groups, passed) == 1)

  # source: elect_courses, upper_division, elect_req, credits_at_SB
  electives, upper_credits, intro_credits = [], [], []
  for cid, cr in credits.items():
    at_sb = cid not in history or history[cid].where == "SB"
    if (
      cid.startswith("CSE")
      and int(cid[4:]) >= 300
      and cid not in adv_courses | elect_exclude
    ):
      eligible = literal(cr >= 3, cr < 3, "elective credits")
      electives.append(combine([eligible, passed[cid]], True))
      if at_sb:
        counted = model.new_int_var(0, max_credits[cid], "SB elective credits")
        model.add_multiplication_equality(counted, [eligible, cr])
        upper_credits.append(counted)
    elif at_sb and cid in adv_courses:
      upper_credits.append(cr)
    elif at_sb and cid in intro_courses:
      intro_credits.append(cr)
  require(sum(electives) >= 4)
  require(sum(upper_credits) >= 18)
  require(sum(upper_credits + intro_credits) >= 24)

  # source: sci_courses, sci_req, pow, GPA. Choose the counted subset.
  science, hours, graded_hours, surplus = {}, [], [], []
  for cid in sorted((set.union(*sci_combs) | sci_more) & present.keys()):
    use = science[cid] = model.new_bool_var(cid + " counts for science")
    model.add(use <= present[cid])
    cr = credits[cid]
    limit = max_credits[cid]
    counted = model.new_int_var(0, limit, "science credits")
    model.add_multiplication_equality(counted, [use, cr])
    hours.append(counted)
    if cid in history and history[cid].grade not in POINTS:
      continue
    graded_hours.append(counted)
    quality = model.new_int_var(0, 400 * limit, "quality points")
    model.add_multiplication_equality(quality, [counted, grade[cid]])
    surplus.append(quality - 200 * counted)
  require(alternatives(sci_combs, science) == 1)
  require(sum(hours) >= 9)
  require(sum(graded_hours) >= 1)
  require(sum(surplus) >= 0)

  # source: to_minimize. Each multiplier dominates all lower-priority variation.
  latest = model.new_int_var(0, len(terms), "last semester")
  model.add_max_equality(latest, list(time.values()))
  n = len(plan)
  model.minimize(
    (latest * (n + 1) + sum(present.values())) * (400 * n + 1)
    + sum(grade[cid] for cid in plan)
  )
  return ok, (plan, terms)


def extract(solver, plan_vars):
  plan, terms = plan_vars
  labels = {value: label for label, value in POINTS.items()}
  labels[0] = "F"
  return {
    Taken(
      cid,
      solver.value(cr),
      labels[solver.value(g)],
      terms[solver.value(slot) - 1],
      "SB",
    )
    for cid, (selected, slot, cr, g) in plan.items()
    if solver.value(selected)
  }
