from collections import namedtuple
from itertools import chain, combinations  ## for pow

from ortools_version.aigen.kb_load import (
  CREDIT_LIMIT,
  And,
  Coregister,
  Expr,
  Major,
  MathPlacement,
  Not,
  Or,
  Passed,
  Permission,
  Standing,
  UnsupportedRequirement,
  get_cids,
  get_kb_for_cid,
)
from ortools_version.aigen.kb_load import (
  Taken as TakenReq,
)  ## the requirement taken(cid), not a taken course


## power set of set s ## overriding python pow(base, exponents, modulus)
def pow(s):  ## take set s, return set of tuples each for a subset of s
  t = list(s)
  return set(chain.from_iterable(combinations(t, r) for r in range(len(t) + 1)))


# Grading and the Grading System


def C_or_higher(grade):
  return grade in {"A", "A-", "B+", "B", "B-", "C+", "C"}


# The term "letter grade" refers to A through F and in certain
# circumstances to S grades.

# The following grades are not calculated into the g.p.a.:
# P, NC, NR, R, S, U, W.  ## Also I.
# For the purpose of determining grade point average, grades are assigned
# point values as follows:
grade_points = {
  "A": 4.00,
  "A-": 3.67,
  "B+": 3.33,
  "B": 3.00,
  "B-": 2.67,
  "C+": 2.33,
  "C": 2.00,
  "C-": 1.67,
  "D+": 1.33,
  "D": 1.00,
  "F": 0.00,
  "I/F": 0.00,
  "Q": 0.00,
}


# Calculate the Quality Points for each course by multiplying the Point value
# of the grade by the total number of Credits for the course:
def GPA(weighted_grades):  ## list of (credits, grade) pairs
  weighted_sum = sum(
    grade_points[g] * cr for (cr, g) in weighted_grades if g in grade_points
  )
  sum_of_weights = sum(cr for (cr, g) in weighted_grades if g in grade_points)
  return weighted_sum / sum_of_weights if sum_of_weights != 0 else 0


## whether a course id is upper-division, i.e., 300-level or above
def upper_division(course_id):
  return int(course_id[4:]) >= 300


## a course taken, e.g., Taken('CSE 114', 4, 'A', (2024, 2), 'SB')
Taken = namedtuple("Taken", ["id", "credits", "grade", "when", "where"])

# Requirements for the Major and Minor in Computer Science (CSE)

## Each _req function below returns whether a requirement in 1-10 is satisfied.
## taken/taken_ids is the set of courses/ids taken (req 7-8);
## passed/passse_ids is those with of C or higher (requirements 1-6 and 9-10).

# 1. Required Introductory Courses
prog = {"CSE 114", "CSE 214", "CSE 216"}
prog2 = {"CSE 160", "CSE 161", "CSE 260", "CSE 261"}  ## Honors
dmath = {"CSE 215"}
dmath2 = {"CSE 150"}  # Honors
sys = {"CSE 220"}
intro_courses = prog | prog2 | dmath | dmath2 | sys


def intro_req(passed_ids):
  return (
    (prog <= passed_ids or prog2 <= passed_ids)
    and (dmath <= passed_ids or dmath2 <= passed_ids)
    and sys <= passed_ids
  )


# 2. Required Advanced Courses
theory = {"CSE 303"}
theory2 = {"CSE 350"}  # Honors
algo = {"CSE 373"}
algo2 = {"CSE 385"}  # Honors
other = {"CSE 310", "CSE 316", "CSE 320", "CSE 416"}
adv_courses = theory | theory2 | algo | algo2 | other


def adv_req(passed_ids):
  return (
    (theory <= passed_ids or theory2 <= passed_ids)
    and (algo <= passed_ids or algo2 <= passed_ids)
    and other <= passed_ids
  )


# 3. Computer Science Electives  ## simpler than 2025
#
# Four upper-division technical CSE electives, each of which must carry at
# least three credits. Technical electives do not include teaching practica
# (CSE 475), the senior honors project (CSE 495, 496), and courses
# designated as non-technical in the course description (such as CSE 301).
elect_exclude = {"CSE 475", "CSE 495", "CSE 300", "CSE 301", "CSE 312"}


