"""Atomare JSON-Persistenz mit rotierenden Backups (.bak.1..5) und HTTP-409-Revisionsschutz."""

from __future__ import annotations

import datetime
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel

from backend.models import StorageEnvelope, StorageMeta

T = TypeVar("T", bound=BaseModel)


class RevisionConflictError(Exception):
    """Wird ausgeloest, wenn if_revision nicht zur gespeicherten meta.revision passt."""

    def __init__(self, expected_revision: int, provided_revision: int) -> None:
        super().__init__(
            f"Revisionskonflikt: erwartet {expected_revision}, erhalten {provided_revision}."
        )
        self.expected_revision = expected_revision
        self.provided_revision = provided_revision


class AtomicJsonStore(Generic[T]):
    """Speichert Pydantic-Modelle atomar mit Prozess-Lock, fsync und rotierenden Backups."""

    def __init__(
        self,
        path: Path,
        model_type: type[T],
        max_backups: int = 5,
    ) -> None:
        self.path = path
        self.model_type = model_type
        self.max_backups = max_backups
        self._lock = threading.Lock()

    def load(self) -> StorageEnvelope[T] | None:
        """Laedt den aktuellen StorageEnvelope oder None, falls die Datei nicht existiert."""
        with self._lock:
            return self._load_unlocked()

    def save(self, data: T, if_revision: int) -> StorageEnvelope[T]:
        """Prueft if_revision, rotiert Backups (.bak.1..5) und schreibt atomar via os.replace."""
        with self._lock:
            current = self._load_unlocked()
            current_rev = 0 if current is None else current.meta.revision
            if if_revision != current_rev:
                raise RevisionConflictError(
                    expected_revision=current_rev,
                    provided_revision=if_revision,
                )

            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.is_file() and self.max_backups > 0:
                self._rotate_backups_unlocked()

            envelope: StorageEnvelope[T] = StorageEnvelope[T](
                meta=StorageMeta(
                    revision=current_rev + 1,
                    updated_at_utc=datetime.datetime.now(datetime.UTC).isoformat(),
                ),
                data=data,
            )
            payload_text = (
                json.dumps(
                    envelope.model_dump(mode="json"),
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n"
            )
            self._write_text_atomic_unlocked(self.path, payload_text)
            return envelope

    def list_backups(self) -> list[Path]:
        """Listet vorhandene Backup-Dateien .bak.1 bis .bak.N in aufsteigender Reihenfolge."""
        with self._lock:
            backups: list[Path] = []
            for idx in range(1, self.max_backups + 1):
                candidate = self._backup_path(idx)
                if candidate.is_file():
                    backups.append(candidate)
            return backups

    def _load_unlocked(self) -> StorageEnvelope[T] | None:
        if not self.path.is_file():
            return None
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or "meta" not in raw or "data" not in raw:
            raise ValueError(f"Ungueltiges StorageEnvelope-Format in {self.path}.")
        meta = StorageMeta.model_validate(raw["meta"])
        data = self.model_type.model_validate(raw["data"])
        return StorageEnvelope[T](meta=meta, data=data)

    def _backup_path(self, index: int) -> Path:
        return self.path.with_name(f"{self.path.name}.bak.{index}")

    def _rotate_backups_unlocked(self) -> None:
        for idx in range(self.max_backups, 1, -1):
            src = self._backup_path(idx - 1)
            dst = self._backup_path(idx)
            if src.is_file():
                os.replace(src, dst)

        if self.path.is_file():
            existing_bytes = self.path.read_bytes()
            self._write_bytes_atomic_unlocked(self._backup_path(1), existing_bytes)

    def _write_text_atomic_unlocked(self, target: Path, content: str) -> None:
        self._write_bytes_atomic_unlocked(target, content.encode("utf-8"))

    def _write_bytes_atomic_unlocked(self, target: Path, content: bytes) -> None:
        fd, tmp_name = tempfile.mkstemp(
            prefix=".atomic_",
            suffix=".tmp",
            dir=str(target.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
