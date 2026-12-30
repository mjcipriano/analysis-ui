"""Every validation case as a test: a comparison outside its tolerance fails.

See ``vharness.py``; ``scripts/validation_report.py`` writes the same results
to ``docs/validation.md``."""
from __future__ import annotations

import pytest

from vharness import load_cases, rscript, run_case

pytestmark = pytest.mark.skipif(rscript() is None, reason="the validation suite needs R")

CASES = load_cases()


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_reference(case):
    rec = run_case(case)
    assert rec.checks, "the case records no comparison"
    assert not rec.failures, "\n".join(
        f"{f.quantity}: reference {f.reference!r}, app {f.value!r} "
        f"(agreement {f.agreement if f.agreement is None else round(f.agreement, 1)}, required {f.tolerance})"
        for f in rec.failures)
