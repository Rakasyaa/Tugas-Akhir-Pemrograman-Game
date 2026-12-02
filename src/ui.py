"""UI helper components: fonts, buttons, panels, and crisp geometric arrows."""

from __future__ import annotations

from dataclasses import dataclass

import pygame


class FontBank:
    """Loads consistent cross-platform fonts using pygame.font.SysFont."""

    def __init__(self) -> None:
        self.title = pygame.font.SysFont("segoeui", 48, bold=True)
        self.heading = pygame.font.SysFont("segoeui", 30, bold=True)
        self.subheading = pygame.font.SysFont("segoeui", 22, bold=True)
        self.body = pygame.font.SysFont("segoeui", 18)
        self.body_bold = pygame.font.SysFont("segoeui", 18, bold=True)
        self.small = pygame.font.SysFont("segoeui", 14)
        self.small_bold = pygame.font.SysFont("segoeui", 14, bold=True)
        self.tiny = pygame.font.SysFont("segoeui", 12, bold=True)


@dataclass
class Button:
    """Clickable & keyboard-focusable rounded button."""

    rect: pygame.Rect
    label: str
    action: str
    accent: tuple[int, int, int] = (95, 185, 255)
    danger: bool = False

    def is_hovered(self, mouse_pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(mouse_pos)

    def draw(
        self,
        surface: pygame.Surface,
        fonts: FontBank,
        selected: bool = False,
        hovered: bool = False,
    ) -> None:
        active = selected or hovered
        if self.danger:
            base_bg = (88, 32, 42)
            active_bg = (165, 48, 64)
            border = (245, 95, 110) if active else (130, 58, 70)
        else:
            base_bg = (36, 44, 68)
            active_bg = (52, 68, 104)
            border = self.accent if active else (76, 92, 134)

        fill = active_bg if active else base_bg
        pygame.draw.rect(surface, fill, self.rect, border_radius=10)
        pygame.draw.rect(surface, border, self.rect, width=2 if active else 1, border_radius=10)

        text_color = (255, 255, 255) if active else (225, 232, 248)
        text_surf = fonts.body_bold.render(self.label, True, text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg_color: tuple[int, int, int],
    border_color: tuple[int, int, int],
    radius: int = 12,
    border_width: int = 2,
) -> None:
    pygame.draw.rect(surface, bg_color, rect, border_radius=radius)
    pygame.draw.rect(surface, border_color, rect, width=border_width, border_radius=radius)


def draw_arrow_icon(
    surface: pygame.Surface,
    direction: str,
    center: tuple[int, int],
    size: int,
    color: tuple[int, int, int],
) -> None:
    """Draw a crisp geometric arrow polygon (no font glyph dependencies)."""
    cx, cy = center
    half = size // 2
    shaft = max(3, size // 5)

    if direction == "UP":
        pts = [
            (cx, cy - half),
            (cx + half, cy),
            (cx + shaft, cy),
            (cx + shaft, cy + half),
            (cx - shaft, cy + half),
            (cx - shaft, cy),
            (cx - half, cy),
        ]
    elif direction == "DOWN":
        pts = [
            (cx, cy + half),
            (cx + half, cy),
            (cx + shaft, cy),
            (cx + shaft, cy - half),
            (cx - shaft, cy - half),
            (cx - shaft, cy),
            (cx - half, cy),
        ]
    elif direction == "LEFT":
        pts = [
            (cx - half, cy),
            (cx, cy - half),
            (cx, cy - shaft),
            (cx + half, cy - shaft),
            (cx + half, cy + shaft),
            (cx, cy + shaft),
            (cx, cy + half),
        ]
    elif direction == "RIGHT":
        pts = [
            (cx + half, cy),
            (cx, cy - half),
            (cx, cy - shaft),
            (cx - half, cy - shaft),
            (cx - half, cy + shaft),
            (cx, cy + shaft),
            (cx, cy + half),
        ]
    else:
        return

    pygame.draw.polygon(surface, color, pts)


def draw_placeholder_entity(
    surface: pygame.Surface,
    rect: pygame.Rect,
    color: tuple[int, int, int],
    is_boss: bool = False,
    angry: bool = False,
) -> None:
    """Draw a polished placeholder block with subtle shading and simple eyes."""
    shadow_rect = rect.move(0, 6)
    shadow_surf = pygame.Surface(shadow_rect.size, pygame.SRCALPHA)
    pygame.draw.rect(
        shadow_surf,
        (0, 0, 0, 90),
        shadow_surf.get_rect(),
        border_radius=14 if is_boss else 10,
    )
    surface.blit(shadow_surf, shadow_rect.topleft)

    border_col = tuple(min(255, c + 55) for c in color)
    pygame.draw.rect(surface, color, rect, border_radius=14 if is_boss else 10)
    pygame.draw.rect(surface, border_col, rect, width=3, border_radius=14 if is_boss else 10)

    # Top specular highlight bar
    highlight_rect = pygame.Rect(rect.left + 8, rect.top + 6, max(8, rect.width - 16), 8)
    highlight_col = tuple(min(255, c + 38) for c in color)
    pygame.draw.rect(surface, highlight_col, highlight_rect, border_radius=4)

    # Simple expressive eyes so placeholder blocks feel alive
    eye_y = rect.top + int(rect.height * 0.42)
    eye_dx = max(10, int(rect.width * 0.2))
    eye_r = max(4, rect.width // 14)

    left_eye = (rect.centerx - eye_dx, eye_y)
    right_eye = (rect.centerx + eye_dx, eye_y)
    eye_bg = (255, 245, 220) if is_boss else (240, 250, 255)
    pupil_col = (180, 20, 35) if (is_boss and angry) else (20, 26, 40)

    pygame.draw.circle(surface, eye_bg, left_eye, eye_r)
    pygame.draw.circle(surface, eye_bg, right_eye, eye_r)
    pygame.draw.circle(surface, pupil_col, left_eye, max(2, eye_r // 2))
    pygame.draw.circle(surface, pupil_col, right_eye, max(2, eye_r // 2))

    if is_boss and angry:
        # Angry brow lines during telegraph/strike
        pygame.draw.line(
            surface,
            (35, 10, 15),
            (left_eye[0] - eye_r, left_eye[1] - eye_r - 3),
            (left_eye[0] + eye_r, left_eye[1] - eye_r + 3),
            3,
        )
        pygame.draw.line(
            surface,
            (35, 10, 15),
            (right_eye[0] + eye_r, right_eye[1] - eye_r - 3),
            (right_eye[0] - eye_r, right_eye[1] - eye_r + 3),
            3,
        )
