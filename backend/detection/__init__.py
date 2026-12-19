"""Dart-Erkennungs-Modul (austauschbares BaseDartDetector-Interface + MVP-Diff-Detektor)."""

from backend.detection.base import BaseDartDetector
from backend.detection.diff_detector import DiffDartDetector

__all__ = ["BaseDartDetector", "DiffDartDetector"]
