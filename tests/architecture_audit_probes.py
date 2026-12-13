"""The pre-fix diagnostic is preserved at commit d9f8ba2.

This entrypoint now runs the regression gates derived from those observations.
A nonzero exit indicates a regression rather than a successfully reproduced bug.
Run: PYTHONPATH=. python tests/architecture_audit_probes.py
"""
if __name__ == '__main__':
    import sys
    from pathlib import Path
    import pytest
    sys.exit(pytest.main(['-q',str(Path(__file__).with_name('test_architecture_regressions.py'))]))
