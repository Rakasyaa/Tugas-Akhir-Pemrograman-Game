"""Screen renderers for Main Menu, Battle Screen, Pause Overlay, Victory, and Game Over."""

from __future__ import annotations

import math
from typing import Any

import pygame

from src.battle import BattleEngine, BattleStats
from src.config import GameConfig
from src.entities import DIRECTION_LABELS
from src.ui import Button, FontBank, draw_arrow_icon, draw_panel, draw_placeholder_entity


class GameRenderer:
    """Renders all game screens cleanly based on JSON theme colors."""

    def __init__(self, config: GameConfig, fonts: FontBank) -> None:
        self.config = config
        self.fonts = fonts

    @property
    def theme(self) -> dict[str, Any]:
        return self.config.settings.get("theme", {})

    def _c(self, key: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
        val = self.theme.get(key)
        if isinstance(val, list) and len(val) == 3:
            return (int(val[0]), int(val[1]), int(val[2]))
        return fallback

    # ------------------------------------------------------------------
    # MENU UTAMA
    # ------------------------------------------------------------------
    def draw_main_menu(
        self,
        surface: pygame.Surface,
        boss_index: int,
        difficulty_key: str,
        buttons: list[Button],
        selected_button: int,
        mouse_pos: tuple[int, int],
        muted: bool,
        toast_message: str,
        boss_preview_sprite: pygame.Surface | None,
    ) -> dict[str, pygame.Rect]:
        w, h = surface.get_size()
        surface.fill(self._c("bg_color", (18, 22, 34)))

        # Decorative subtle grid
        grid_col = (25, 31, 48)
        for gx in range(0, w, 48):
            pygame.draw.line(surface, grid_col, (gx, 0), (gx, h), 1)
        for gy in range(0, h, 48):
            pygame.draw.line(surface, grid_col, (0, gy), (w, gy), 1)

        # Header
        title_surf = self.fonts.title.render("SHADOW DODGE", True, self._c("accent", (95, 185, 255)))
        surface.blit(title_surf, title_surf.get_rect(center=(w // 2, 58)))

        sub_surf = self.fonts.body.render(
            "Turn-Based Boss Battle  |  Hindari Serangan & Balas Dengan Kombo!",
            True,
            self._c("text_secondary", (155, 168, 200)),
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(w // 2, 98)))

        interactive_rects: dict[str, pygame.Rect] = {}

        # Left Card: Boss Selection
        boss_card = pygame.Rect(54, 130, 440, 290)
        draw_panel(
            surface,
            boss_card,
            self._c("panel_color", (28, 34, 52)),
            self._c("panel_border", (68, 82, 120)),
        )
        boss_cfg = self.config.get_boss(boss_index)
        boss_hdr = self.fonts.subheading.render(
            f"PILIH BOS ({boss_index + 1}/{len(self.config.bosses)})",
            True,
            self._c("text_primary", (240, 244, 255)),
        )
        surface.blit(boss_hdr, (boss_card.left + 20, boss_card.top + 16))

        prev_boss_rect = pygame.Rect(boss_card.left + 20, boss_card.top + 96, 42, 48)
        next_boss_rect = pygame.Rect(boss_card.right - 62, boss_card.top + 96, 42, 48)
        interactive_rects["boss_prev"] = prev_boss_rect
        interactive_rects["boss_next"] = next_boss_rect

        for r, direction in ((prev_boss_rect, "LEFT"), (next_boss_rect, "RIGHT")):
            hovered = r.collidepoint(mouse_pos)
            draw_panel(
                surface,
                r,
                (52, 66, 98) if hovered else (38, 46, 70),
                self._c("accent", (95, 185, 255)) if hovered else (76, 92, 134),
                radius=8,
            )
            draw_arrow_icon(surface, direction, r.center, 18, (240, 245, 255))

        # Boss placeholder/sprite preview
        preview_rect = pygame.Rect(0, 0, 88, 88)
        preview_rect.center = (boss_card.centerx, boss_card.top + 114)
        if boss_preview_sprite is not None:
            scaled = pygame.transform.smoothscale(boss_preview_sprite, preview_rect.size)
            surface.blit(scaled, preview_rect.topleft)
        else:
            bcol = tuple(boss_cfg.get("color", [150, 120, 220]))
            draw_placeholder_entity(surface, preview_rect, bcol, is_boss=True)

        bname = self.fonts.subheading.render(
            str(boss_cfg.get("name", "Bos")), True, self._c("text_primary", (240, 244, 255))
        )
        surface.blit(bname, bname.get_rect(center=(boss_card.centerx, boss_card.top + 182)))

        bdesc = self.fonts.small.render(
            str(boss_cfg.get("description", "")), True, self._c("text_secondary", (155, 168, 200))
        )
        surface.blit(bdesc, bdesc.get_rect(center=(boss_card.centerx, boss_card.top + 208)))

        hp_turns = int(boss_cfg.get("hp_turns", 3))
        atk_spd = float(boss_cfg.get("attack_speed", 1.0))
        bstats = self.fonts.small_bold.render(
            f"Darah: {hp_turns} Turn Mati   |   Kecepatan: {atk_spd:.2f}x",
            True,
            self._c("warning", (255, 190, 65)),
        )
        surface.blit(bstats, bstats.get_rect(center=(boss_card.centerx, boss_card.top + 244)))

        hint_b = self.fonts.tiny.render(
            "Ubah bos & darah di data/bosses.json  |  Ganti: A / D atau Klik Panah",
            True,
            (115, 128, 162),
        )
        surface.blit(hint_b, hint_b.get_rect(center=(boss_card.centerx, boss_card.bottom - 18)))

        # Right Card: Difficulty Selection & Action Buttons
        right_card = pygame.Rect(522, 130, 448, 290)
        draw_panel(
            surface,
            right_card,
            self._c("panel_color", (28, 34, 52)),
            self._c("panel_border", (68, 82, 120)),
        )
        diff_hdr = self.fonts.subheading.render(
            "TINGKAT KESULITAN", True, self._c("text_primary", (240, 244, 255))
        )
        surface.blit(diff_hdr, (right_card.left + 20, right_card.top + 16))

        diff_keys = self.config.difficulty_keys
        pill_gap = 12
        pill_w = (right_card.width - 40 - pill_gap * (len(diff_keys) - 1)) // max(1, len(diff_keys))
        for idx, dkey in enumerate(diff_keys):
            ddata = self.config.get_difficulty(dkey)
            pill = pygame.Rect(
                right_card.left + 20 + idx * (pill_w + pill_gap),
                right_card.top + 58,
                pill_w,
                50,
            )
            interactive_rects[f"diff:{dkey}"] = pill
            is_sel = dkey == difficulty_key
            dcol = tuple(ddata.get("color", [95, 185, 255]))
            draw_panel(
                surface,
                pill,
                (48, 60, 88) if is_sel else (34, 41, 62),
                dcol if is_sel else (68, 82, 120),
                radius=10,
                border_width=3 if is_sel else 1,
            )
            lbl = self.fonts.body_bold.render(
                str(ddata.get("label", dkey)),
                True,
                dcol if is_sel else self._c("text_secondary", (155, 168, 200)),
            )
            surface.blit(lbl, lbl.get_rect(center=pill.center))

        cur_diff = self.config.get_difficulty(difficulty_key)
        ddesc = self.fonts.small.render(
            str(cur_diff.get("description", "")), True, self._c("text_secondary", (155, 168, 200))
        )
        surface.blit(ddesc, (right_card.left + 20, right_card.top + 124))

        atk_cnt = int(cur_diff.get("enemy_attack_count", 5))
        cmb_len = int(cur_diff.get("player_combo_length", 5))
        spd_m = float(cur_diff.get("attack_speed_multiplier", 1.0))
        hp_base = int(self.config.settings["player"].get("max_hp", 5))
        hp_tot = max(1, hp_base + int(cur_diff.get("player_hp_bonus", 0)))

        details = [
            f"Serangan Bos / Turn : {atk_cnt}x",
            f"Kombinasi Serangan  : {cmb_len} tombol (Panah + Spasi)",
            f"Pengali Kecepatan   : {spd_m:.2f}x   |   HP Pemain: {hp_tot}",
        ]
        for i, line in enumerate(details):
            s = self.fonts.small_bold.render(line, True, self._c("text_primary", (240, 244, 255)))
            surface.blit(s, (right_card.left + 20, right_card.top + 154 + i * 26))

        audio_txt = "AUDIO: MATI (Tekan M)" if muted else "AUDIO: AKTIF (Tekan M)"
        audio_s = self.fonts.tiny.render(audio_txt, True, (135, 165, 205))
        surface.blit(audio_s, (right_card.left + 20, right_card.bottom - 24))

        # Action Buttons row
        for idx, btn in enumerate(buttons):
            btn.draw(
                surface,
                self.fonts,
                selected=(idx == selected_button),
                hovered=btn.is_hovered(mouse_pos),
            )

        # Controls info bar at bottom
        ctrl_rect = pygame.Rect(54, h - 98, w - 108, 66)
        draw_panel(
            surface,
            ctrl_rect,
            (22, 27, 42),
            (54, 66, 98),
            radius=10,
            border_width=1,
        )
        c1 = self.fonts.small_bold.render(
            "KONTROL PERMAINAN:  [Panah Atas/Bawah/Kiri/Kanan] Menghindar dari Tengah (Idle)   |   [Panah + SPASI] Kombinasi Serangan",
            True,
            self._c("text_primary", (240, 244, 255)),
        )
        c2 = self.fonts.small.render(
            "KUSTOMISASI JSON: Edit data/bosses.json, data/difficulties.json, data/settings.json, data/audio.json lalu tekan [F5] untuk reload.",
            True,
            self._c("text_secondary", (155, 168, 200)),
        )
        surface.blit(c1, c1.get_rect(center=(w // 2, ctrl_rect.top + 22)))
        surface.blit(c2, c2.get_rect(center=(w // 2, ctrl_rect.top + 46)))

        if toast_message:
            toast_surf = self.fonts.small_bold.render(
                toast_message, True, self._c("success", (80, 220, 140))
            )
            surface.blit(toast_surf, toast_surf.get_rect(center=(w // 2, h - 18)))

        return interactive_rects

    # ------------------------------------------------------------------
    # MENU PERMAINAN (BATTLE SCREEN)
    # ------------------------------------------------------------------
    def draw_battle(
        self,
        surface: pygame.Surface,
        engine: BattleEngine,
        paused: bool,
        pause_buttons: list[Button],
        pause_selected: int,
        mouse_pos: tuple[int, int],
    ) -> None:
        w, h = surface.get_size()
        sx, sy = engine.get_shake_offset()

        surface.fill(self._c("bg_color", (18, 22, 34)))

        # Arena backdrop
        arena_rect = pygame.Rect(42 + sx, 94 + sy, w - 84, h - 224)
        draw_panel(
            surface,
            arena_rect,
            self._c("arena_color", (24, 30, 46)),
            self._c("arena_line", (45, 56, 84)),
            radius=16,
            border_width=2,
        )

        # Subtle crosshairs connecting center to 4 directions
        cx, cy = int(engine.arena_center[0]) + sx, int(engine.arena_center[1]) + sy
        line_col = self._c("arena_line", (45, 56, 84))
        pygame.draw.line(surface, line_col, (arena_rect.left + 40, cy), (arena_rect.right - 40, cy), 2)
        pygame.draw.line(surface, line_col, (cx, arena_rect.top + 26), (cx, arena_rect.bottom - 26), 2)

        # Draw 5 arena position pads (IDLE, UP, DOWN, LEFT, RIGHT)
        danger_zones = engine.get_danger_zones()
        is_striking = engine.phase == BattleEngine.PHASE_ENEMY_STRIKE
        is_telegraph = engine.phase == BattleEngine.PHASE_ENEMY_TELEGRAPH

        for slot_name, (px, py) in engine.player.positions.items():
            pad_w, pad_h = (112, 74) if slot_name != "IDLE" else (106, 62)
            pad_rect = pygame.Rect(0, 0, pad_w, pad_h)
            pad_rect.center = (int(px) + sx, int(py) + sy)

            in_danger = slot_name in danger_zones
            is_player_here = engine.player.current_slot == slot_name

            if in_danger and is_striking:
                bg = (165, 34, 48)
                border = (255, 110, 120)
            elif in_danger and is_telegraph:
                pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.02)
                bg = (int(95 + 55 * pulse), int(35 + 25 * pulse), 35)
                border = self._c("warning", (255, 190, 65))
            elif is_player_here:
                bg = (34, 56, 84)
                border = self._c("accent", (95, 185, 255))
            else:
                bg = (30, 38, 58)
                border = (56, 68, 102)

            draw_panel(surface, pad_rect, bg, border, radius=10, border_width=2)

            label_text = DIRECTION_LABELS.get(slot_name, slot_name)
            if in_danger and is_telegraph:
                label_col = (255, 220, 120)
            elif in_danger and is_striking:
                label_col = (255, 255, 255)
            else:
                label_col = (120, 136, 175)
            lbl = self.fonts.tiny.render(label_text, True, label_col)
            surface.blit(lbl, lbl.get_rect(center=(pad_rect.centerx, pad_rect.bottom - 12)))

        # Draw attack telegraph beam / strike shockwave from boss toward attacked direction
        if engine.current_attack_dir and (is_telegraph or is_striking):
            self._draw_attack_effect(surface, engine, sx, sy, is_striking)

        # Draw Boss in center
        boss = engine.boss
        boss_rect = pygame.Rect(0, 0, boss.size[0], boss.size[1])
        boss_rect.center = (int(boss.x) + sx, int(boss.y) + sy)
        if boss.sprite is not None:
            surface.blit(boss.sprite, boss_rect.topleft)
            if boss.hurt_flash > 0:
                flash = pygame.Surface(boss_rect.size, pygame.SRCALPHA)
                flash.fill((255, 255, 255, 140))
                surface.blit(flash, boss_rect.topleft)
        else:
            draw_placeholder_entity(
                surface,
                boss_rect,
                boss.get_draw_color(),
                is_boss=True,
                angry=(boss.state in ("TELEGRAPH", "STRIKE")),
            )

        # Draw Player
        player = engine.player
        player_rect = pygame.Rect(0, 0, player.size[0], player.size[1])
        player_rect.center = (int(player.x) + sx, int(player.y) + sy)
        if player.sprite is not None:
            surface.blit(player.sprite, player_rect.topleft)
        else:
            draw_placeholder_entity(surface, player_rect, player.get_draw_color(), is_boss=False)

        # Particles
        for p in engine.particles:
            p.draw(surface)

        # Floating texts
        for ft in engine.floating_texts:
            txt = self.fonts.body_bold.render(ft.text, True, ft.color)
            surface.blit(txt, txt.get_rect(center=(int(ft.x) + sx, int(ft.y) + sy)))

        # Top HUD (Boss HP Turns + Turn Counter + Phase status)
        self._draw_top_hud(surface, engine)

        # Bottom HUD (Player HP or Combo Bar)
        self._draw_bottom_hud(surface, engine)

        # Banner overlays for phase transitions
        if engine.phase in (
            BattleEngine.PHASE_ENEMY_BANNER,
            BattleEngine.PHASE_PLAYER_BANNER,
            BattleEngine.PHASE_ATTACK_RESULT,
        ):
            self._draw_phase_banner(surface, engine)

        # Pause menu overlay
        if paused:
            self._draw_pause_overlay(surface, pause_buttons, pause_selected, mouse_pos)

    def _draw_attack_effect(
        self,
        surface: pygame.Surface,
        engine: BattleEngine,
        sx: int,
        sy: int,
        is_striking: bool,
    ) -> None:
        direction = engine.current_attack_dir
        if not direction:
            return

        bx = int(engine.boss.home_pos[0]) + sx
        by = int(engine.boss.home_pos[1]) + sy
        tx, ty = engine.player.positions[direction]
        tx, ty = int(tx) + sx, int(ty) + sy

        if is_striking:
            beam_col = self._c("danger", (245, 78, 92))
            pygame.draw.line(surface, beam_col, (bx, by), (tx, ty), 26)
            pygame.draw.line(surface, (255, 225, 225), (bx, by), (tx, ty), 10)
            pygame.draw.circle(surface, beam_col, (tx, ty), 46, 5)
            if engine.center_is_danger:
                ix, iy = engine.player.positions["IDLE"]
                pygame.draw.circle(surface, beam_col, (int(ix) + sx, int(iy) + sy), 42, 4)
        else:
            # Telegraph warning arrow & countdown ring
            progress = 1.0 - max(0.0, engine.phase_timer / max(0.01, engine.phase_duration))
            warn_col = self._c("warning", (255, 190, 65))
            pygame.draw.line(surface, warn_col, (bx, by), (tx, ty), 4)

            mid_x = int(bx + (tx - bx) * 0.56)
            mid_y = int(by + (ty - by) * 0.56)
            draw_arrow_icon(surface, direction, (mid_x, mid_y), 34, warn_col)

            # Shrinking telegraph timing ring around target pad
            ring_r = int(58 - 22 * progress)
            pygame.draw.circle(surface, warn_col, (tx, ty), max(16, ring_r), 3)

            # Warning badge above boss
            badge_text = f"ABA-ABA! SERANGAN: {DIRECTION_LABELS[direction]}"
            badge_surf = self.fonts.body_bold.render(badge_text, True, (25, 20, 10))
            badge_rect = badge_surf.get_rect(center=(bx, by - engine.boss.size[1] // 2 - 28))
            bg_rect = badge_rect.inflate(22, 10)
            pygame.draw.rect(surface, warn_col, bg_rect, border_radius=8)
            surface.blit(badge_surf, badge_rect)

    def _draw_top_hud(self, surface: pygame.Surface, engine: BattleEngine) -> None:
        w, _ = surface.get_size()
        top_bar = pygame.Rect(42, 16, w - 84, 66)
        draw_panel(
            surface,
            top_bar,
            self._c("panel_color", (28, 34, 52)),
            self._c("panel_border", (68, 82, 120)),
            radius=12,
        )

        # Boss Name & Difficulty badge
        boss_title = self.fonts.subheading.render(
            engine.boss.name, True, self._c("text_primary", (240, 244, 255))
        )
        surface.blit(boss_title, (top_bar.left + 18, top_bar.top + 10))

        diff_label = str(engine.difficulty.get("label", engine.difficulty_key)).upper()
        diff_col = tuple(engine.difficulty.get("color", [95, 185, 255]))
        meta = self.fonts.small_bold.render(
            f"TURN {engine.turn_number}  |  MODE: {diff_label}", True, diff_col
        )
        surface.blit(meta, (top_bar.left + 18, top_bar.top + 40))

        # Segmented Boss HP Bar (measured in turns!)
        seg_count = engine.boss.max_hp_turns
        bar_w = 340
        bar_h = 22
        bar_x = w // 2 - bar_w // 2 + 40
        bar_y = top_bar.top + 28
        gap = 6
        seg_w = (bar_w - gap * (seg_count - 1)) // max(1, seg_count)

        hp_lbl = self.fonts.small_bold.render(
            f"DARAH BOS: {engine.boss.hp_turns} / {engine.boss.max_hp_turns} TURN",
            True,
            self._c("text_primary", (240, 244, 255)),
        )
        surface.blit(hp_lbl, (bar_x, top_bar.top + 6))

        for i in range(seg_count):
            seg_rect = pygame.Rect(bar_x + i * (seg_w + gap), bar_y, seg_w, bar_h)
            filled = i < engine.boss.hp_turns
            col = self._c("danger", (245, 78, 92)) if filled else (46, 52, 72)
            pygame.draw.rect(surface, col, seg_rect, border_radius=5)
            pygame.draw.rect(surface, (110, 120, 155), seg_rect, width=1, border_radius=5)

        # Right status: Attack counter or Phase name
        if engine.phase in (
            BattleEngine.PHASE_ENEMY_BANNER,
            BattleEngine.PHASE_ENEMY_TELEGRAPH,
            BattleEngine.PHASE_ENEMY_STRIKE,
            BattleEngine.PHASE_ENEMY_COOLDOWN,
        ):
            status_txt = f"FASE BERTAHAN ({engine.current_attack_index}/{engine.enemy_attack_count})"
            status_col = self._c("warning", (255, 190, 65))
        else:
            status_txt = "FASE MENYERANG"
            status_col = self._c("success", (80, 220, 140))

        st_surf = self.fonts.body_bold.render(status_txt, True, status_col)
        surface.blit(st_surf, st_surf.get_rect(midright=(top_bar.right - 18, top_bar.centery - 8)))

        esc_surf = self.fonts.tiny.render("ESC: Jeda  |  M: Mute", True, (130, 145, 180))
        surface.blit(esc_surf, esc_surf.get_rect(midright=(top_bar.right - 18, top_bar.centery + 14)))

    def _draw_bottom_hud(self, surface: pygame.Surface, engine: BattleEngine) -> None:
        w, h = surface.get_size()
        bot_bar = pygame.Rect(42, h - 114, w - 84, 96)
        draw_panel(
            surface,
            bot_bar,
            self._c("panel_color", (28, 34, 52)),
            self._c("panel_border", (68, 82, 120)),
            radius=12,
        )

        # Left side: Player HP blocks
        hp_title = self.fonts.small_bold.render(
            f"HP {engine.player.name.upper()}: {engine.player.hp} / {engine.player.max_hp}",
            True,
            self._c("text_primary", (240, 244, 255)),
        )
        surface.blit(hp_title, (bot_bar.left + 18, bot_bar.top + 14))

        heart_w = 26
        heart_gap = 6
        for i in range(engine.player.max_hp):
            hr = pygame.Rect(bot_bar.left + 18 + i * (heart_w + heart_gap), bot_bar.top + 42, heart_w, 22)
            filled = i < engine.player.hp
            col = self._c("success", (80, 220, 140)) if filled else (45, 52, 72)
            pygame.draw.rect(surface, col, hr, border_radius=5)
            pygame.draw.rect(surface, (110, 130, 165), hr, width=1, border_radius=5)

        pos_txt = self.fonts.tiny.render(
            f"Posisi: {DIRECTION_LABELS.get(engine.player.current_slot, 'TENGAH')}",
            True,
            self._c("text_secondary", (155, 168, 200)),
        )
        surface.blit(pos_txt, (bot_bar.left + 18, bot_bar.bottom - 22))

        # Right / Center side: Combo Panel during Player Attack Turn, else Dodge Hint
        if engine.phase == BattleEngine.PHASE_PLAYER_COMBO:
            self._draw_combo_panel(surface, engine, bot_bar)
        else:
            hint_title = self.fonts.body_bold.render(
                "GUNAKAN TOMBOL PANAH UNTUK MENGHINDAR!",
                True,
                self._c("accent", (95, 185, 255)),
            )
            hint_sub = self.fonts.small.render(
                "Jangan diam di TENGAH atau zona MERAH saat bos menyerang. Arah berlawanan = PERFECT DODGE!",
                True,
                self._c("text_secondary", (155, 168, 200)),
            )
            area_cx = bot_bar.left + 280 + (bot_bar.width - 280) // 2
            surface.blit(hint_title, hint_title.get_rect(center=(area_cx, bot_bar.top + 34)))
            surface.blit(hint_sub, hint_sub.get_rect(center=(area_cx, bot_bar.top + 64)))

    def _draw_combo_panel(
        self, surface: pygame.Surface, engine: BattleEngine, bot_bar: pygame.Rect
    ) -> None:
        seq = engine.combo_sequence
        n = len(seq)
        panel_left = bot_bar.left + 250
        panel_w = bot_bar.right - panel_left - 20

        # Timer bar on top of combo keys
        ratio = max(0.0, min(1.0, engine.combo_timer / max(0.01, engine.combo_max_time)))
        tbar_bg = pygame.Rect(panel_left, bot_bar.top + 12, panel_w, 12)
        pygame.draw.rect(surface, (42, 48, 70), tbar_bg, border_radius=6)
        fill_col = (
            self._c("danger", (245, 78, 92))
            if ratio < 0.3
            else self._c("combo_active", (255, 215, 80))
        )
        tbar_fill = pygame.Rect(tbar_bg.left, tbar_bg.top, int(tbar_bg.width * ratio), tbar_bg.height)
        pygame.draw.rect(surface, fill_col, tbar_fill, border_radius=6)

        # Keycap boxes
        gap = 10
        key_w = min(68, (panel_w - gap * max(0, n - 1)) // max(1, n))
        key_h = 52
        total_w = n * key_w + max(0, n - 1) * gap
        start_x = panel_left + (panel_w - total_w) // 2
        y = bot_bar.top + 32

        for idx, key_name in enumerate(seq):
            box = pygame.Rect(start_x + idx * (key_w + gap), y, key_w, key_h)
            if idx < engine.combo_index:
                bg = (40, 120, 82)
                border = self._c("success", (80, 220, 140))
                icon_col = (240, 255, 245)
            elif idx == engine.combo_index:
                if engine.combo_wrong_flash > 0:
                    bg = (155, 36, 48)
                    border = self._c("danger", (245, 78, 92))
                else:
                    bg = (88, 74, 30)
                    border = self._c("combo_active", (255, 215, 80))
                icon_col = (255, 255, 255)
            else:
                bg = (36, 44, 66)
                border = (78, 92, 130)
                icon_col = (180, 192, 220)

            draw_panel(surface, box, bg, border, radius=9, border_width=3 if idx == engine.combo_index else 1)
            if key_name == "SPACE":
                sp_lbl = self.fonts.tiny.render("SPASI", True, icon_col)
                surface.blit(sp_lbl, sp_lbl.get_rect(center=box.center))
            else:
                draw_arrow_icon(surface, key_name, box.center, min(26, key_w - 18), icon_col)

    def _draw_phase_banner(self, surface: pygame.Surface, engine: BattleEngine) -> None:
        w, h = surface.get_size()
        overlay = pygame.Surface((w, 108), pygame.SRCALPHA)
        overlay.fill((12, 16, 28, 220))
        y = h // 2 - 54
        surface.blit(overlay, (0, y))

        if engine.phase == BattleEngine.PHASE_PLAYER_BANNER:
            accent = self._c("success", (80, 220, 140))
        elif engine.phase == BattleEngine.PHASE_ATTACK_RESULT:
            accent = (
                self._c("success", (80, 220, 140))
                if engine.last_attack_success
                else self._c("danger", (245, 78, 92))
            )
        else:
            accent = self._c("warning", (255, 190, 65))

        pygame.draw.line(surface, accent, (0, y), (w, y), 3)
        pygame.draw.line(surface, accent, (0, y + 108), (w, y + 108), 3)

        t1 = self.fonts.heading.render(engine.banner_title, True, accent)
        t2 = self.fonts.body.render(engine.banner_subtitle, True, (235, 240, 252))
        surface.blit(t1, t1.get_rect(center=(w // 2, y + 38)))
        surface.blit(t2, t2.get_rect(center=(w // 2, y + 76)))

    def _draw_pause_overlay(
        self,
        surface: pygame.Surface,
        buttons: list[Button],
        selected: int,
        mouse_pos: tuple[int, int],
    ) -> None:
        w, h = surface.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((8, 10, 18, 185))
        surface.blit(dim, (0, 0))

        box = pygame.Rect(0, 0, 360, 290)
        box.center = (w // 2, h // 2)
        draw_panel(
            surface,
            box,
            self._c("panel_color", (28, 34, 52)),
            self._c("accent", (95, 185, 255)),
            radius=14,
            border_width=2,
        )
        hdr = self.fonts.heading.render("PERMAINAN DIJEDA", True, (245, 248, 255))
        surface.blit(hdr, hdr.get_rect(center=(box.centerx, box.top + 42)))

        for idx, btn in enumerate(buttons):
            btn.draw(
                surface,
                self.fonts,
                selected=(idx == selected),
                hovered=btn.is_hovered(mouse_pos),
            )

    # ------------------------------------------------------------------
    # MENU MENANG & MENU AKHIR (GAME OVER)
    # ------------------------------------------------------------------
    def draw_end_screen(
        self,
        surface: pygame.Surface,
        victory: bool,
        stats: BattleStats,
        buttons: list[Button],
        selected_button: int,
        mouse_pos: tuple[int, int],
    ) -> None:
        w, h = surface.get_size()
        surface.fill(self._c("bg_color", (18, 22, 34)))

        accent = (
            self._c("success", (80, 220, 140))
            if victory
            else self._c("danger", (245, 78, 92))
        )

        card = pygame.Rect(0, 0, 620, 480)
        card.center = (w // 2, h // 2)
        draw_panel(
            surface,
            card,
            self._c("panel_color", (28, 34, 52)),
            accent,
            radius=16,
            border_width=3,
        )

        title_text = "MENANG!" if victory else "GAME OVER"
        subtitle_text = (
            f"Kamu berhasil mengalahkan {stats.boss_name} ({stats.difficulty_label})!"
            if victory
            else f"Kamu tumbang melawan {stats.boss_name} ({stats.difficulty_label})."
        )

        t_surf = self.fonts.title.render(title_text, True, accent)
        s_surf = self.fonts.body.render(subtitle_text, True, self._c("text_primary", (240, 244, 255)))
        surface.blit(t_surf, t_surf.get_rect(center=(card.centerx, card.top + 56)))
        surface.blit(s_surf, s_surf.get_rect(center=(card.centerx, card.top + 104)))

        # Stats box
        stat_rect = pygame.Rect(card.left + 44, card.top + 136, card.width - 88, 198)
        draw_panel(surface, stat_rect, (22, 27, 42), (62, 74, 108), radius=10, border_width=1)

        total_keys = stats.combo_keys_hit + stats.combo_keys_wrong
        acc = int(round((stats.combo_keys_hit / total_keys) * 100)) if total_keys > 0 else 100

        rows = [
            ("Total Turn", f"{stats.turns_played}"),
            ("Sisa Darah Bos", f"{stats.boss_hp_remaining} / {stats.boss_hp_max} Turn"),
            ("Sisa HP Pemain", f"{stats.player_hp_remaining} / {stats.player_hp_max}"),
            ("Berhasil Menghindar", f"{stats.dodges}x  (Perfect: {stats.perfect_dodges}x)"),
            ("Kombo Berhasil / Gagal", f"{stats.combos_completed} / {stats.combos_failed}"),
            ("Akurasi Tombol Kombo", f"{acc}%"),
        ]
        for idx, (label, val) in enumerate(rows):
            ry = stat_rect.top + 16 + idx * 30
            l_surf = self.fonts.body.render(label, True, self._c("text_secondary", (155, 168, 200)))
            v_surf = self.fonts.body_bold.render(val, True, self._c("text_primary", (240, 244, 255)))
            surface.blit(l_surf, (stat_rect.left + 20, ry))
            surface.blit(v_surf, v_surf.get_rect(topright=(stat_rect.right - 20, ry)))

        for idx, btn in enumerate(buttons):
            btn.draw(
                surface,
                self.fonts,
                selected=(idx == selected_button),
                hovered=btn.is_hovered(mouse_pos),
            )
