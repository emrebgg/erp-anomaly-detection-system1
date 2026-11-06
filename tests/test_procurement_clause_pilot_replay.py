"""Reject unknown pilot code before launching the sealed offline replay."""
import json

import pytest

from research_tools.replay_clause_only_pilot import PLAN, replay


@pytest.mark.parametrize('checksum', ['0'*64, PLAN])
def test_unknown_frozen_code_is_not_executed(tmp_path, checksum):
    (tmp_path/'plan.json').write_text(json.dumps({'plan_sha256': checksum}), encoding='utf8')
    (tmp_path/'pilot-frozen.py').write_text('raise RuntimeError("must not execute")', encoding='utf8')
    with pytest.raises(ValueError, match='unsupported_clause_pilot'):
        replay(tmp_path)
