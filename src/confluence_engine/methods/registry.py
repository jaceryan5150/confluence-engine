from __future__ import annotations

import logging

import yaml

from confluence_engine.methods.base import Method

logger = logging.getLogger(__name__)

# Import map — method name -> class
_METHOD_CLASSES: dict[str, type] = {}


def register_method(name: str):
    """Decorator to register a method class."""
    def decorator(cls):
        _METHOD_CLASSES[name] = cls
        return cls
    return decorator


class MethodRegistry:
    """Config-driven method discovery and instantiation."""

    def __init__(self, config_path: str = "config/methods.yaml"):
        with open(config_path) as f:
            self._config = yaml.safe_load(f) or {}
        self._methods: list[Method] = []
        self._load()

    def _load(self):
        # Import all method modules to trigger registration
        # Wrapped in try/except for graceful degradation when modules don't exist yet
        try:
            from confluence_engine.methods import standard_pivots  # noqa: F401
        except ImportError:
            logger.debug("standard_pivots module not available")
        try:
            from confluence_engine.methods import camarilla  # noqa: F401
        except ImportError:
            logger.debug("camarilla module not available")
        try:
            from confluence_engine.methods import prior_session  # noqa: F401
        except ImportError:
            logger.debug("prior_session module not available")
        try:
            from confluence_engine.methods import vwap_bands  # noqa: F401
        except ImportError:
            logger.debug("vwap_bands module not available")
        try:
            from confluence_engine.methods import bollinger  # noqa: F401
        except ImportError:
            logger.debug("bollinger module not available")
        try:
            from confluence_engine.methods import keltner  # noqa: F401
        except ImportError:
            logger.debug("keltner module not available")
        try:
            from confluence_engine.methods import atr_envelopes  # noqa: F401
        except ImportError:
            logger.debug("atr_envelopes module not available")
        try:
            from confluence_engine.methods import ma_cluster  # noqa: F401
        except ImportError:
            logger.debug("ma_cluster module not available")
        try:
            from confluence_engine.methods import fibonacci  # noqa: F401
        except ImportError:
            logger.debug("fibonacci module not available")
        try:
            from confluence_engine.methods import volume_profile  # noqa: F401
        except ImportError:
            logger.debug("volume_profile module not available")

        # Skip non-method config sections
        _non_method_keys = {"data_sources"}
        for method_name, cfg in self._config.items():
            if method_name in _non_method_keys:
                continue
            if not isinstance(cfg, dict) or not cfg.get("enabled", True):
                continue
            cls = _METHOD_CLASSES.get(method_name)
            if cls is None:
                continue
            self._methods.append(cls(config=cfg))

    def get_enabled_methods(self) -> list[Method]:
        return list(self._methods)
