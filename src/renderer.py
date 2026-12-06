"""Screen renderers for Main Menu, Settings Menu, Battle Screen, Pause, Victory, and Game Over."""

from __future__ import annotations

import math
from typing import Any

import pygame

from src.battle import BattleEngine, BattleStats
from src.config import GameConfig
from src.entities import DIRECTIONS, DIRECTION_LABELS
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

    def _draw_background_grid(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        surface.fill(self._c("bg_color", (18, 22, 34)))
        grid_col = (25, 31, 48)
        for gx in range(0, w, 48):
            pygame.draw.line(surface, grid_col, (gx, 0), (gx, h), 1)
        for gy in range(0, h, 48):
            pygame.draw.line(surface, grid_col, (0, gy), (w, gy), 1)

    # ------------------------------------------------------------------
    # MENU UTAMA (Vertical navigation: Up/Down menu, Left/Right value)
    # ------------------------------------------------------------------
    def draw_main_menu(
        self,
        surface: pygame.Surface,
        boss_index: int,
        difficulty_key: str,
        selected_index: int,
        mouse_pos: tuple[int, int],
        boss_preview_sprite: pygame.Surface | None,
    ) -> dict[str, pygame.Rect]:
        w, h = surface.get_size()
        self._draw_background_grid(surface)

        # Header
        title_surf = self.fonts.title.render("SHADOW DODGE", True, self._c("accent", (95, 185, 255)))
        surface.blit(title_surf, title_surf.get_rect(center=(w // 2, 72)))

        sub_surf = self.fonts.body.render(
            "Turn-Based Boss Battle",
            True,
            self._c("text_secondary", (155, 168, 200)),
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(w // 2, 114)))

        boss_cfg = self.config.get_boss(boss_index)
        diff_cfg = self.config.get_difficulty(difficulty_key)
        diff_col = tuple(diff_cfg.get("color", [95, 185, 255]))

        # Left Column: Vertical Menu Items
        menu_items: list[dict[str, Any]] = [
            {"id": "start", "label": "MULAI GAME", "value": None, "accent": self._c("success", (80, 220, 140))},
            {"id": "boss", "label": "PILIH BOS", "value": str(boss_cfg.get("name", "Bos")), "accent": self._c("accent", (95, 185, 255))},
            {"id": "difficulty", "label": "KESULITAN", "value": str(diff_cfg.get("label", difficulty_key)), "accent": diff_col},
            {"id": "settings", "label": "PENGATURAN", "value": None, "accent": self._c("warning", (255, 190, 65))},
            {"id": "quit", "label": "KELUAR", "value": None, "accent": self._c("danger", (245, 78, 92)), "danger": True},
        ]

        interactive_rects: dict[str, pygame.Rect] = {}
        menu_x = 64
        menu_y = 166
        row_w = 450
        row_h = 66
        row_gap = 16

        for idx, item in enumerate(menu_items):
            row_rect = pygame.Rect(menu_x, menu_y + idx * (row_h + row_gap), row_w, row_h)
            interactive_rects[f"row:{idx}"] = row_rect
            is_sel = idx == selected_index
            is_hov = row_rect.collidepoint(mouse_pos)
            active = is_sel or is_hov

            is_danger = bool(item.get("danger", False))
            accent = item["accent"]
            if is_danger:
                bg = (130, 38, 52) if active else (56, 28, 38)
                border = accent if active else (112, 54, 66)
            else:
                bg = (46, 58, 90) if active else (30, 37, 56)
                border = accent if active else (64, 78, 114)

            draw_panel(surface, row_rect, bg, border, radius=12, border_width=3 if is_sel else 1)

            # Selection indicator bar on left
            if is_sel:
                bar = pygame.Rect(row_rect.left + 8, row_rect.top + 12, 6, row_rect.height - 24)
                pygame.draw.rect(surface, accent, bar, border_radius=3)

            label_x = row_rect.left + 28
            label_col = (255, 255, 255) if active else (218, 226, 244)

            if item["value"] is None:
                lbl = self.fonts.subheading.render(item["label"], True, label_col)
                surface.blit(lbl, lbl.get_rect(midleft=(label_x, row_rect.centery)))
            else:
                lbl = self.fonts.body_bold.render(item["label"], True, label_col)
                surface.blit(lbl, lbl.get_rect(midleft=(label_x, row_rect.centery)))

                # Inline < value > selector on right side of the row
                left_arrow_rect = pygame.Rect(row_rect.right - 224, row_rect.centery - 18, 32, 36)
                right_arrow_rect = pygame.Rect(row_rect.right - 44, row_rect.centery - 18, 32, 36)
                interactive_rects[f"prev:{item['id']}"] = left_arrow_rect
                interactive_rects[f"next:{item['id']}"] = right_arrow_rect

                for a_rect, direction in ((left_arrow_rect, "LEFT"), (right_arrow_rect, "RIGHT")):
                    a_hov = a_rect.collidepoint(mouse_pos)
                    a_bg = (64, 80, 120) if a_hov else (38, 47, 74)
                    draw_panel(
                        surface,
                        a_rect,
                        a_bg,
                        accent if (is_sel or a_hov) else (76, 90, 126),
                        radius=7,
                        border_width=1,
                    )
                    draw_arrow_icon(surface, direction, a_rect.center, 14, (240, 245, 255))

                val_center_x = (left_arrow_rect.right + right_arrow_rect.left) // 2
                val_surf = self.fonts.body_bold.render(item["value"], True, accent if is_sel else (235, 240, 252))
                surface.blit(val_surf, val_surf.get_rect(center=(val_center_x, row_rect.centery)))

        # Right Column: Dynamic Preview Card (Boss + Selected Difficulty)
        preview_card = pygame.Rect(548, 166, 412, 394)
        draw_panel(
            surface,
            preview_card,
            self._c("panel_color", (28, 34, 52)),
            self._c("panel_border", (68, 82, 120)),
            radius=14,
        )

        boss_tag = self.fonts.small_bold.render(
            f"BOS {boss_index + 1} / {len(self.config.bosses)}",
            True,
            self._c("text_secondary", (155, 168, 200)),
        )
        surface.blit(boss_tag, boss_tag.get_rect(center=(preview_card.centerx, preview_card.top + 24)))

        preview_rect = pygame.Rect(0, 0, 96, 96)
        preview_rect.center = (preview_card.centerx, preview_card.top + 92)
        if boss_preview_sprite is not None:
            scaled = pygame.transform.smoothscale(boss_preview_sprite, preview_rect.size)
            surface.blit(scaled, preview_rect.topleft)
        else:
            bcol = tuple(boss_cfg.get("color", [150, 120, 220]))
            draw_placeholder_entity(surface, preview_rect, bcol, is_boss=True)

        bname = self.fonts.subheading.render(
            str(boss_cfg.get("name", "Bos")), True, self._c("text_primary", (240, 244, 255))
        )
        surface.blit(bname, bname.get_rect(center=(preview_card.centerx, preview_card.top + 162)))

        bdesc = self.fonts.small.render(
            str(boss_cfg.get("description", "")), True, self._c("text_secondary", (155, 168, 200))
        )
        surface.blit(bdesc, bdesc.get_rect(center=(preview_card.centerx, preview_card.top + 188)))

        hp_turns = int(boss_cfg.get("hp_turns", 3))
        atk_spd = float(boss_cfg.get("attack_speed", 1.0))
        bstats = self.fonts.small_bold.render(
            f"Darah: {hp_turns} Turn   |   Kecepatan: {atk_spd:.2f}x",
            True,
            self._c("warning", (255, 190, 65)),
        )
        surface.blit(bstats, bstats.get_rect(center=(preview_card.centerx, preview_card.top + 216)))

        # Divider
        div_y = preview_card.top + 244
        pygame.draw.line(
            surface,
            (58, 70, 102),
            (preview_card.left + 24, div_y),
            (preview_card.right - 24, div_y),
            1,
        )

        # Difficulty summary inside preview card
        dtitle = self.fonts.body_bold.render(
            f"KESULITAN: {str(diff_cfg.get('label', difficulty_key)).upper()}",
            True,
            diff_col,
        )
        surface.blit(dtitle, dtitle.get_rect(center=(preview_card.centerx, div_y + 24)))

        atk_cnt = int(diff_cfg.get("enemy_attack_count", 5))
        cmb_len = int(diff_cfg.get("player_combo_length", 5))
        spd_m = float(diff_cfg.get("attack_speed_multiplier", 1.0))
        hp_base = int(self.config.settings["player"].get("max_hp", 5))
        hp_tot = max(1, hp_base + int(diff_cfg.get("player_hp_bonus", 0)))
        self_dmg = int(diff_cfg.get("combo_wrong_self_damage", 0))

        diff_lines = [
            f"Serangan Bos / Turn: {atk_cnt}x   |   Kombo: {cmb_len} tombol",
            f"Pengali Kecepatan: {spd_m:.2f}x   |   HP Pemain: {hp_tot}",
        ]
        for i, text in enumerate(diff_lines):
            s = self.fonts.small.render(text, True, self._c("text_primary", (240, 244, 255)))
            surface.blit(s, s.get_rect(center=(preview_card.centerx, div_y + 56 + i * 24)))

        if self_dmg > 0:
            warn_s = self.fonts.small_bold.render(
                f"Salah Kombo: Ulang & Kena -{self_dmg} HP!",
                True,
                self._c("danger", (245, 78, 92)),
            )
        else:
            warn_s = self.fonts.small.render(
                "Salah Kombo: Kembali ke awal kombo",
                True,
                self._c("text_secondary", (155, 168, 200)),
            )
        surface.blit(warn_s, warn_s.get_rect(center=(preview_card.centerx, div_y + 114)))

        return interactive_rects

    # ------------------------------------------------------------------
    # MENU PENGATURAN (Status Audio, Volume BGM, Volume SFX, Layar Penuh, Reload JSON, Kembali)
    # ------------------------------------------------------------------
    def draw_settings_menu(
        self,
        surface: pygame.Surface,
        selected_index: int,
        muted: bool,
        bgm_volume: float,
        sfx_volume: float,
        fullscreen: bool,
        mouse_pos: tuple[int, int],
        toast_message: str,
    ) -> dict[str, pygame.Rect]:
        w, h = surface.get_size()
        self._draw_background_grid(surface)

        card = pygame.Rect(0, 0, 640, 560)
        card.center = (w // 2, h // 2)
        draw_panel(
            surface,
            card,
            self._c("panel_color", (28, 34, 52)),
            self._c("accent", (95, 185, 255)),
            radius=16,
            border_width=2,
        )

        hdr = self.fonts.heading.render("PENGATURAN", True, self._c("text_primary", (240, 244, 255)))
        surface.blit(hdr, hdr.get_rect(center=(card.centerx, card.top + 42)))

        accent_blue = self._c("accent", (95, 185, 255))
        accent_green = self._c("success", (80, 220, 140))
        accent_red = self._c("danger", (245, 78, 92))
        accent_warn = self._c("warning", (255, 190, 65))

        items: list[dict[str, Any]] = [
            {
                "id": "audio",
                "label": "STATUS AUDIO",
                "kind": "toggle",
                "value": "MATI" if muted else "AKTIF",
                "accent": accent_red if muted else accent_green,
            },
            {
                "id": "bgm_volume",
                "label": "VOLUME BGM",
                "kind": "slider",
                "ratio": bgm_volume,
                "accent": (110, 125, 155) if muted else accent_blue,
            },
            {
                "id": "sfx_volume",
                "label": "VOLUME SFX",
                "kind": "slider",
                "ratio": sfx_volume,
                "accent": (110, 125, 155) if muted else accent_green,
            },
            {
                "id": "fullscreen",
                "label": "LAYAR PENUH",
                "kind": "toggle",
                "value": "AKTIF" if fullscreen else "MATI",
                "accent": accent_green if fullscreen else accent_blue,
            },
            {
                "id": "reload",
                "label": "RELOAD JSON",
                "kind": "action",
                "value": "MUAT ULANG",
                "accent": accent_blue,
            },
            {
                "id": "back",
                "label": "KEMBALI",
                "kind": "plain",
                "accent": accent_warn,
            },
        ]

        interactive_rects: dict[str, pygame.Rect] = {}
        row_w = card.width - 68
        row_h = 56
        row_gap = 12
        start_y = card.top + 78

        for idx, item in enumerate(items):
            row_rect = pygame.Rect(card.left + 34, start_y + idx * (row_h + row_gap), row_w, row_h)
            interactive_rects[f"row:{idx}"] = row_rect
            is_sel = idx == selected_index
            is_hov = row_rect.collidepoint(mouse_pos)
            active = is_sel or is_hov
            accent = item["accent"]

            bg = (46, 58, 90) if active else (32, 39, 60)
            border = accent if active else (68, 82, 120)
            draw_panel(surface, row_rect, bg, border, radius=12, border_width=3 if is_sel else 1)

            if is_sel:
                bar = pygame.Rect(row_rect.left + 8, row_rect.top + 12, 6, row_rect.height - 24)
                pygame.draw.rect(surface, accent, bar, border_radius=3)

            lbl_col = (255, 255, 255) if active else (218, 226, 244)
            lbl = self.fonts.subheading.render(item["label"], True, lbl_col)
            surface.blit(lbl, lbl.get_rect(midleft=(row_rect.left + 28, row_rect.centery)))

            kind = item["kind"]
            if kind == "toggle":
                left_r = pygame.Rect(row_rect.right - 220, row_rect.centery - 17, 32, 34)
                right_r = pygame.Rect(row_rect.right - 46, row_rect.centery - 17, 32, 34)
                interactive_rects[f"prev:{item['id']}"] = left_r
                interactive_rects[f"next:{item['id']}"] = right_r

                for a_rect, direction in ((left_r, "LEFT"), (right_r, "RIGHT")):
                    a_hov = a_rect.collidepoint(mouse_pos)
                    draw_panel(
                        surface,
                        a_rect,
                        (64, 80, 120) if a_hov else (38, 47, 74),
                        accent if (is_sel or a_hov) else (76, 90, 126),
                        radius=7,
                        border_width=1,
                    )
                    draw_arrow_icon(surface, direction, a_rect.center, 14, (240, 245, 255))

                vcx = (left_r.right + right_r.left) // 2
                vsurf = self.fonts.body_bold.render(str(item["value"]), True, accent)
                surface.blit(vsurf, vsurf.get_rect(center=(vcx, row_rect.centery)))

            elif kind == "slider":
                ratio = max(0.0, min(1.0, float(item["ratio"])))
                pct = int(round(ratio * 100))

                left_r = pygame.Rect(row_rect.right - 294, row_rect.centery - 17, 32, 34)
                right_r = pygame.Rect(row_rect.right - 98, row_rect.centery - 17, 32, 34)
                bar_r = pygame.Rect(left_r.right + 10, row_rect.centery - 8, right_r.left - left_r.right - 20, 16)

                interactive_rects[f"prev:{item['id']}"] = left_r
                interactive_rects[f"next:{item['id']}"] = right_r
                interactive_rects[f"bar:{item['id']}"] = bar_r

                for a_rect, direction in ((left_r, "LEFT"), (right_r, "RIGHT")):
                    a_hov = a_rect.collidepoint(mouse_pos)
                    draw_panel(
                        surface,
                        a_rect,
                        (64, 80, 120) if a_hov else (38, 47, 74),
                        accent if (is_sel or a_hov) else (76, 90, 126),
                        radius=7,
                        border_width=1,
                    )
                    draw_arrow_icon(surface, direction, a_rect.center, 14, (240, 245, 255))

                # Volume bar track + fill
                pygame.draw.rect(surface, (22, 27, 42), bar_r, border_radius=8)
                fill_w = int(bar_r.width * ratio)
                if fill_w > 0:
                    fill_r = pygame.Rect(bar_r.left, bar_r.top, fill_w, bar_r.height)
                    pygame.draw.rect(surface, accent, fill_r, border_radius=8)
                pygame.draw.rect(surface, (86, 102, 140), bar_r, width=1, border_radius=8)

                pct_surf = self.fonts.body_bold.render(
                    f"{pct}%",
                    True,
                    (150, 162, 190) if muted else self._c("text_primary", (240, 244, 255)),
                )
                surface.blit(pct_surf, pct_surf.get_rect(midright=(row_rect.right - 16, row_rect.centery)))

            elif kind == "action":
                pill = pygame.Rect(row_rect.right - 160, row_rect.centery - 17, 142, 34)
                draw_panel(surface, pill, (38, 52, 82), accent, radius=8, border_width=1)
                vsurf = self.fonts.small_bold.render(str(item["value"]), True, accent)
                surface.blit(vsurf, vsurf.get_rect(center=pill.center))

        if toast_message:
            toast_surf = self.fonts.small_bold.render(
                toast_message, True, self._c("success", (80, 220, 140))
            )
            surface.blit(toast_surf, toast_surf.get_rect(center=(card.centerx, card.bottom - 24)))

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

        # Draw only the 4 directional arena pads (UP, DOWN, LEFT, RIGHT) — no IDLE pad
        danger_zones = engine.get_danger_zones()
        is_striking = engine.phase == BattleEngine.PHASE_ENEMY_STRIKE
        is_telegraph = engine.phase == BattleEngine.PHASE_ENEMY_TELEGRAPH

        for slot_name in DIRECTIONS:
            px, py = engine.player.positions[slot_name]
            pad_rect = pygame.Rect(0, 0, 112, 74)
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

        # Bottom HUD (Player HP + Combo Bar during Attack Turn)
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
        else:
            progress = 1.0 - max(0.0, engine.phase_timer / max(0.01, engine.phase_duration))
            warn_col = self._c("warning", (255, 190, 65))
            pygame.draw.line(surface, warn_col, (bx, by), (tx, ty), 4)

            mid_x = int(bx + (tx - bx) * 0.56)
            mid_y = int(by + (ty - by) * 0.56)
            draw_arrow_icon(surface, direction, (mid_x, mid_y), 34, warn_col)

            ring_r = int(58 - 22 * progress)
            pygame.draw.circle(surface, warn_col, (tx, ty), max(16, ring_r), 3)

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

        # Segmented Boss HP Bar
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
        surface.blit(st_surf, st_surf.get_rect(midright=(top_bar.right - 18, top_bar.centery)))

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

        # Right side: Combo Panel during Player Attack Turn, or clean status badge during Defense
        if engine.phase == BattleEngine.PHASE_PLAYER_COMBO:
            self._draw_combo_panel(surface, engine, bot_bar)
        else:
            area_cx = bot_bar.left + 280 + (bot_bar.width - 280) // 2
            status_label = self.fonts.subheading.render(
                "HINDARI SERANGAN BOS!",
                True,
                self._c("warning", (255, 190, 65)),
            )
            surface.blit(status_label, status_label.get_rect(center=(area_cx, bot_bar.centery)))

    def _draw_combo_panel(
        self, surface: pygame.Surface, engine: BattleEngine, bot_bar: pygame.Rect
    ) -> None:
        seq = engine.combo_sequence
        n = len(seq)
        panel_left = bot_bar.left + 250
        panel_w = bot_bar.right - panel_left - 20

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
