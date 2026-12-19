"""AppRuntime: haelt persistente Stores, ScoringEngine und CapturePipeline."""

from __future__ import annotations

from backend.api.ws import LiveConnectionManager
from backend.calibration.homography import CalibrationEngine
from backend.capture.reference_manager import DualReferenceManager
from backend.capture.state_machine import CaptureStateMachine
from backend.capture.stream import CapturePipeline
from backend.config import AppSettings
from backend.detection.diff_detector import DiffDartDetector
from backend.models import CalibrationConfig, MatchConfig, SessionArchive
from backend.scoring.engine import ScoringEngine
from backend.storage import AtomicJsonStore


class AppRuntime:
    """Zentraler Laufzeit-Container pro FastAPI-App-Instanz."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self.ws_manager = LiveConnectionManager()
        self.calibration_engine = CalibrationEngine()

        self.calibration_store: AtomicJsonStore[CalibrationConfig] = AtomicJsonStore(
            path=settings.data_dir / "calibration.json",
            model_type=CalibrationConfig,
        )
        self.session_store: AtomicJsonStore[SessionArchive] = AtomicJsonStore(
            path=settings.data_dir / "sessions.json",
            model_type=SessionArchive,
        )

        self.pipeline = CapturePipeline(
            calibration=self.calibration_engine,
            detector=DiffDartDetector(min_area_px=settings.min_dart_area_px),
            state_machine=CaptureStateMachine(
                settling_ms=settings.settling_ms,
                min_dart_area_px=settings.min_dart_area_px,
                hand_area_threshold_px=settings.hand_area_threshold_px,
                clear_threshold_px=settings.clear_threshold_px,
            ),
            references=DualReferenceManager(),
        )

        self.calibrated = False
        cal_env = self.calibration_store.load()
        if cal_env is not None:
            matrix = self.calibration_engine.compute_homography(cal_env.data.source_points)
            self.pipeline.set_homography(matrix)
            self.calibrated = True

        sess_env = self.session_store.load()
        if sess_env is not None:
            self.scoring_engine = ScoringEngine(
                config=sess_env.data.config,
                events=sess_env.data.events,
            )
            self.session_revision = sess_env.meta.revision
        else:
            default_cfg = MatchConfig(
                mode=501,
                leg_format="first_to",
                legs_target=3,
                players=["Spieler 1", "Spieler 2"],
            )
            self.scoring_engine = ScoringEngine(config=default_cfg)
            self.session_revision = 0

    def health_payload(self) -> dict[str, object]:
        return {
            "status": "ok",
            "capture_state": self.pipeline.state_machine.state.value,
            "calibrated": self.calibrated,
            "session_revision": self.session_revision,
        }
