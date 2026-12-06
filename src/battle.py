"""Turn-based battle state machine: Enemy Telegraph/Attack -> Player Combo Attack."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

import pygame

from src.assets import SpriteLoader
from src.audio import AudioManager
from src.config import GameConfig
from src.entities import (
    DIRECTIONS,
    DIRECTION_LABELS,
    KEY_TO_INPUT,
    OPPOSITE_DIRECTION,
    BossEntity,
    FloatingText,
    Particle,
    PlayerEntity,
    build_boss_from_config,
    build_player_from_config,
    spawn_particles,
)


@dataclass
class BattleStats:
    boss_name: str = ""
    difficulty_label: str = ""
    turns_played: int = 1
    dodges: int = 0
    perfect_dodges: int = 0
    hits_taken: int = 0
    combos_completed: int = 0
    combos_failed: int = 0
    combo_keys_hit: int = 0
    combo_keys_wrong: int = 0
    boss_hp_remaining: int = 0
    boss_hp_max: int = 0
    player_hp_remaining: int = 0
    player_hp_max: int = 0


class BattleEngine:
    """Runs the turn-based boss fight logic cleanly decoupled from rendering."""

    PHASE_ENEMY_BANNER = "ENEMY_BANNER"
    PHASE_ENEMY_TELEGRAPH = "ENEMY_TELEGRAPH"
    PHASE_ENEMY_STRIKE = "ENEMY_STRIKE"
    PHASE_ENEMY_COOLDOWN = "ENEMY_COOLDOWN"
    PHASE_PLAYER_BANNER = "PLAYER_BANNER"
    PHASE_PLAYER_COMBO = "PLAYER_COMBO"
    PHASE_ATTACK_RESULT = "ATTACK_RESULT"
    PHASE_VICTORY = "VICTORY"
    PHASE_GAMEOVER = "GAMEOVER"

    def __init__(
        self,
        config: GameConfig,
        audio: AudioManager,
        sprite_loader: SpriteLoader,
        boss_index: int,
        difficulty_key: str,
        arena_center: tuple[float, float],
    ) -> None:
        self.config = config
        self.audio = audio
        self.sprite_loader = sprite_loader
        self.boss_index = boss_index
        self.difficulty_key = difficulty_key
        self.arena_center = arena_center

        self.settings = config.settings
        self.combat_cfg = self.settings.get("combat", {})
        self.theme = self.settings.get("theme", {})
        self.difficulty = config.get_difficulty(difficulty_key)
        self.boss_cfg = config.get_boss(boss_index)

        self.player: PlayerEntity = build_player_from_config(
            self.settings, self.difficulty, arena_center, sprite_loader
        )
        self.boss: BossEntity = build_boss_from_config(
            self.boss_cfg, arena_center, sprite_loader
        )

        # Difficulty & boss speed parameters
        self.enemy_attack_count = max(1, int(self.difficulty.get("enemy_attack_count", 5)))
        self.player_combo_length = max(1, int(self.difficulty.get("player_combo_length", 5)))
        speed_mult = max(0.25, float(self.difficulty.get("attack_speed_multiplier", 1.0)))
        combined_speed = self.boss.attack_speed * speed_mult

        self.telegraph_time = max(0.28, self.boss.telegraph_duration / combined_speed)
        self.strike_time = max(0.20, self.boss.attack_duration / combined_speed)
        self.cooldown_time = max(0.18, self.boss.cooldown_duration / combined_speed)

        self.combo_time_per_key = max(0.35, float(self.difficulty.get("combo_time_per_key", 1.0)))
        self.combo_wrong_penalty = float(self.combat_cfg.get("combo_wrong_penalty_seconds", 0.45))
        self.combo_reset_on_wrong = bool(self.combat_cfg.get("combo_reset_on_wrong", True))
        self.combo_wrong_self_damage = max(0, int(self.difficulty.get("combo_wrong_self_damage", 0)))
        self.dodge_rule = str(self.combat_cfg.get("dodge_rule", "avoid"))
        self.center_is_danger = bool(self.combat_cfg.get("center_is_danger", True))
        self.combo_keys_pool: list[str] = list(
            self.combat_cfg.get("combo_keys", ["UP", "DOWN", "LEFT", "RIGHT", "SPACE"])
        )
        self.turn_banner_duration = float(self.combat_cfg.get("turn_banner_duration", 1.15))
        self.attack_result_duration = float(self.combat_cfg.get("attack_result_duration", 1.0))

        # Turn & phase tracking
        self.turn_number = 1
        self.phase = self.PHASE_ENEMY_BANNER
        self.phase_timer = self.turn_banner_duration
        self.phase_duration = self.turn_banner_duration
        self.banner_title = f"TURN {self.turn_number} - FASE BERTAHAN"
        self.banner_subtitle = "Amati aba-aba bos dan menghindar dengan tombol Panah!"

        # Enemy attack tracking
        self.current_attack_index = 0
        self.current_attack_dir: str | None = None
        self.strike_resolved = False

        # Player combo tracking
        self.combo_sequence: list[str] = []
        self.combo_index = 0
        self.combo_timer = 0.0
        self.combo_max_time = 1.0
        self.combo_wrong_flash = 0.0
        self.last_attack_success = False

        # Juice: particles, floating texts, screen shake
        self.particles: list[Particle] = []
        self.floating_texts: list[FloatingText] = []
        self.shake_timer = 0.0
        self.shake_intensity = 0.0

        # Stats
        self.stats = BattleStats(
            boss_name=self.boss.name,
            difficulty_label=str(self.difficulty.get("label", difficulty_key)),
            boss_hp_remaining=self.boss.hp_turns,
            boss_hp_max=self.boss.max_hp_turns,
            player_hp_remaining=self.player.hp,
            player_hp_max=self.player.max_hp,
        )

        # Start battle BGM (boss override or default battle BGM)
        self.audio.play_bgm("battle", override_path=self.boss.bgm_path)

    def is_finished(self) -> bool:
        return self.phase in (self.PHASE_VICTORY, self.PHASE_GAMEOVER)

    def _add_shake(self, duration: float, intensity: float) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def _add_floating_text(
        self, text: str, x: float, y: float, color: tuple[int, int, int], life: float = 0.95
    ) -> None:
        self.floating_texts.append(
            FloatingText(text=text, x=x, y=y, color=color, life=life, max_life=life)
        )

    def _enter_phase(self, phase: str, duration: float) -> None:
        self.phase = phase
        self.phase_timer = duration
        self.phase_duration = max(0.01, duration)

    def _start_enemy_turn(self) -> None:
        self.current_attack_index = 0
        self.current_attack_dir = None
        self.boss.state = "IDLE"
        self.boss.set_lunge(None)
        self.banner_title = f"TURN {self.turn_number} - FASE BERTAHAN"
        self.banner_subtitle = f"Hindari {self.enemy_attack_count} serangan bos dengan tombol Panah!"
        self._enter_phase(self.PHASE_ENEMY_BANNER, self.turn_banner_duration)

    def _start_next_enemy_attack(self) -> None:
        if self.current_attack_index >= self.enemy_attack_count:
            self._start_player_turn()
            return

        self.current_attack_index += 1
        self.current_attack_dir = random.choice(DIRECTIONS)
        self.strike_resolved = False
        self.boss.state = "TELEGRAPH"
        self.boss.set_lunge(None)
        self.audio.play_sfx("telegraph")
        self._enter_phase(self.PHASE_ENEMY_TELEGRAPH, self.telegraph_time)

    def _start_enemy_strike(self) -> None:
        self.boss.state = "STRIKE"
        self.boss.set_lunge(self.current_attack_dir, distance=32.0)
        self.strike_resolved = False
        self.audio.play_sfx("boss_attack")
        self._add_shake(0.14, 5.0)
        self._enter_phase(self.PHASE_ENEMY_STRIKE, self.strike_time)

    def _resolve_enemy_strike(self) -> None:
        self.strike_resolved = True
        attack_dir = self.current_attack_dir
        player_slot = self.player.current_slot

        if self.dodge_rule == "opposite":
            is_safe = player_slot == OPPOSITE_DIRECTION.get(attack_dir or "")
            is_perfect = is_safe
        else:
            hit_center = self.center_is_danger and player_slot == "CENTER"
            hit_lane = player_slot == attack_dir
            is_safe = not (hit_center or hit_lane)
            is_perfect = is_safe and (player_slot == OPPOSITE_DIRECTION.get(attack_dir or ""))

        if is_safe:
            self.player.trigger_dodge_flash()
            self.stats.dodges += 1
            if is_perfect:
                self.stats.perfect_dodges += 1
                self.audio.play_sfx("perfect_dodge")
                self._add_floating_text(
                    "PERFECT DODGE!",
                    self.player.x,
                    self.player.y - 42,
                    tuple(self.theme.get("combo_active", [255, 215, 80])),
                )
                spawn_particles(
                    self.particles,
                    self.player.x,
                    self.player.y,
                    tuple(self.theme.get("combo_active", [255, 215, 80])),
                    count=18,
                )
            else:
                self.audio.play_sfx("dodge_success")
                self._add_floating_text(
                    "HINDAR!",
                    self.player.x,
                    self.player.y - 42,
                    tuple(self.theme.get("success", [80, 220, 140])),
                )
                spawn_particles(
                    self.particles,
                    self.player.x,
                    self.player.y,
                    tuple(self.theme.get("success", [80, 220, 140])),
                    count=12,
                )
        else:
            self.player.take_damage(1)
            self.stats.hits_taken += 1
            self.audio.play_sfx("player_hit")
            self._add_shake(0.28, 12.0)
            self._add_floating_text(
                "KENA! -1 HP",
                self.player.x,
                self.player.y - 42,
                tuple(self.theme.get("danger", [245, 78, 92])),
            )
            spawn_particles(
                self.particles,
                self.player.x,
                self.player.y,
                tuple(self.theme.get("danger", [245, 78, 92])),
                count=22,
            )

            if self.player.hp <= 0:
                self._finish_battle(victory=False)

    def _start_player_turn(self) -> None:
        self.current_attack_dir = None
        self.boss.state = "IDLE"
        self.boss.set_lunge(None)
        self.banner_title = f"TURN {self.turn_number} - FASE MENYERANG!"
        self.banner_subtitle = (
            f"Tekan {self.player_combo_length} kombinasi tombol sebelum waktu habis!"
        )
        self._enter_phase(self.PHASE_PLAYER_BANNER, max(0.75, self.turn_banner_duration * 0.8))

    def _start_player_combo(self) -> None:
        # Random combo with replacement (duplicates/doubles allowed)
        self.combo_sequence = random.choices(self.combo_keys_pool, k=self.player_combo_length)
        self.combo_index = 0
        self.combo_max_time = self.player_combo_length * self.combo_time_per_key
        self.combo_timer = self.combo_max_time
        self.combo_wrong_flash = 0.0
        self._enter_phase(self.PHASE_PLAYER_COMBO, self.combo_max_time)

    def _complete_player_combo(self, success: bool) -> None:
        self.last_attack_success = success
        if success:
            self.stats.combos_completed += 1
            self.boss.take_turn_damage(1)
            self.audio.play_sfx("combo_complete")
            self.audio.play_sfx("boss_hit")
            self._add_shake(0.32, 13.0)
            self._add_floating_text(
                "SERANGAN SUKSES! -1 TURN HP",
                self.boss.x,
                self.boss.y - 75,
                tuple(self.theme.get("success", [80, 220, 140])),
                life=1.15,
            )
            spawn_particles(
                self.particles,
                self.boss.x,
                self.boss.y,
                tuple(self.theme.get("combo_active", [255, 215, 80])),
                count=30,
                speed_range=(110.0, 320.0),
            )
            self.banner_title = "SERANGAN BERHASIL!"
            self.banner_subtitle = f"Sisa darah {self.boss.name}: {self.boss.hp_turns} turn"
            if self.boss.hp_turns <= 0:
                self._finish_battle(victory=True)
                return
        else:
            self.stats.combos_failed += 1
            self.audio.play_sfx("combo_key_wrong")
            self._add_shake(0.20, 7.0)
            self._add_floating_text(
                "WAKTU HABIS! SERANGAN GAGAL!",
                self.player.x,
                self.player.y - 50,
                tuple(self.theme.get("danger", [245, 78, 92])),
                life=1.1,
            )
            self.banner_title = "SERANGAN GAGAL!"
            self.banner_subtitle = "Bersiap menghadapi giliran bos berikutnya!"

        self._enter_phase(self.PHASE_ATTACK_RESULT, self.attack_result_duration)

    def _finish_battle(self, victory: bool) -> None:
        self.sync_stats()
        self.audio.stop_bgm()
        if victory:
            self.phase = self.PHASE_VICTORY
            self.audio.play_sfx("boss_defeated")
            self.audio.play_sfx("victory")
        else:
            self.phase = self.PHASE_GAMEOVER
            self.audio.play_sfx("player_defeated")
            self.audio.play_sfx("gameover")

    def sync_stats(self) -> None:
        self.stats.turns_played = self.turn_number
        self.stats.boss_hp_remaining = self.boss.hp_turns
        self.stats.boss_hp_max = self.boss.max_hp_turns
        self.stats.player_hp_remaining = self.player.hp
        self.stats.player_hp_max = self.player.max_hp

    def _can_dodge_move(self) -> bool:
        return self.phase in (
            self.PHASE_ENEMY_BANNER,
            self.PHASE_ENEMY_TELEGRAPH,
            self.PHASE_ENEMY_STRIKE,
            self.PHASE_ENEMY_COOLDOWN,
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.is_finished():
            return

        if event.type == pygame.KEYDOWN:
            mapped = KEY_TO_INPUT.get(event.key)
            if mapped in DIRECTIONS:
                if self._can_dodge_move():
                    if self.player.set_slot(mapped):
                        self.audio.play_sfx("player_move")
                elif self.phase == self.PHASE_PLAYER_COMBO:
                    self._handle_combo_input(mapped)
            elif mapped == "SPACE" and self.phase == self.PHASE_PLAYER_COMBO:
                self._handle_combo_input("SPACE")

    def _handle_combo_input(self, pressed_key: str) -> None:
        if self.combo_index >= len(self.combo_sequence):
            return

        expected = self.combo_sequence[self.combo_index]
        if pressed_key == expected:
            self.combo_index += 1
            self.stats.combo_keys_hit += 1
            self.audio.play_sfx("combo_key_ok")
            self.player.trigger_attack_lunge((self.boss.x, self.boss.y))
            spawn_particles(
                self.particles,
                self.boss.x + random.uniform(-35, 35),
                self.boss.y + random.uniform(-35, 35),
                tuple(self.theme.get("accent", [95, 185, 255])),
                count=10,
                speed_range=(70.0, 200.0),
            )
            if self.combo_index >= len(self.combo_sequence):
                self._complete_player_combo(success=True)
        else:
            self.stats.combo_keys_wrong += 1
            self.combo_wrong_flash = 0.28
            self.combo_timer = max(0.0, self.combo_timer - self.combo_wrong_penalty)
            if self.combo_reset_on_wrong:
                self.combo_index = 0

            danger_col = tuple(self.theme.get("danger", [245, 78, 92]))
            if self.combo_wrong_self_damage > 0:
                self.player.take_damage(self.combo_wrong_self_damage)
                self.stats.hits_taken += self.combo_wrong_self_damage
                self.audio.play_sfx("player_hit")
                self._add_shake(0.24, 11.0)
                spawn_particles(self.particles, self.player.x, self.player.y, danger_col, count=18)
                self._add_floating_text(
                    f"SALAH! KENA SERANG SENDIRI -{self.combo_wrong_self_damage} HP",
                    self.player.x,
                    self.player.y - 46,
                    danger_col,
                    life=0.85,
                )
                if self.player.hp <= 0:
                    self._finish_battle(victory=False)
                    return
            else:
                self.audio.play_sfx("combo_key_wrong")
                self._add_shake(0.14, 6.0)
                msg = "SALAH! ULANG KOMBO!" if self.combo_reset_on_wrong else f"SALAH! ({DIRECTION_LABELS.get(expected, expected)})"
                self._add_floating_text(
                    msg,
                    self.player.x,
                    self.player.y - 46,
                    danger_col,
                    life=0.7,
                )

            if self.combo_timer <= 0:
                self._complete_player_combo(success=False)

    def update(self, dt: float) -> None:
        if self.is_finished():
            return

        # Update particles & floating texts
        self.particles = [p for p in self.particles if p.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer <= 0:
                self.shake_intensity = 0.0

        if self.combo_wrong_flash > 0:
            self.combo_wrong_flash = max(0.0, self.combo_wrong_flash - dt)

        self.player.update(dt)
        self.boss.update(dt)

        # Phase state machine
        if self.phase == self.PHASE_ENEMY_BANNER:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._start_next_enemy_attack()

        elif self.phase == self.PHASE_ENEMY_TELEGRAPH:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._start_enemy_strike()

        elif self.phase == self.PHASE_ENEMY_STRIKE:
            self.phase_timer -= dt
            elapsed = self.phase_duration - self.phase_timer
            # Give 0.05s grace window at the start of the strike so last-moment dodges feel great
            if not self.strike_resolved and elapsed >= min(0.05, self.phase_duration * 0.25):
                self._resolve_enemy_strike()
                if self.is_finished():
                    return
            if self.phase_timer <= 0:
                self.boss.state = "IDLE"
                self.boss.set_lunge(None)
                self._enter_phase(self.PHASE_ENEMY_COOLDOWN, self.cooldown_time)

        elif self.phase == self.PHASE_ENEMY_COOLDOWN:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._start_next_enemy_attack()

        elif self.phase == self.PHASE_PLAYER_BANNER:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self._start_player_combo()

        elif self.phase == self.PHASE_PLAYER_COMBO:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo_timer = 0.0
                self._complete_player_combo(success=False)

        elif self.phase == self.PHASE_ATTACK_RESULT:
            self.phase_timer -= dt
            if self.phase_timer <= 0:
                self.turn_number += 1
                self._start_enemy_turn()

        self.sync_stats()

    def get_shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0 or self.shake_intensity <= 0:
            return (0, 0)
        strength = self.shake_intensity * min(1.0, self.shake_timer / 0.2)
        return (
            int(random.uniform(-strength, strength)),
            int(random.uniform(-strength, strength)),
        )

    def get_danger_zones(self) -> set[str]:
        """Return set of arena slots currently threatened by the boss attack."""
        if self.phase not in (self.PHASE_ENEMY_TELEGRAPH, self.PHASE_ENEMY_STRIKE):
            return set()
        if not self.current_attack_dir:
            return set()
        if self.dodge_rule == "opposite":
            safe = OPPOSITE_DIRECTION[self.current_attack_dir]
            return {slot for slot in ("CENTER", "UP", "DOWN", "LEFT", "RIGHT") if slot != safe}
        zones = {self.current_attack_dir}
        if self.center_is_danger:
            zones.add("CENTER")
        return zones
