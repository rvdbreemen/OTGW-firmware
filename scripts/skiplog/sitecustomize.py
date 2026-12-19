"""Skip logger for scripts/run_tests.py (TASK-3538). Loaded by Python at start-up when run_tests.py puts this
directory first on PYTHONPATH and sets OTGW_SKIPLOG=<file>. Every unittest skip appends its reason as one line
to that file, so the runner can count skipped TESTS (not only files that ran zero tests) and name the ones
skipped for lack of a host C++ compiler. A test file needs no change. Outside run_tests.py this does nothing."""
import os

_LOG = os.environ.get("OTGW_SKIPLOG")
if _LOG:
    try:
        import unittest.result as _result

        _orig_add_skip = _result.TestResult.addSkip

        def _add_skip(self, test, reason):
            try:
                with open(_LOG, "a", encoding="utf-8") as fh:
                    fh.write(str(reason).replace("\r", " ").replace("\n", " ")[:300] + "\n")
            except Exception:
                pass
            return _orig_add_skip(self, test, reason)

        _result.TestResult.addSkip = _add_skip
    except Exception:
        pass
