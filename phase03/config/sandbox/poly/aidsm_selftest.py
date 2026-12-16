"""AIDSM-SWB1 SB-X self-test runner (harness/sbx.py): runs the builder's own tests, never the hidden acceptance tests.
Written by Claude Code, not by a model under test. Every test_* function of every test_*.py file in the workspace,
in file and definition order; prints a short summary the builder sees as the result of its run_tests call. Like the
hidden-test runners it reads and removes the run's marker first and prints it only when at least one test ran and
none failed, so the sandbox records the run as pass or fail (the summary text is what the builder sees)."""
import importlib.util
import os
import sys
import traceback

try:
    _marker = open(".aidsm_marker").read().strip()
    os.remove(".aidsm_marker")
except OSError:
    _marker = None
sys.path.insert(0, os.getcwd())
passed, failed = [], []
files = sorted(f for f in os.listdir(".") if f.startswith("test_") and f.endswith(".py"))
for f in files:
    try:
        spec = importlib.util.spec_from_file_location(f[:-3], f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except BaseException as e:                       # noqa: BLE001
        failed.append((f"{f} (import)", "".join(traceback.format_exception_only(type(e), e)).strip()))
        continue
    for name, fn in list(vars(mod).items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                passed.append(f"{f}::{name}")
            except BaseException as e:               # noqa: BLE001
                tb = traceback.extract_tb(e.__traceback__)
                where = f" (line {tb[-1].lineno} of {os.path.basename(tb[-1].filename)})" if tb else ""
                failed.append((f"{f}::{name}", f"{type(e).__name__}: {e}"[:300] + where))
print(f"{len(files)} test file(s); {len(passed)} passed, {len(failed)} failed")
for n, why in failed[:12]:
    print(f"FAILED {n}: {why}")
sys.stdout.flush()
if _marker and passed and not failed:
    os.write(1, ("\n" + _marker + "\n").encode())
os._exit(0 if not failed and passed else 1)
