"""Seam-TDD-Tests fuer backend.storage (Atomares Speichern, Backups & 409-Konflikt)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.models import BoardPoint, CalibrationConfig
from backend.storage import AtomicJsonStore, RevisionConflictError


def _sample_calibration(offset: float = 0.0) -> CalibrationConfig:
    return CalibrationConfig(
        source_points=[
            BoardPoint(x=340.0 + offset, y=50.0),
            BoardPoint(x=550.0 + offset, y=340.0),
            BoardPoint(x=260.0 + offset, y=550.0),
            BoardPoint(x=50.0 + offset, y=260.0),
        ]
    )


def test_atomic_store_initial_save_and_revision_conflict(tmp_path: Path) -> None:
    target = tmp_path / "calibration.json"
    store = AtomicJsonStore(target, CalibrationConfig)

    assert store.load() is None

    # Erst-Save mit falscher Revision (ungleich 0) muss fehlschlagen
    with pytest.raises(RevisionConflictError) as exc_info:
        store.save(_sample_calibration(), if_revision=1)
    assert exc_info.value.expected_revision == 0
    assert exc_info.value.provided_revision == 1
    assert not target.exists()

    # Erst-Save mit if_revision=0 liefert Revision 1
    env1 = store.save(_sample_calibration(1.0), if_revision=0)
    assert env1.meta.revision == 1

    loaded = store.load()
    assert loaded is not None
    assert loaded.meta.revision == 1
    assert loaded.data.source_points[0].x == pytest.approx(341.0)

    # Veraltete Revision 0 beim Update -> RevisionConflictError, Datei bleibt unveraendert
    with pytest.raises(RevisionConflictError):
        store.save(_sample_calibration(99.0), if_revision=0)

    still_loaded = store.load()
    assert still_loaded is not None
    assert still_loaded.meta.revision == 1
    assert still_loaded.data.source_points[0].x == pytest.approx(341.0)


def test_atomic_store_backup_rotation_max_five_and_no_tmp_leftovers(tmp_path: Path) -> None:
    target = tmp_path / "calibration.json"
    store = AtomicJsonStore(target, CalibrationConfig, max_backups=5)

    for rev in range(7):
        env = store.save(_sample_calibration(float(rev)), if_revision=rev)
        assert env.meta.revision == rev + 1

    backups = store.list_backups()
    assert [p.name for p in backups] == [
        "calibration.json.bak.1",
        "calibration.json.bak.2",
        "calibration.json.bak.3",
        "calibration.json.bak.4",
        "calibration.json.bak.5",
    ]
    assert not (tmp_path / "calibration.json.bak.6").exists()

    # .bak.1 enthaelt exakt die vorherige Revision (Revision 6, offset 5.0)
    bak1_store = AtomicJsonStore(backups[0], CalibrationConfig)
    bak1_env = bak1_store.load()
    assert bak1_env is not None
    assert bak1_env.meta.revision == 6
    assert bak1_env.data.source_points[0].x == pytest.approx(345.0)

    # Keine verwaisten .tmp-Dateien
    tmp_files = list(tmp_path.glob("*.tmp"))
    assert tmp_files == []
