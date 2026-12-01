import pandas as pd
import pytest

from pipelines.quant.data_loader import load_canonical_dataframe


@pytest.mark.parametrize("code,cutoff", [
    ("D1", "2017-08-01"), ("I1", "2017-08-01"), ("SP1", "2018-08-01"),
    ("F1", "2018-08-01"), ("E0", "2019-08-01"), ("OTHER", "2021-07-01"),
])
def test_cached_backfill_is_filtered_by_default(monkeypatch, tmp_path, code, cutoff):
    cache = tmp_path / "archive.parquet"
    cache.touch()
    df = pd.DataFrame({"league_code": [code] * 3, "match_date": [
        pd.Timestamp(cutoff) - pd.Timedelta(days=1), pd.Timestamp(cutoff), pd.NaT,
    ]})
    monkeypatch.setattr(pd, "read_parquet", lambda _: df)
    result = load_canonical_dataframe(cache_path=cache, use_cache=True)
    assert result["match_date"].tolist() == [pd.Timestamp(cutoff)]
    assert result["var_era"].tolist() == [True]
    unfiltered = load_canonical_dataframe(cache_path=cache, use_cache=True, var_era_only=False)
    assert unfiltered["var_era"].tolist() == [False, True, False]
    assert "var_era" not in df