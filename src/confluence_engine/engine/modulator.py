from __future__ import annotations

from confluence_engine.models import RegimeState


def modulate_weights(
    regime: RegimeState,
    method_weights: dict[str, float],
    modulation_config: dict[str, dict[str, float]],
) -> dict[str, float]:
    """Apply regime-based multipliers to method weights. Pure function.

    Args:
        regime: Current detected regime state.
        method_weights: Base method weights from weights.json.
        modulation_config: Per-regime sparse multiplier maps from regime.yaml.
            Methods not listed default to multiplier 1.0.

    Returns:
        dict of method_name -> effective_weight (clamped to [0.1, 3.0]).
    """
    multipliers = modulation_config.get(regime.regime, {})
    effective = {}
    for method, weight in method_weights.items():
        regime_mult = multipliers.get(method, 1.0)
        effective[method] = max(0.1, min(3.0, weight * regime_mult))
    return effective
