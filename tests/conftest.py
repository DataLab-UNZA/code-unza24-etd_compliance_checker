import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from builder import Spec, build  # noqa: E402

from etdcheck.engine import check_file  # noqa: E402


@pytest.fixture
def run(tmp_path):
    """run(rule_id, **spec_overrides) -> Result for that rule on a freshly built synthetic thesis."""

    def _run(rule_id: str, **overrides):
        path = build(tmp_path / f"{rule_id}.pdf", Spec(**overrides))
        rep = check_file(path, only={rule_id})
        (res,) = rep.results
        return res

    return _run
