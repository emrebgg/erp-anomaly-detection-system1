"""Never execute an unregistered frozen study or changed module bytes."""
import json

import pytest

from research_tools.replay_condition_pilot import PLAN, replay


@pytest.mark.parametrize('checksum',['0'*64,PLAN])
def test_unknown_plan_or_changed_source_never_executes(tmp_path,checksum):
    (tmp_path/'plan.json').write_text(json.dumps({'plan_sha256':checksum,'frozen_modules':{}}),encoding='utf8')
    with pytest.raises(ValueError,match='unsupported_condition_pilot'):replay(tmp_path)
