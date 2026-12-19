"""Deterministischer Checkout-Guide (checkouts.json fuer 3, 2 und 1 verbleibende Darts)."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_CHECKOUTS_PATH = Path(__file__).with_name("checkouts.json")


class CheckoutGuide:
    """Liest die statische Double-Out-Lookup-Tabelle und liefert dart-sensitive Wege."""

    def __init__(self, table_path: Path = DEFAULT_CHECKOUTS_PATH) -> None:
        raw = json.loads(table_path.read_text(encoding="utf-8"))
        self._table: dict[int, dict[int, list[str] | None]] = {}
        for score_key, per_darts in raw.items():
            score = int(score_key)
            self._table[score] = {
                int(darts_key): (list(path) if path is not None else None)
                for darts_key, path in per_darts.items()
            }

    def suggest(self, remaining: int, darts_left: int) -> list[str] | None:
        """Liefert den optimalen Double-Out-Weg oder None (z. B. Bogey oder > 170)."""
        if darts_left not in (1, 2, 3):
            return None
        entry = self._table.get(remaining)
        if entry is None:
            return None
        path = entry.get(darts_left)
        return None if path is None else list(path)