def elect_courses(passed):
  return {
    c
    for c in passed
    if c.id[:3] == "CSE"
    and upper_division(c.id)
    and c.credits >= 3
    and c.id not in adv_courses | elect_exclude
  }


def elect_req(passed):
  return len(elect_courses(passed)) >= 4


# 4. AMS 151, AMS 161 Applied Calculus I, II
calc = {"AMS 151", "AMS 161"}
calc2 = {"MAT 125", "MAT 126", "MAT 127"}
calc3 = {"MAT 131", "MAT 132"}


def calc_req(passed_ids):
  return calc <= passed_ids or calc2 <= passed_ids or calc3 <= passed_ids


# 5. One of the following
alg = {"MAT 211"}
alg2 = {"AMS 210"}


def alg_req(passed_ids):
  return alg <= passed_ids or alg2 <= passed_ids


# 6. Both of the following
fmath = {"AMS 301"}
sta = {"AMS 310"}
sta2 = {"AMS 311"}


def sta_req(passed_ids):
  return fmath <= passed_ids and (sta <= passed_ids or sta2 <= passed_ids)


# 7. At least one of the following natural science lecture/laboratory
# combinations:
bio = {"BIO 201", "BIO 204"}
bio2 = {"BIO 202", "BIO 204"}
bio3 = {"BIO 203", "BIO 204"}
che = {"CHE 131", "CHE 133"}
che2 = {"CHE 152", "CHE 154"}
phy = {"PHY 126", "PHY 133"}
phy2 = {"PHY 131", "PHY 133"}
phy3 = {"PHY 141", "PHY 133"}
sci_combs = [bio, bio2, bio3, che, che2, phy, phy2, phy3]

# 8. Additional natural science courses selected from above and following list:
#
# Note: The courses selected in 7 and 8 must carry at least 9 credits.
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


## courses in courses that are in a combination of 7 or in the list of 8
def sci_courses(courses):
  return {c for c in courses if c.id in set().union(*sci_combs) | sci_more}


def sci_req(taken):  ### subsumes sci_comb_req
  taken_combs = [
    {c for c in taken if c.id in comb}
    for comb in sci_combs
    if comb <= {c.id for c in taken}
  ]
  ## courses in 8 are "selected from above and following list": the extras
  ## may come from any combination of 7, not only from sci_more
  return any(
    sum(c.credits for c in t | set(s)) >= 9
    and GPA([(cr, g) for (_, cr, g, _, _) in t | set(s)]) >= 2.0
    for t in taken_combs
    for s in pow(sci_courses(taken) - t)
  )


# 9. Professional Ethics
ethics_courses = {"CSE 312"}


def ethics_req(passed_ids):
  return ethics_courses <= passed_ids


# 10. Upper-Division Writing Requirement
writing_courses = {"CSE 300"}


def writing_req(passed_ids):
  return writing_courses <= passed_ids


## this is at the top of the section on the webpage:
# The major in Computer Science leads to the Bachelor of Science degree.
# Completion of the major requires approximately 80 credits.  ### todo: count
# At least 24 credits from items 1 to 3 below, and at least 18 credits from
# items 2 and 3, must be completed at Stony Brook.
def credits_at_SB(taken):
  elect_ids = {c.id for c in elect_courses(taken)}
  items123_credits = sum(
    c.credits
    for c in taken
    if c.where == "SB"
    if c.id in intro_courses | adv_courses | elect_ids
  )
  items23_credits = sum(
    c.credits
    for c in taken
    if c.where == "SB"
    if c.id in adv_courses | elect_ids
  )
  return items123_credits >= 24 and items23_credits >= 18


## each course is taken at most once
def one_attempt_per_course(taken):
  return len({c.id for c in taken}) == len(taken)


# Grading
#
# All courses taken to satisfy Requirements 1 through 10 must be taken for
# a letter grade.  ### always true if the two below are true
# The courses in Requirements 1-6, 9, and 10 must be passed with a letter
# grade of C or higher.  ### assume to be: The courses *taken to satisfy* Req...
# The grade point average for the courses in Requirements 7 and 8 must be
# at least 2.00.  ### assume to be: The courses *taken to satisfy* Req...
## merged with 7 and 8; otherwise, not correct if as assumed.


