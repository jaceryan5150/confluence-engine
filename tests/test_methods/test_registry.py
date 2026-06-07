import pytest
from confluence_engine.methods.registry import MethodRegistry, register_method, _METHOD_CLASSES


class TestMethodRegistry:
    def test_load_from_config(self, tmp_path):
        # Register a mock method for testing
        @register_method("standard_pivots")
        class MockStandardPivots:
            name = "standard_pivots"

            def __init__(self, config):
                self.family = config.get("family", "pivot")
                self.weight = config.get("base_weight", 1.0)

            def compute_levels(self, ohlcv):
                return []

        config = tmp_path / "methods.yaml"
        config.write_text("""
standard_pivots:
  enabled: true
  base_weight: 1.0
  family: pivot
  timeframes: [daily, weekly]

camarilla:
  enabled: false
  base_weight: 1.2
  family: pivot
  timeframes: [daily]
""")
        registry = MethodRegistry(config_path=str(config))
        enabled = registry.get_enabled_methods()
        assert len(enabled) == 1
        assert enabled[0].name == "standard_pivots"

        # Cleanup
        _METHOD_CLASSES.pop("standard_pivots", None)

    def test_registry_returns_empty_if_none_enabled(self, tmp_path):
        config = tmp_path / "methods.yaml"
        config.write_text("""
standard_pivots:
  enabled: false
  base_weight: 1.0
  family: pivot
  timeframes: [daily]
""")
        registry = MethodRegistry(config_path=str(config))
        assert len(registry.get_enabled_methods()) == 0
