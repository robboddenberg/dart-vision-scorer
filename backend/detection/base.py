"""Abstraktes Detektor-Interface fuer austauschbare MVP- und ML-Detektoren."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
from numpy.typing import NDArray

from backend.models import NormalizedHit


class BaseDartDetector(ABC):
    """Abstrakte Basisklasse fuer alle Dart-Detektoren auf 600x600-ROI-Frames."""

    @abstractmethod
    def detect(
        self,
        ref_frame: NDArray[np.uint8],
        current_frame: NDArray[np.uint8],
        roi_mask: NDArray[np.uint8],
    ) -> list[NormalizedHit]:
        """Erkennt neue Dart-Treffer im Vergleich zum Referenz-Frame innerhalb der ROI-Maske."""
