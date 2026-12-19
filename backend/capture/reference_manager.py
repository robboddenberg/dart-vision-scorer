"""Duales Referenz-Frame-Management (empty_board_ref & prev_dart_ref)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


class DualReferenceManager:
    """Verwaltet zwei getrennte Referenzbilder gegen Lichtdrift und fuer Dart-Isolation."""

    def __init__(self) -> None:
        self._empty_board_ref: NDArray[np.uint8] | None = None
        self._prev_dart_ref: NDArray[np.uint8] | None = None

    @property
    def empty_board_ref(self) -> NDArray[np.uint8] | None:
        return None if self._empty_board_ref is None else self._empty_board_ref.copy()

    @property
    def prev_dart_ref(self) -> NDArray[np.uint8] | None:
        return None if self._prev_dart_ref is None else self._prev_dart_ref.copy()

    @property
    def is_initialized(self) -> bool:
        return self._empty_board_ref is not None and self._prev_dart_ref is not None

    def set_empty_ref(self, frame: NDArray[np.uint8]) -> None:
        """Speichert das leere Board als Ausgangsreferenz fuer beide Ebenen."""
        snapshot = np.asarray(frame, dtype=np.uint8).copy()
        self._empty_board_ref = snapshot
        self._prev_dart_ref = snapshot.copy()

    def update_prev_dart_ref(self, frame: NDArray[np.uint8]) -> None:
        """Aktualisiert nach jedem verbuchten Dart ausschliesslich prev_dart_ref."""
        if self._empty_board_ref is None:
            raise ValueError("empty_board_ref muss vor update_prev_dart_ref gesetzt sein.")
        self._prev_dart_ref = np.asarray(frame, dtype=np.uint8).copy()

    def reset_to_empty(self, fresh_empty_frame: NDArray[np.uint8] | None = None) -> None:
        """Setzt prev_dart_ref nach dem Ziehen zurueck und kompensiert optional Lichtdrift."""
        if fresh_empty_frame is not None:
            self.set_empty_ref(fresh_empty_frame)
            return

        if self._empty_board_ref is None:
            raise ValueError("Keine empty_board_ref zum Zuruecksetzen vorhanden.")
        self._prev_dart_ref = self._empty_board_ref.copy()
