"""Sprite/image loader with graceful fallback to placeholder blocks."""

from __future__ import annotations

import pygame

from src.config import GameConfig


class SpriteLoader:
    """Caches optional images; returns None when an image slot is empty or missing."""

    def __init__(self, config: GameConfig) -> None:
        self.config = config
        self._cache: dict[tuple[str, int, int], pygame.Surface | None] = {}

    def clear(self) -> None:
        self._cache.clear()

    def load_image(self, raw_path: str, size: tuple[int, int]) -> pygame.Surface | None:
        key = ((raw_path or "").strip(), int(size[0]), int(size[1]))
        if key in self._cache:
            return self._cache[key]

        resolved = self.config.resolve_path(key[0])
        if not resolved or not resolved.is_file():
            self._cache[key] = None
            return None

        try:
            surface = pygame.image.load(str(resolved)).convert_alpha()
            scaled = pygame.transform.smoothscale(surface, (key[1], key[2]))
            self._cache[key] = scaled
            return scaled
        except pygame.error:
            self._cache[key] = None
            return None
