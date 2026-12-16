from __future__ import annotations

import pytest

from confluence_engine.engine.modulator import modulate_weights
from tests.conftest import make_regime_state

SAMPLE_WEIGHTS = {
    "standard_pivots": 1.0,
    "camarilla": 1.2,
    "prior_session": 1.0,
    "vwap_bands": 1.3,
    "bollinger": 1.0,
    "keltner": 1.0,
    "atr_envelopes": 0.9,
    "ma_cluster": 0.8,
    "fibonacci": 1.1,
    "volume_profile": 1.3,
}

SAMPLE_MODULATION = {
    "trending": {
        "fibonacci": 1.4, "ma_cluster": 1.4, "bollinger": 0.7,
        "camarilla": 0.7, "vwap_bands": 0.8,
    },
    "ranging": {
        "vwap_bands": 1.4, "bollinger": 1.4, "camarilla": 1.3,
        "standard_pivots": 1.3, "fibonacci": 0.7, "ma_cluster": 0.7,
    },
    "volatile": {
        "prior_session": 1.3, "camarilla": 1.3, "atr_envelopes": 1.3,
        "ma_cluster": 0.6, "bollinger": 0.7,
    },
    "compressed": {"bollinger": 1.4, "keltner": 1.4, "vwap_bands": 1.2},
}


class TestTrendingModulation:
    def test_trending_modulation(self) -> None:
        regime = make_regime_state(regime="trending", adx=30.0, ma_aligned=True)
        result = modulate_weights(regime, SAMPLE_WEIGHTS, SAMPLE_MODULATION)

        # fibonacci boosted: 1.1 * 1.4 = 1.54
        assert result["fibonacci"] == pytest.approx(1.1 * 1.4)
        # bollinger dampened: 1.0 * 0.7 = 0.7
        assert result["bollinger"] == pytest.approx(1.0 * 0.7)
        # ma_cluster boosted: 0.8 * 1.4 = 1.12
        assert result["ma_cluster"] == pytest.approx(0.8 * 1.4)
        # camarilla dampened: 1.2 * 0.7 = 0.84
        assert result["camarilla"] == pytest.approx(1.2 * 0.7)
        # vwap_bands dampened: 1.3 * 0.8 = 1.04
        assert result["vwap_bands"] == pytest.approx(1.3 * 0.8)


class TestRangingModulation:
    def test_ranging_modulation(self) -> None:
        regime = make_regime_state(regime="ranging", adx=15.0, ma_aligned=False)
        result = modulate_weights(regime, SAMPLE_WEIGHTS, SAMPLE_MODULATION)

        # vwap_bands boosted: 1.3 * 1.4 = 1.82
        assert result["vwap_bands"] == pytest.approx(1.3 * 1.4)
        # fibonacci dampened: 1.1 * 0.7 = 0.77
        assert result["fibonacci"] == pytest.approx(1.1 * 0.7)
        # bollinger boosted: 1.0 * 1.4 = 1.4
        assert result["bollinger"] == pytest.approx(1.0 * 1.4)
        # standard_pivots boosted: 1.0 * 1.3 = 1.3
        assert result["standard_pivots"] == pytest.approx(1.0 * 1.3)


class TestUnlistedMethods:
    def test_unlisted_methods_default_to_1(self) -> None:
        weights = {**SAMPLE_WEIGHTS, "unknown_method": 1.5}
        regime = make_regime_state(regime="trending", adx=30.0, ma_aligned=True)
        result = modulate_weights(regime, weights, SAMPLE_MODULATION)

        # unknown_method not in trending config -> multiplier defaults to 1.0
        assert result["unknown_method"] == pytest.approx(1.5)


class TestWeightClamping:
    def test_weight_clamping_upper(self) -> None:
        # Create a scenario where weight * multiplier exceeds 3.0
        weights = {"fibonacci": 2.5}
        modulation = {"trending": {"fibonacci": 1.4}}  # 2.5 * 1.4 = 3.5 -> clamped to 3.0
        regime = make_regime_state(regime="trending", adx=30.0, ma_aligned=True)
        result = modulate_weights(regime, weights, modulation)

        assert result["fibonacci"] == 3.0

    def test_weight_clamping_lower(self) -> None:
        # Create a scenario where weight * multiplier is below 0.1
        weights = {"bollinger": 0.1}
        modulation = {"trending": {"bollinger": 0.5}}  # 0.1 * 0.5 = 0.05 -> clamped to 0.1
        regime = make_regime_state(regime="trending", adx=30.0, ma_aligned=True)
        result = modulate_weights(regime, weights, modulation)

        assert result["bollinger"] == 0.1


class TestEdgeCases:
    def test_empty_modulation_config(self) -> None:
        regime = make_regime_state(regime="trending", adx=30.0, ma_aligned=True)
        result = modulate_weights(regime, SAMPLE_WEIGHTS, {})

        # All weights should be unchanged
        for method, weight in SAMPLE_WEIGHTS.items():
            assert result[method] == pytest.approx(weight)

    def test_unknown_regime_uses_no_multipliers(self) -> None:
        # RegimeState with a valid regime type but no matching key in modulation_config
        regime = make_regime_state(regime="compressed", adx=15.0, atr_ratio=0.6)
        # Use a modulation config that does NOT contain "compressed"
        partial_modulation = {
            "trending": {"fibonacci": 1.4},
            "ranging": {"vwap_bands": 1.4},
        }
        result = modulate_weights(regime, SAMPLE_WEIGHTS, partial_modulation)

        # All weights should be unchanged since "compressed" is not in config
        for method, weight in SAMPLE_WEIGHTS.items():
            assert result[method] == pytest.approx(weight)
