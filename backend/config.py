"""Typisierte App-Einstellungen fuer dart-vision-scorer."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Konfiguration ueber Umgebungsvariablen mit sicheren lokalen Defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    allow_lan: bool = Field(default=False)
    camera_source: str = Field(default="0")
    max_upload_bytes: int = Field(default=5_242_880, ge=1024)
    data_dir: Path = Field(default=Path("data"))
    settling_ms: int = Field(default=300, ge=0)
    min_dart_area_px: float = Field(default=120.0, ge=1.0)
    hand_area_threshold_px: float = Field(default=18_000.0, ge=100.0)
    clear_threshold_px: float = Field(default=80.0, ge=0.0)
    log_level: str = Field(default="INFO")

    @property
    def bind_host(self) -> str:
        """Bindet strikt an 127.0.0.1, ausser ALLOW_LAN ist explizit aktiviert."""
        if self.allow_lan:
            return self.host if self.host != "127.0.0.1" else "0.0.0.0"
        return "127.0.0.1"


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Liefert die gecachte AppSettings-Instanz."""
    return AppSettings()
