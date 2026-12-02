"""Entities, particles, floating texts, and arena positions."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

import pygame

DIRECTIONS = ("UP", "DOWN", "LEFT", "RIGHT")

OPPOSITE_DIRECTION = {
    "UP": "DOWN",
    "DOWN": "UP",
    "LEFT": "RIGHT",
    "RIGHT": "LEFT",
}

DIRECTION_LABELS = {
    "IDLE": "TENGAH",
    "UP": "ATAS",
    "DOWN": "BAWAH",
    "LEFT": "KIRI",
    "RIGHT": "KANAN",
    "SPACE": "SPASI",
}

KEY_TO_INPUT = {
    pygame.K_UP: "UP",
    pygame.K_DOWN: "DOWN",
    pygame.K_LEFT: "LEFT",
    pygame.K_RIGHT: "RIGHT",
    pygame.K_SPACE: "SPACE",
}


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    size: float
    life: float
    max_life: float

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.94
        self.vy *= 0.94
        self.life -= dt
        return self.life > 0

    def draw(self, surface: pygame.Surface) -> None:
        alpha = max(0.0, min(1.0, self.life / self.max_life))
        radius = max(1, int(self.size * alpha))
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), radius)


@dataclass
class FloatingText:
    text: str
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 1.0
    max_life: float = 1.0
    vy: float = -55.0

    def update(self, dt: float) -> bool:
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0


@dataclass
class PlayerEntity:
    """Player character that moves between Center (Idle) and Up/Down/Left/Right."""

    name: str
    max_hp: int
    hp: int
    size: tuple[int, int]
    color: tuple[int, int, int]
    dodge_color: tuple[int, int, int]
    hit_color: tuple[int, int, int]
    image_path: str
    move_speed: float
    tap_hold_duration: float
    positions: dict[str, tuple[float, float]]

    current_slot: str = "IDLE"
    x: float = 0.0
    y: float = 0.0
    tap_hold_timer: float = 0.0
    hit_flash: float = 0.0
    dodge_flash: float = 0.0
    attack_lunge: float = 0.0
    lunge_target: tuple[float, float] = (0.0, 0.0)
    sprite: pygame.Surface | None = None

    def __post_init__(self) -> None:
        idle = self.positions["IDLE"]
        self.x, self.y = idle
        self.lunge_target = idle

    def set_slot(self, slot: str, reset_hold: bool = True) -> bool:
        changed = slot != self.current_slot
        self.current_slot = slot
        if reset_hold and slot != "IDLE":
            self.tap_hold_timer = self.tap_hold_duration
        return changed

    def trigger_attack_lunge(self, boss_pos: tuple[float, float]) -> None:
        self.attack_lunge = 0.16
        self.lunge_target = boss_pos

    def take_damage(self, amount: int = 1) -> None:
        self.hp = max(0, self.hp - amount)
        self.hit_flash = 0.35

    def trigger_dodge_flash(self) -> None:
        self.dodge_flash = 0.30

    def update(self, dt: float, held_direction: str | None, allow_dodge_move: bool) -> None:
        if allow_dodge_move:
            if held_direction in DIRECTIONS:
                self.current_slot = held_direction
                self.tap_hold_timer = self.tap_hold_duration
            else:
                if self.tap_hold_timer > 0:
                    self.tap_hold_timer = max(0.0, self.tap_hold_timer - dt)
                if self.tap_hold_timer <= 0:
                    self.current_slot = "IDLE"
        else:
            self.current_slot = "IDLE"
            self.tap_hold_timer = 0.0

        tx, ty = self.positions[self.current_slot]
        if self.attack_lunge > 0:
            self.attack_lunge = max(0.0, self.attack_lunge - dt)
            # Pull quickly toward boss during attack animation
            bx, by = self.lunge_target
            tx = tx + (bx - tx) * 0.45
            ty = ty + (by - ty) * 0.45

        lerp = min(1.0, self.move_speed * dt)
        self.x += (tx - self.x) * lerp
        self.y += (ty - self.y) * lerp

        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.dodge_flash > 0:
            self.dodge_flash = max(0.0, self.dodge_flash - dt)

    def get_draw_color(self) -> tuple[int, int, int]:
        if self.hit_flash > 0:
            return self.hit_color
        if self.dodge_flash > 0:
            return self.dodge_color
        return self.color


@dataclass
class BossEntity:
    """Boss standing in the center of the arena with HP measured in turns."""

    boss_id: str
    name: str
    description: str
    max_hp_turns: int
    hp_turns: int
    attack_speed: float
    telegraph_duration: float
    attack_duration: float
    cooldown_duration: float
    size: tuple[int, int]
    color: tuple[int, int, int]
    telegraph_color: tuple[int, int, int]
    attack_color: tuple[int, int, int]
    image_path: str
    bgm_path: str
    home_pos: tuple[float, float]

    x: float = 0.0
    y: float = 0.0
    state: str = "IDLE"  # IDLE, TELEGRAPH, STRIKE, HURT
    pulse_time: float = 0.0
    hurt_flash: float = 0.0
    lunge_offset: tuple[float, float] = (0.0, 0.0)
    sprite: pygame.Surface | None = None

    def __post_init__(self) -> None:
        self.x, self.y = self.home_pos

    def take_turn_damage(self, turns: int = 1) -> None:
        self.hp_turns = max(0, self.hp_turns - turns)
        self.hurt_flash = 0.45

    def set_lunge(self, direction: str | None, distance: float = 28.0) -> None:
        offsets = {
            "UP": (0.0, -distance),
            "DOWN": (0.0, distance),
            "LEFT": (-distance, 0.0),
            "RIGHT": (distance, 0.0),
        }
        self.lunge_offset = offsets.get(direction or "", (0.0, 0.0))

    def update(self, dt: float) -> None:
        self.pulse_time += dt
        if self.hurt_flash > 0:
            self.hurt_flash = max(0.0, self.hurt_flash - dt)

        bob_y = math.sin(self.pulse_time * 3.0) * 5.0
        tx = self.home_pos[0] + self.lunge_offset[0]
        ty = self.home_pos[1] + self.lunge_offset[1] + bob_y
        lerp = min(1.0, 14.0 * dt)
        self.x += (tx - self.x) * lerp
        self.y += (ty - self.y) * lerp

    def get_draw_color(self) -> tuple[int, int, int]:
        if self.hurt_flash > 0:
            return (255, 255, 255)
        if self.state == "TELEGRAPH":
            blink = 0.5 + 0.5 * math.sin(self.pulse_time * 22.0)
            return tuple(
                int(self.color[i] + (self.telegraph_color[i] - self.color[i]) * blink)
                for i in range(3)
            )
        if self.state == "STRIKE":
            return self.attack_color
        return self.color


def spawn_particles(
    particles: list[Particle],
    x: float,
    y: float,
    color: tuple[int, int, int],
    count: int = 14,
    speed_range: tuple[float, float] = (80.0, 260.0),
) -> None:
    for _ in range(count):
        angle = random.uniform(0.0, math.tau)
        speed = random.uniform(*speed_range)
        life = random.uniform(0.25, 0.6)
        particles.append(
            Particle(
                x=x,
                y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                color=color,
                size=random.uniform(3.0, 7.0),
                life=life,
                max_life=life,
            )
        )


def build_player_from_config(
    settings: dict[str, Any],
    difficulty: dict[str, Any],
    arena_center: tuple[float, float],
    sprite_loader: Any,
) -> PlayerEntity:
    p_cfg = settings["player"]
    cx, cy = arena_center
    dx = float(p_cfg.get("dodge_offset_x", 270))
    dy = float(p_cfg.get("dodge_offset_y", 195))
    idle_y = float(p_cfg.get("idle_offset_y", 105))

    positions = {
        "IDLE": (cx, cy + idle_y),
        "UP": (cx, cy - dy),
        "DOWN": (cx, cy + dy),
        "LEFT": (cx - dx, cy),
        "RIGHT": (cx + dx, cy),
    }

    base_hp = int(p_cfg.get("max_hp", 5))
    hp_bonus = int(difficulty.get("player_hp_bonus", 0))
    total_hp = max(1, base_hp + hp_bonus)
    size = (int(p_cfg["size"][0]), int(p_cfg["size"][1]))

    player = PlayerEntity(
        name=str(p_cfg.get("name", "Pahlawan")),
        max_hp=total_hp,
        hp=total_hp,
        size=size,
        color=tuple(p_cfg.get("color", [70, 195, 255])),
        dodge_color=tuple(p_cfg.get("dodge_color", [120, 240, 180])),
        hit_color=tuple(p_cfg.get("hit_color", [255, 85, 85])),
        image_path=str(p_cfg.get("image", "")),
        move_speed=float(p_cfg.get("move_speed", 18.0)),
        tap_hold_duration=float(p_cfg.get("tap_hold_duration", 0.28)),
        positions=positions,
    )
    player.sprite = sprite_loader.load_image(player.image_path, size)
    return player


def build_boss_from_config(
    boss_cfg: dict[str, Any],
    arena_center: tuple[float, float],
    sprite_loader: Any,
) -> BossEntity:
    size = (int(boss_cfg["size"][0]), int(boss_cfg["size"][1]))
    hp_turns = max(1, int(boss_cfg.get("hp_turns", 3)))
    boss = BossEntity(
        boss_id=str(boss_cfg.get("id", "boss")),
        name=str(boss_cfg.get("name", "Bos")),
        description=str(boss_cfg.get("description", "")),
        max_hp_turns=hp_turns,
        hp_turns=hp_turns,
        attack_speed=max(0.2, float(boss_cfg.get("attack_speed", 1.0))),
        telegraph_duration=max(0.25, float(boss_cfg.get("telegraph_duration", 0.8))),
        attack_duration=max(0.2, float(boss_cfg.get("attack_duration", 0.35))),
        cooldown_duration=max(0.18, float(boss_cfg.get("cooldown_duration", 0.4))),
        size=size,
        color=tuple(boss_cfg.get("color", [180, 90, 210])),
        telegraph_color=tuple(boss_cfg.get("telegraph_color", [255, 200, 70])),
        attack_color=tuple(boss_cfg.get("attack_color", [245, 75, 95])),
        image_path=str(boss_cfg.get("image", "")),
        bgm_path=str(boss_cfg.get("bgm", "")),
        home_pos=arena_center,
    )
    boss.sprite = sprite_loader.load_image(boss.image_path, size)
    return boss
