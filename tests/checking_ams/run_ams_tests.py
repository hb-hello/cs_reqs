import inspect
import io
import importlib
from contextlib import redirect_stdout, redirect_stderr, nullcontext
from pathlib import Path
from pprint import pformat
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

# ── adapters ─────────────────────────────────────────────────────────────────

def check_python(taken):
    import python_version.ams_reqs as checker
    from python_version.ams_reqs import degree_reqs
    return degree_reqs(taken)

# ── runner ───────────────────────────────────────────────────────────────────

def collect_tests():
    modules = []
    for path in sorted(Path(__file__).parent.glob('ams_test_cases*.py')):
        module_name = f"tests.checking_ams.{path.stem}"
        print(module_name)
        modules.append(importlib.import_module(module_name))

    tests = []
    for module in modules:
        module_tests = [
            (f"{module.__name__.split('.')[-1]}.{name}", func)
            for name, func in inspect.getmembers(module, inspect.isfunction)
            if name.startswith('test_')
        ]
        tests.extend(sorted(module_tests))
    return tests


ALL_TESTS = collect_tests()

APPROACHES = {
    'python':  check_python,
}

def _wit_mismatch(req, exp_bool, exp_wits, got_wits, skip_wit, subset_only):
    # treat witnesses as sets (order doesn't matter).
    # - subset_only (clingo): expected must be a subset of returned; engine may
    #   legitimately return additional witnesses.
    # - default: require set equality.
    if req in skip_wit or not exp_bool or not exp_wits:
        return False
    if subset_only:
        return not (set(exp_wits) <= set(got_wits))
    return set(exp_wits) != set(got_wits)

def run_one(label, check_fn, verbose=False):
    # clingo: uses credits as the witness for credits_at_SB (skip wit check there);
    skip_wit = {'credits_at_SB'} if label == 'clingo' else set()
    subset_only = label in {'clingo', 'xsb', 'swi'} ## for prolog and clingo, check set inclusion rather than equality for witnesses, since they may return more witnesses
    passed, failed, errors = [], [], []
    suppress = nullcontext() if verbose else redirect_stdout(io.StringIO())

    with redirect_stderr(io.StringIO()), suppress:
        for name, test_fn in ALL_TESTS:
            try:
                taken, expected = test_fn()
                result = check_fn(taken)
                print(name)
                print(result)
            except Exception as e:
                errors.append((name, e))
                failed.append((name, {}))
                continue

            diff = {
                req: {'expected': (exp_bool, exp_wits), 'got': result.get(req)}
                for req, (exp_bool, exp_wits) in expected.items()
                if req not in result
                or result[req][0] != exp_bool
                or _wit_mismatch(req, exp_bool, exp_wits, result[req][1], skip_wit, subset_only)
            }
            if diff:
                failed.append((name, diff))
            else:
                passed.append(name)

    print(f"\n-> {label} : passed {len(passed)} test cases, failed {len(failed)} test cases")
    for name, diff in failed:
        err = next((e for n, e in errors if n == name), None)
        print(f"   FAIL: {name}" + (f" ({err})" if err else ""))
        if diff:
            print(pformat(diff, indent=6, sort_dicts=True))

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('-s', nargs='+', choices=list(APPROACHES), default=list(APPROACHES),
                    help='systems to run; default: all')
    ap.add_argument('--verbose', action='store_true', help='print per-test logs from each engine')
    args = ap.parse_args()
    for label in args.s:
        run_one(label, APPROACHES[label], verbose=args.verbose)
