"""Audio manager supporting optional BGM and SFX configured via JSON."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pygame

from src.config import GameConfig


class AudioManager:
    """Safely loads and plays BGM and SFX; silently skips empty/missing slots."""

    def __init__(self, config: GameConfig) -> None:
        self.config = config
        self.enabled = False
        self.muted = bool(config.settings.get("audio", {}).get("muted", False))
        self.bgm_volume = float(config.settings.get("audio", {}).get("bgm_volume", 0.5))
        self.sfx_volume = float(config.settings.get("audio", {}).get("sfx_volume", 0.7))
        self._sfx_cache: dict[str, pygame.mixer.Sound] = {}
        self._current_bgm_path: Path | None = None

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.enabled = True
        except pygame.error:
            self.enabled = False

        self.reload_audio()

    def reload_audio(self) -> None:
        """Reload SFX cache and apply volume settings from config."""
        audio_settings = self.config.settings.get("audio", {})
        self.bgm_volume = max(0.0, min(1.0, float(audio_settings.get("bgm_volume", 0.5))))
        self.sfx_volume = max(0.0, min(1.0, float(audio_settings.get("sfx_volume", 0.7))))
        self._sfx_cache.clear()

        if not self.enabled:
            return

        sfx_map: dict[str, Any] = self.config.audio.get("sfx", {})
        for name, raw_path in sfx_map.items():
            resolved = self.config.resolve_path(str(raw_path or ""))
            if resolved and resolved.is_file():
                try:
                    sound = pygame.mixer.Sound(str(resolved))
                    sound.set_volume(0.0 if self.muted else self.sfx_volume)
                    self._sfx_cache[name] = sound
                except pygame.error:
                    pass

        self._apply_volumes()

    def _apply_volumes(self) -> None:
        if not self.enabled:
            return
        pygame.mixer.music.set_volume(0.0 if self.muted else self.bgm_volume)
        for sound in self._sfx_cache.values():
            sound.set_volume(0.0 if self.muted else self.sfx_volume)

    def toggle_mute(self) -> bool:
        """Toggle mute state and return the new muted status."""
        self.muted = not self.muted
        self._apply_volumes()
        return self.muted

    def play_sfx(self, name: str) -> None:
        """Play a sound effect by its key in data/audio.json if available."""
        if not self.enabled or self.muted:
            return
        sound = self._sfx_cache.get(name)
        if sound is not None:
            sound.play()

    def play_bgm(self, track_key: str, override_path: str = "", loop: int = -1) -> None:
        """Play background music from override_path or data/audio.json[bgm][track_key]."""
        if not self.enabled:
            return

        raw_path = (override_path or "").strip()
        if not raw_path:
            bgm_map = self.config.audio.get("bgm", {})
            raw_path = str(bgm_map.get(track_key, "") or "").strip()

        resolved = self.config.resolve_path(raw_path)
        if not resolved or not resolved.is_file():
            self.stop_bgm()
            return

        if self._current_bgm_path == resolved and pygame.mixer.music.get_busy():
            return

        try:
            pygame.mixer.music.load(str(resolved))
            pygame.mixer.music.set_volume(0.0 if self.muted else self.bgm_volume)
            pygame.mixer.music.play(loop)
            self._current_bgm_path = resolved
        except pygame.error:
            self._current_bgm_path = None

    def stop_bgm(self) -> None:
        if not self.enabled:
            return
        pygame.mixer.music.stop()
        self._current_bgm_path = None
