"""Course KB interface for the aigen model, backed by this repo's course_kb/.

Provides what model.py uses as `kb` (it was generated against a standalone
course_kb.py with the same interface):

    get_cids()            course ids in the KB
    get_kb_for_cid(cid)   the Course for cid (or None), with requisite ASTs,
                          credits (int, or [min, max]) and offered_terms
    CREDIT_LIMIT          max credits per semester
    And, Or, Not, Major, Taken, Coregister, Passed, ...   requisite AST classes

Data: course_kb/kb_cse_degree.json (requisites, credits) and
course_kb/course_offered.csv (offered terms, 1-4 = winter, spring, summer, fall).
"""

import json
import re
from collections import namedtuple
from functools import cache
from pathlib import Path

from course_kb.build_kb import ASTDecoder
from course_kb.course_kb import (  # noqa: F401  (re-exported for model.py)
  CREDIT_LIMIT,
  And,
  B_or_higher,
  B_plus_or_higher,
  C_or_higher,
  Coregister,
  D_or_higher,
  Expr,
  LogicalExpr,
  Major,
  MathPlacement,
  Not,
  Or,
  Passed,
  Permission,
  Requirement,
  Standing,
  Taken,
  UnsupportedRequirement,
  read_course_offered,
)
from course_kb.course_kb import Course as _KBCourse

KB_DIR = Path(__file__).resolve().parents[2] / "course_kb"
KB_JSON_PATH = KB_DIR / "kb_cse_degree.json"
OFFERED_CSV_PATH = KB_DIR / "course_offered.csv"

## the KB's Course, plus the terms it is offered in
Course = namedtuple("Course", _KBCourse._fields + ("offered_terms",))


def load_kb(path=KB_JSON_PATH, offered_path=OFFERED_CSV_PATH) -> list[Course]:
  """Load the JSON KB into a list of Course namedtuples with requisite ASTs,
  each with its offered_terms from course_offered.csv (empty if not listed).
  Lines starting with // are treated as comments and stripped before parsing."""
  path = Path(path)
  if not path.is_absolute() and not path.exists():
    path = KB_DIR / path
  with path.open(encoding="utf-8") as f:
    text = re.sub(r"^\s*//.*$", "", f.read(), flags=re.MULTILINE)
  offered = read_course_offered(str(offered_path))
  return [
    Course(*c, offered_terms=sorted(offered.get(c.id, ())))
    for c in json.loads(text, cls=ASTDecoder)
  ]


## the default KB by course id, loaded once
@cache
def _kb_by_id() -> dict[str, Course]:
  return {c.id: c for c in load_kb()}


def get_kb_for_cid(cid: str) -> Course | None:
  """The Course for course id cid in the default KB, or None if it is not there."""
  return _kb_by_id().get(cid)


def get_cids() -> set[str]:
  """The course ids in the default KB."""
  return set(_kb_by_id())
