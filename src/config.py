"""JSON configuration loader for settings, difficulties, bosses, and audio."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


class GameConfig:
    """Loads and stores all JSON-based game configurations."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or DATA_DIR
        self.settings: dict[str, Any] = {}
        self.difficulties: dict[str, dict[str, Any]] = {}
        self.bosses: list[dict[str, Any]] = []
        self.audio: dict[str, Any] = {}
        self.reload()

    def _load_json(self, filename: str) -> dict[str, Any]:
        path = self.data_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"File konfigurasi tidak ditemukan: {path}")
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def reload(self) -> None:
        """Reload all JSON configuration files from disk."""
        self.settings = self._load_json("settings.json")
        self.difficulties = self._load_json("difficulties.json")
        boss_data = self._load_json("bosses.json")
        self.bosses = boss_data.get("bosses", [])
        self.audio = self._load_json("audio.json")

        if not self.bosses:
            raise ValueError("data/bosses.json harus memiliki minimal 1 bos.")
        if not self.difficulties:
            raise ValueError("data/difficulties.json harus memiliki minimal 1 tingkat kesulitan.")

    def save_settings(self) -> None:
        """Persist current settings back to data/settings.json."""
        path = self.data_dir / "settings.json"
        with path.open("w", encoding="utf-8") as fh:
            json.dump(self.settings, fh, indent=2)
            fh.write("\n")

    @property
    def difficulty_keys(self) -> list[str]:
        return list(self.difficulties.keys())

    def get_difficulty(self, key: str) -> dict[str, Any]:
        if key in self.difficulties:
            return self.difficulties[key]
        first_key = self.difficulty_keys[0]
        return self.difficulties[first_key]

    def get_boss(self, index: int) -> dict[str, Any]:
        return self.bosses[index % len(self.bosses)]

    def resolve_path(self, relative_or_abs: str) -> Path | None:
        """Resolve an asset path relative to project root; return None if empty."""
        cleaned = (relative_or_abs or "").strip()
        if not cleaned:
            return None
        path = Path(cleaned)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path