## whether the taken courses satisfy all requirements for BS major in CSE
def degree_requirements(taken: set):
  passed = {c for c in taken if C_or_higher(c.grade)}
  passed_ids = {c.id for c in passed}
  print("one_attempt_per_course:", one_attempt_per_course(taken))
  print("intro:", intro_req(passed_ids))
  print("adv:  ", adv_req(passed_ids))
  print("elect:", elect_req(passed))
  print("calc: ", calc_req(passed_ids))
  print("alg:  ", alg_req(passed_ids))
  print("sta:  ", sta_req(passed_ids))
  print("sci:  ", sci_req(taken))
  print("ethics: ", ethics_req(passed_ids))
  print("writing:", writing_req(passed_ids))
  print("credits_at_SB:", credits_at_SB(taken))
  return (
    one_attempt_per_course(taken)
    and intro_req(passed_ids)
    and adv_req(passed_ids)
    and elect_req(passed)
    and calc_req(passed_ids)
    and alg_req(passed_ids)
    and sta_req(passed_ids)
    and sci_req(taken)
    and ethics_req(passed_ids)
    and writing_req(passed_ids)
    and credits_at_SB(taken)
  )


## Checks on plan


## focusing on CSE major
def major(major_name):
  return major_name == "CSE"


## whether grade is min_grade or higher; grades without points (P, S, W, ...) are not
def grade_at_least(grade, min_grade):
  return (
    grade in grade_points and grade_points[grade] >= grade_points[min_grade]
  )


## which semesters, relative to the course being checked, a requirement may use
def before(c, of):
  return c.when < of.when


def same(c, of):
  return c.when == of.when


def up_to(c, of):
  return c.when <= of.when


## window for each requisite field of a Course; advisory fields are not checked
WINDOW = {
  "prereq": before,
  "coreq": same,
  "pre_or_coreq": up_to,
  "anti_req": before,
}


## courses in full with id cid, other than of itself, taken within window
def taken_in(cid, of, full, window):
  return [c for c in full if c.id == cid and c is not of and window(c, of)]


## whether expr holds for course of, given full: all courses taken or planned.
## An unsupported requirement (placement exam, free text the KB can't express)
## or a permission is dropped, as if it were not written: it returns None, which
## And, Or and Not leave out, so in an Or it is not an option, and in an And it
## is no condition. A requirement with nothing left after dropping holds.
def eval(expr: Expr | None, of, full: set, window):
  match expr:
    case None:  ## no requirement
      return True

    case And(operands=ops):
      vals = [v for v in (eval(op, of, full, window) for op in ops) if v is not None]
      return all(vals) if vals else None

    case Or(operands=ops):
      vals = [v for v in (eval(op, of, full, window) for op in ops) if v is not None]
      return any(vals) if vals else None

    case Not(negated_expr=e):
      v = eval(e, of, full, window)
      return None if v is None else not v

    ## also C_or_higher, B_or_higher, ...: subclasses of Passed
    case Passed(course_id=cid, min_grade=g):
      return any(
        grade_at_least(c.grade, g) for c in taken_in(cid, of, full, window)
      )

    case TakenReq(arguments=(cid,)):
      return bool(taken_in(cid, of, full, window))

    ## same semester, whatever the field
    case Coregister(arguments=(cid,)):
      return bool(taken_in(cid, of, full, same))

    case Major(arguments=(name,)):
      return major(name)

    case Standing():  ## assumed to be met
      return True

    case Permission() | MathPlacement() | UnsupportedRequirement():  ## dropped
      return None

    case _:
      raise TypeError(f"not a requirement: {expr!r}")


## whether every requisite of course of holds; a course not in the kb has none,
## and a requisite that is dropped entirely (None) holds
def reqs_sat(of, full):
  kb = get_kb_for_cid(of.id)
  return kb is None or all(
    eval(getattr(kb, field), of, full, window) is not False
    for field, window in WINDOW.items()
  )


## Domain of a planned course

