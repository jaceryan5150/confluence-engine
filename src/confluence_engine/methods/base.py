from __future__ import annotations

from typing import Protocol, runtime_checkable

import pandas as pd

from confluence_engine.models import Level


@runtime_checkable
class Method(Protocol):
    """Protocol all level computation methods must implement."""

    name: str
    family: str

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]: ...
