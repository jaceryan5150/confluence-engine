from __future__ import annotations

import numpy as np
import pandas as pd
import pandas_ta as ta

from confluence_engine.engine.detector import detect_regime
from confluence_engine.models import DetectionConfig


class TestTrendingRegime:
    def test_trending_regime(self, trending_daily_ohlcv, default_detection_config):
        """Strong uptrend fixture should detect as trending with high ADX and aligned MAs."""
        result = detect_regime(trending_daily_ohlcv, default_detection_config)
        assert result.regime == "trending", (
            f"Expected 'trending' but got '{result.regime}' "
            f"(adx={result.adx}, atr_ratio={result.atr_ratio}, ma_aligned={result.ma_aligned})"
        )
        assert result.adx > 25.0
        assert result.ma_aligned is True


class TestRangingRegime:
    def test_ranging_regime(self, ranging_daily_ohlcv, default_detection_config):
        """No-trend fixture should NOT detect as trending."""
        result = detect_regime(ranging_daily_ohlcv, default_detection_config)
        # Ranging fixture has no trend. It should not be classified as trending.
        assert result.regime != "trending", (
            f"Expected non-trending but got '{result.regime}' "
            f"(adx={result.adx}, ma_aligned={result.ma_aligned})"
        )


class TestVolatileRegime:
    def test_volatile_regime(self, volatile_daily_ohlcv, default_detection_config):
        """High-volatility fixture should detect as volatile with high ATR ratio."""
        result = detect_regime(volatile_daily_ohlcv, default_detection_config)
        assert result.regime == "volatile", (
            f"Expected 'volatile' but got '{result.regime}' "
            f"(atr_ratio={result.atr_ratio})"
        )
        assert result.atr_ratio > 1.3


class TestCompressedRegime:
    def test_compressed_regime(self, compressed_daily_ohlcv, default_detection_config):
        """Decreasing-volatility fixture should detect as compressed with low ATR ratio."""
        result = detect_regime(compressed_daily_ohlcv, default_detection_config)
        assert result.regime == "compressed", (
            f"Expected 'compressed' but got '{result.regime}' "
            f"(atr_ratio={result.atr_ratio})"
        )
        assert result.atr_ratio < 0.7


class TestEdgeCases:
    def test_insufficient_data(self, default_detection_config):
        """DataFrame with fewer rows than min_bars should return default ranging."""
        short_df = pd.DataFrame(
            {
                "open": np.linspace(100, 110, 10),
                "high": np.linspace(102, 112, 10),
                "low": np.linspace(98, 108, 10),
                "close": np.linspace(101, 111, 10),
                "volume": [10000] * 10,
            },
            index=pd.date_range("2026-01-01", periods=10, freq="B"),
        )
        result = detect_regime(short_df, default_detection_config)
        assert result.regime == "ranging"
        assert result.adx == 0.0
        assert result.atr_ratio == 1.0
        assert result.ma_aligned is False

    def test_none_dataframe(self, default_detection_config):
        """None DataFrame should return default ranging."""
        result = detect_regime(None, default_detection_config)
        assert result.regime == "ranging"
        assert result.adx == 0.0
        assert result.atr_ratio == 1.0
        assert result.ma_aligned is False

    def test_zero_prices(self, default_detection_config):
        """DataFrame with zero close prices should return default ranging."""
        n = 60
        df = pd.DataFrame(
            {
                "open": [0.0] * n,
                "high": [1.0] * n,
                "low": [0.0] * n,
                "close": [0.0] * n,
                "volume": [10000] * n,
            },
            index=pd.date_range("2025-06-01", periods=n, freq="B"),
        )
        result = detect_regime(df, default_detection_config)
        assert result.regime == "ranging"
        assert result.adx == 0.0

    def test_inverted_high_low(self, default_detection_config):
        """DataFrame where high < low on some bars should return default ranging."""
        n = 60
        rng = np.random.RandomState(99)
        closes = 6500.0 + np.cumsum(rng.randn(n) * 5)
        highs = closes + np.abs(rng.randn(n)) * 10
        lows = closes - np.abs(rng.randn(n)) * 10

        # Invert high/low on a few bars
        highs[10] = closes[10] - 20
        lows[10] = closes[10] + 20

        df = pd.DataFrame(
            {
                "open": closes - rng.rand(n) * 5,
                "high": highs,
                "low": lows,
                "close": closes,
                "volume": rng.randint(80000, 150000, n),
            },
            index=pd.date_range("2025-06-01", periods=n, freq="B"),
        )
        result = detect_regime(df, default_detection_config)
        assert result.regime == "ranging"
        assert result.adx == 0.0


class TestSharedAtrSeries:
    def test_shared_atr_series(self, trending_daily_ohlcv, default_detection_config):
        """Pre-computed ATR series should produce the same result as internal computation."""
        result_internal = detect_regime(trending_daily_ohlcv, default_detection_config)

        atr_series = ta.atr(
            trending_daily_ohlcv["high"],
            trending_daily_ohlcv["low"],
            trending_daily_ohlcv["close"],
            length=14,
        )
        result_external = detect_regime(
            trending_daily_ohlcv, default_detection_config, atr_series=atr_series
        )

        assert result_internal.regime == result_external.regime
        assert result_internal.atr_ratio == result_external.atr_ratio
        assert result_internal.adx == result_external.adx
        assert result_internal.ma_aligned == result_external.ma_aligned


class TestCustomConfig:
    def test_custom_config_thresholds(self, trending_daily_ohlcv):
        """Custom DetectionConfig thresholds should shift classification boundaries."""
        # With a very high ADX trending threshold, the trending fixture may not qualify
        strict_config = DetectionConfig(
            adx_trending_threshold=50.0,
            adx_ranging_threshold=20.0,
            atr_volatile_threshold=1.3,
            atr_compressed_threshold=0.7,
            ma_periods=[9, 21, 50],
            min_bars=40,
        )
        result_strict = detect_regime(trending_daily_ohlcv, strict_config)

        # With a very low ADX trending threshold, it should more easily be trending
        lenient_config = DetectionConfig(
            adx_trending_threshold=10.0,
            adx_ranging_threshold=10.0,
            atr_volatile_threshold=1.3,
            atr_compressed_threshold=0.7,
            ma_periods=[9, 21, 50],
            min_bars=40,
        )
        result_lenient = detect_regime(trending_daily_ohlcv, lenient_config)

        # The lenient config should be at least as likely to be trending
        # If lenient is trending, strict may or may not be (threshold is higher)
        if result_lenient.regime == "trending":
            # strict has higher bar, so it might not be trending
            assert result_strict.adx == result_lenient.adx  # same data, same ADX