WHERE = {"SB", "OTHER"}  ## Stony Brook, as in credits_at_SB, or elsewhere


## credit amounts a course can be taken for: an int, or [min, max] inclusive
def credit_options(kb):
  if isinstance(kb.credits, int):
    return {kb.credits}
  lo, hi = kb.credits
  return set(range(lo, hi + 1))


## whether a planned course c lies in the domain: a kb course, for credits it
## offers, in a term it is offered, with a grade that has points, SB or OTHER
def in_domain(c):
  kb = get_kb_for_cid(c.id)
  return (
    c.id in get_cids()
    and c.credits in credit_options(kb)
    and c.when[1] in kb.offered_terms
    and c.grade in grade_points
    and c.where in WHERE
  )


## Timing of the plan

START_SEM = (
  2022,
  1,
)  ## when nothing is taken, the plan starts after this semester
MAX_YEARS_AHEAD = (
  10  ## plan at most this many years after the last semester taken
)


## whether every planned course is after the last semester taken (START_SEM if
## nothing is taken), and at most MAX_YEARS_AHEAD years after it
def in_time(plan, taken):
  last = max((c.when for c in taken), default=START_SEM)
  end = (last[0] + MAX_YEARS_AHEAD, last[1])
  return all(last < c.when <= end for c in plan)


## whether each semester of the plan has at most CREDIT_LIMIT credits
def within_credit_limit(plan):
  return all(
    sum(c.credits for c in plan if c.when == when) <= CREDIT_LIMIT
    for when in {c.when for c in plan}
  )


## whether every included course id is in full and no excluded one is (so none
## is taken already, and no id can be both included and excluded)
def must_sat(full, must_include, must_exclude):
  full_ids = {c.id for c in full}
  return must_include <= full_ids and not (must_exclude & full_ids)


## whether plan, on top of taken, satisfies everything
def check(plan, taken, must_include=frozenset(), must_exclude=frozenset()):
  full = taken | plan
  return (
    must_sat(full, set(must_include), set(must_exclude))
    and all(in_domain(c) for c in plan)
    and in_time(plan, taken)
    and within_credit_limit(plan)
    and all(reqs_sat(c, full) for c in plan)
    and degree_requirements(full)
  )


## to be minimized in order
def to_minimize(full):
  return (
    max(c.when for c in full),  ## fewest semesters
    len(full),  ## fewest courses
    sum(grade_points.get(c.grade, 0) for c in full),  ## lowest grades needed;
    ## grades without points (P, S, W, ...) count as 0
  )


def test():
  done = {  ## already taken
    (2022, 4): ["CSE 114", "MAT 131", "WRT 102"],
    (2023, 2): ["CSE 214", "CSE 215", "MAT 132"],
    (2023, 4): [
      "CSE 213",
      "CSE 216",
      "CSE 220",
      "AMS 210",
      "PHY 131",
      "PHY 133",
    ],
  }
  planned = {  ## the plan to check; at most CREDIT_LIMIT credits a semester
    (2024, 2): ["CSE 303", "CSE 316", "CSE 320", "AMS 301", "PHY 132"],
    (2024, 4): [
      "CSE 310",
      "CSE 373",
      "CSE 355",
      "CSE 360",
      "AMS 310",
    ],  # electives
    (2025, 2): ["CSE 300", "CSE 351", "CSE 353", "CSE 361"],  # electives
    (2025, 4): ["CSE 312", "CSE 352", "AST 203"],  # elective, science
    (2026, 2): ["CSE 416"],
  }

  ## a course taken with an A at Stony Brook, for its credits in the kb
  def course(cid, when):
    kb = get_kb_for_cid(cid)
    return Taken(cid, kb.credits if kb else 4, "A", when, "SB")

  taken = {course(cid, when) for when, cids in done.items() for cid in cids}
  plan = {course(cid, when) for when, cids in planned.items() for cid in cids}
  print("check:", check(plan, taken))
  print("stats:", to_minimize(plan | taken))
  print("must include CSE 416:", check(plan, taken, must_include={"CSE 416"}))
  print("must exclude CSE 416:", check(plan, taken, must_exclude={"CSE 416"}))


if __name__ == "__main__":
  test()
