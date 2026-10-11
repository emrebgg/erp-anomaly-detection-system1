import pandas as pd
import pytest

from ledger_benchmark.profile_stress import rename_profile_ids, shift_working_time


def test_profile_renaming_is_bijective_and_preserves_missing_identity_values():
    source = pd.DataFrame({
        'gl_account': ['4100', '4100', '6200', None],
        'user': ['u1', 'u2', 'u1', ''],
    })
    transformed = rename_profile_ids(source, 'stress2026')
    assert transformed.gl_account.iloc[0] == transformed.gl_account.iloc[1]
    assert transformed.gl_account.iloc[0] != transformed.gl_account.iloc[2]
    assert transformed.user.iloc[0] == transformed.user.iloc[2]
    assert pd.isna(transformed.gl_account.iloc[3])
    assert transformed.user.iloc[3] == ''
    assert source.equals(pd.DataFrame({'gl_account': ['4100', '4100', '6200', None],
                                       'user': ['u1', 'u2', 'u1', '']}))


def test_profile_shift_validates_namespace_and_marks_time_intervention():
    source = pd.DataFrame({'gl_account': ['4100'], 'user': ['u1'],
                           'entered_date': ['2024-01-01 02:30:00']})
    with pytest.raises(ValueError, match='namespace'):
        rename_profile_ids(source, '')
    shifted = shift_working_time(source, hours=8)
    assert pd.Timestamp(shifted.entered_date.iloc[0]) == pd.Timestamp('2024-01-01 10:30:00')
    assert source.entered_date.iloc[0] == '2024-01-01 02:30:00'
