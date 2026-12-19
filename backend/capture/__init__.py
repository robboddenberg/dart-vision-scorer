"""Capture-Modul: State Machine und Dual-Referenz-Management."""

from backend.capture.reference_manager import DualReferenceManager
from backend.capture.state_machine import (
    CaptureState,
    CaptureStateMachine,
    StateAction,
    StateTransition,
)

__all__ = [
    "CaptureState",
    "CaptureStateMachine",
    "DualReferenceManager",
    "StateAction",
    "StateTransition",
]
