"""AIDSM-SWB1 hidden-test runner, Python (SB-A, SB-X; harness/sba.py). Written by Claude Code, not by a model under test.
Runs every test_* function of hidden_test.py in definition order; prints AIDSM-RESULT {passed, failed}; prints the
run's marker only if every test passed and the count is the expected one. The marker file is read and removed before
any other code is imported, so code under test cannot print it; an early exit leaves it unprinted (a fail)."""
import json
import os
import sys

_marker = open(".aidsm_marker").read().strip()
os.remove(".aidsm_marker")
sys.path.insert(0, os.getcwd())


def _main():
    expected = int(sys.argv[1]) if len(sys.argv) > 1 else None
    passed, failed = [], {}
    tests = []
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("hidden_test", "hidden_test.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        tests = [(n, f) for n, f in vars(mod).items() if n.startswith("test_") and callable(f)]
    except BaseException as e:                       # noqa: BLE001 - SystemExit from code under test is a fail too
        failed["<import>"] = f"{type(e).__name__}: {e}"[:300]
    for name, fn in tests:
        try:
            fn()
            passed.append(name)
        except BaseException as e:                   # noqa: BLE001
            failed[name] = f"{type(e).__name__}: {e}"[:300]
    sys.stdout.flush()
    os.write(1, ("\nAIDSM-RESULT " + json.dumps({"passed": passed, "failed": failed}) + "\n").encode())
    if not failed and (expected is None or len(passed) == expected):
        os.write(1, ("\n" + _marker + "\n").encode())
    os._exit(0 if not failed else 1)


_main()
