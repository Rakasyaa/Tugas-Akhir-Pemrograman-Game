"""Main game application coordinating Menu Utama, Pengaturan, Permainan, Menang, and Akhir."""

from __future__ import annotations

import ctypes
import sys

import pygame

from src.assets import SpriteLoader
from src.audio import AudioManager
from src.battle import BattleEngine, BattleStats
from src.config import GameConfig
from src.renderer import GameRenderer
from src.ui import Button, FontBank


class ShadowDodgeGame:
    STATE_MENU = "MENU"
    STATE_SETTINGS = "SETTINGS"
    STATE_PLAYING = "PLAYING"
    STATE_VICTORY = "VICTORY"
    STATE_GAMEOVER = "GAMEOVER"

    # Ordered Main Menu items (Up/Down selects row, Left/Right changes value)
    MAIN_MENU_ITEMS = ("start", "boss", "difficulty", "settings", "quit")
    # Ordered Settings Menu items
    SETTINGS_MENU_ITEMS = ("audio", "bgm_volume", "sfx_volume", "fullscreen", "reload", "back")
    VOLUME_STEP = 0.1

    def __init__(self) -> None:
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

        pygame.init()
        self.config = GameConfig()
        win_cfg = self.config.settings["window"]
        self.width = int(win_cfg.get("width", 1024))
        self.height = int(win_cfg.get("height", 680))
        self.fps = int(win_cfg.get("fps", 60))
        self.fullscreen = bool(win_cfg.get("fullscreen", False))

        # Fixed logical canvas scaled cleanly to any window/fullscreen resolution
        self.canvas = pygame.Surface((self.width, self.height))
        self._viewport = pygame.Rect(0, 0, self.width, self.height)
        self.screen = self._apply_display_mode()
        pygame.display.set_caption(str(win_cfg.get("title", "Shadow Dodge")))
        self.clock = pygame.time.Clock()

        self.fonts = FontBank()
        self.audio = AudioManager(self.config)
        self.sprite_loader = SpriteLoader(self.config)
        self.renderer = GameRenderer(self.config, self.fonts)

        self.state = self.STATE_MENU
        self.running = True
        self.paused = False

        # Menu selections
        self.selected_boss_index = 0
        self.selected_difficulty = (
            "medium" if "medium" in self.config.difficulties else self.config.difficulty_keys[0]
        )
        self.menu_selected_index = 0
        self.settings_selected_index = 0
        self.pause_selected_btn = 0
        self.end_selected_btn = 0

        self.menu_interactive_rects: dict[str, pygame.Rect] = {}
        self.settings_interactive_rects: dict[str, pygame.Rect] = {}

        # Toast feedback (shown inside Settings when reloading JSON / toggling audio)
        self.toast_message = ""
        self.toast_timer = 0.0

        # Active battle & final stats
        self.battle: BattleEngine | None = None
        self.last_stats = BattleStats()

        # Prebuilt button layouts for Pause / Victory / Game Over
        self.pause_buttons = self._build_pause_buttons()
        self.victory_buttons: list[Button] = []
        self.gameover_buttons = self._build_gameover_buttons()

        self.audio.play_bgm("menu")

    def _build_pause_buttons(self) -> list[Button]:
        bw, bh = 260, 46
        cx = self.width // 2 - bw // 2
        cy = self.height // 2 - 44
        return [
            Button(pygame.Rect(cx, cy, bw, bh), "LANJUTKAN", "resume", accent=(80, 220, 140)),
            Button(pygame.Rect(cx, cy + 60, bw, bh), "ULANGI PERTARUNGAN", "restart", accent=(255, 190, 65)),
            Button(pygame.Rect(cx, cy + 120, bw, bh), "MENU UTAMA", "menu", danger=True),
        ]

    def _build_victory_buttons(self) -> list[Button]:
        has_next = self.selected_boss_index + 1 < len(self.config.bosses)
        y = self.height // 2 + 148
        if has_next:
            bw, bh, gap = 176, 48, 16
            total_w = bw * 3 + gap * 2
            sx = (self.width - total_w) // 2
            return [
                Button(pygame.Rect(sx, y, bw, bh), "BOS BERIKUTNYA", "next_boss", accent=(80, 220, 140)),
                Button(pygame.Rect(sx + bw + gap, y, bw, bh), "MAIN LAGI", "restart", accent=(95, 185, 255)),
                Button(pygame.Rect(sx + (bw + gap) * 2, y, bw, bh), "MENU UTAMA", "menu"),
            ]
        bw, bh, gap = 230, 48, 24
        total_w = bw * 2 + gap
        sx = (self.width - total_w) // 2
        return [
            Button(pygame.Rect(sx, y, bw, bh), "MAIN LAGI", "restart", accent=(80, 220, 140)),
            Button(pygame.Rect(sx + bw + gap, y, bw, bh), "MENU UTAMA", "menu", accent=(95, 185, 255)),
        ]

    def _build_gameover_buttons(self) -> list[Button]:
        bw, bh, gap = 176, 48, 16
        total_w = bw * 3 + gap * 2
        sx = (self.width - total_w) // 2
        y = self.height // 2 + 148
        return [
            Button(pygame.Rect(sx, y, bw, bh), "COBA LAGI", "restart", accent=(255, 190, 65)),
            Button(pygame.Rect(sx + bw + gap, y, bw, bh), "MENU UTAMA", "menu", accent=(95, 185, 255)),
            Button(pygame.Rect(sx + (bw + gap) * 2, y, bw, bh), "KELUAR", "quit", danger=True),
        ]

    def _apply_display_mode(self) -> pygame.Surface:
        if self.fullscreen:
            try:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            except pygame.error:
                self.screen = pygame.display.set_mode((self.width, self.height), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((self.width, self.height), pygame.RESIZABLE)
        self._update_viewport()
        return self.screen

    def _update_viewport(self) -> None:
        win_w, win_h = self.screen.get_size()
        if win_w <= 0 or win_h <= 0:
            self._viewport = pygame.Rect(0, 0, self.width, self.height)
            return
        scale = min(win_w / self.width, win_h / self.height)
        scaled_w = max(1, int(round(self.width * scale)))
        scaled_h = max(1, int(round(self.height * scale)))
        offset_x = (win_w - scaled_w) // 2
        offset_y = (win_h - scaled_h) // 2
        self._viewport = pygame.Rect(offset_x, offset_y, scaled_w, scaled_h)

    def _screen_to_canvas(self, pos: tuple[int, int]) -> tuple[int, int]:
        vp = self._viewport
        if vp.width <= 0 or vp.height <= 0:
            return pos
        cx = int((pos[0] - vp.left) * self.width / vp.width)
        cy = int((pos[1] - vp.top) * self.height / vp.height)
        return (cx, cy)

    def _remap_event(self, event: pygame.event.Event) -> pygame.event.Event:
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            data = dict(event.dict)
            if "pos" in data:
                data["pos"] = self._screen_to_canvas(data["pos"])
            return pygame.event.Event(event.type, data)
        return event

    def toggle_fullscreen(self) -> bool:
        self.fullscreen = not self.fullscreen
        self._apply_display_mode()
        self.config.settings.setdefault("window", {})["fullscreen"] = self.fullscreen
        try:
            self.config.save_settings()
        except OSError:
            pass
        self._show_toast("Layar penuh aktif (F11)." if self.fullscreen else "Mode jendela aktif (F11).")
        self.audio.play_sfx("ui_select")
        return self.fullscreen

    def _show_toast(self, message: str, duration: float = 2.4) -> None:
        self.toast_message = message
        self.toast_timer = duration

    def _cycle_boss(self, delta: int) -> None:
        self.selected_boss_index = (self.selected_boss_index + delta) % len(self.config.bosses)
        self.audio.play_sfx("ui_move")

    def _cycle_difficulty(self, delta: int) -> None:
        keys = self.config.difficulty_keys
        cur = keys.index(self.selected_difficulty) if self.selected_difficulty in keys else 0
        self.selected_difficulty = keys[(cur + delta) % len(keys)]
        self.audio.play_sfx("ui_move")

    def reload_configs(self) -> None:
        try:
            self.config.reload()
            self.sprite_loader.clear()
            self.audio.reload_audio()
            desired_fs = bool(self.config.settings.get("window", {}).get("fullscreen", False))
            if desired_fs != self.fullscreen:
                self.fullscreen = desired_fs
                self._apply_display_mode()
            self.selected_boss_index %= len(self.config.bosses)
            if self.selected_difficulty not in self.config.difficulties:
                self.selected_difficulty = self.config.difficulty_keys[0]
            self.audio.play_sfx("ui_select")
            self._show_toast("Konfigurasi JSON berhasil dimuat ulang!")
        except Exception as exc:
            self._show_toast(f"Gagal reload JSON: {exc}", duration=3.5)

    def start_battle(self) -> None:
        self.audio.stop_sfx("victory")
        self.audio.stop_sfx("gameover")
        arena_center = (self.width / 2.0, (self.height - 20) / 2.0)
        self.battle = BattleEngine(
            config=self.config,
            audio=self.audio,
            sprite_loader=self.sprite_loader,
            boss_index=self.selected_boss_index,
            difficulty_key=self.selected_difficulty,
            arena_center=arena_center,
        )
        self.paused = False
        self.state = self.STATE_PLAYING

    def return_to_menu(self) -> None:
        self.audio.stop_sfx("victory")
        self.audio.stop_sfx("gameover")
        self.battle = None
        self.paused = False
        self.state = self.STATE_MENU
        self.menu_selected_index = 0
        self.audio.play_bgm("menu")

    def open_settings(self) -> None:
        self.settings_selected_index = 0
        self.toast_message = ""
        self.toast_timer = 0.0
        self.state = self.STATE_SETTINGS

    def _execute_action(self, action: str) -> None:
        self.audio.play_sfx("ui_select")
        if action == "start":
            self.start_battle()
        elif action == "settings":
            self.open_settings()
        elif action == "reload":
            self.reload_configs()
        elif action == "resume":
            self.paused = False
        elif action == "restart":
            self.start_battle()
        elif action == "next_boss":
            self.selected_boss_index = (self.selected_boss_index + 1) % len(self.config.bosses)
            self.start_battle()
        elif action == "menu":
            self.return_to_menu()
        elif action == "quit":
            self.running = False

    def _handle_menu_event(self, event: pygame.event.Event) -> None:
        current_item = self.MAIN_MENU_ITEMS[self.menu_selected_index]

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.key == pygame.K_UP:
                self.menu_selected_index = (self.menu_selected_index - 1) % len(self.MAIN_MENU_ITEMS)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_DOWN:
                self.menu_selected_index = (self.menu_selected_index + 1) % len(self.MAIN_MENU_ITEMS)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_LEFT:
                if current_item == "boss":
                    self._cycle_boss(-1)
                elif current_item == "difficulty":
                    self._cycle_difficulty(-1)
            elif event.key == pygame.K_RIGHT:
                if current_item == "boss":
                    self._cycle_boss(1)
                elif current_item == "difficulty":
                    self._cycle_difficulty(1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if current_item == "start":
                    self._execute_action("start")
                elif current_item == "boss":
                    self._cycle_boss(1)
                elif current_item == "difficulty":
                    self._cycle_difficulty(1)
                elif current_item == "settings":
                    self._execute_action("settings")
                elif current_item == "quit":
                    self._execute_action("quit")

        elif event.type == pygame.MOUSEMOTION:
            for idx in range(len(self.MAIN_MENU_ITEMS)):
                r = self.menu_interactive_rects.get(f"row:{idx}")
                if r and r.collidepoint(event.pos):
                    self.menu_selected_index = idx
                    break

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.menu_interactive_rects.get("prev:boss", pygame.Rect(0, 0, 0, 0)).collidepoint(pos):
                self.menu_selected_index = self.MAIN_MENU_ITEMS.index("boss")
                self._cycle_boss(-1)
                return
            if self.menu_interactive_rects.get("next:boss", pygame.Rect(0, 0, 0, 0)).collidepoint(pos):
                self.menu_selected_index = self.MAIN_MENU_ITEMS.index("boss")
                self._cycle_boss(1)
                return
            if self.menu_interactive_rects.get("prev:difficulty", pygame.Rect(0, 0, 0, 0)).collidepoint(pos):
                self.menu_selected_index = self.MAIN_MENU_ITEMS.index("difficulty")
                self._cycle_difficulty(-1)
                return
            if self.menu_interactive_rects.get("next:difficulty", pygame.Rect(0, 0, 0, 0)).collidepoint(pos):
                self.menu_selected_index = self.MAIN_MENU_ITEMS.index("difficulty")
                self._cycle_difficulty(1)
                return

            for idx, item_id in enumerate(self.MAIN_MENU_ITEMS):
                r = self.menu_interactive_rects.get(f"row:{idx}")
                if r and r.collidepoint(pos):
                    self.menu_selected_index = idx
                    if item_id == "boss":
                        self._cycle_boss(1)
                    elif item_id == "difficulty":
                        self._cycle_difficulty(1)
                    else:
                        self._execute_action(item_id)
                    return

    def _change_bgm_volume(self, delta: float) -> None:
        val = self.audio.adjust_bgm_volume(delta)
        self._show_toast(f"Volume BGM: {int(round(val * 100))}%", duration=1.5)
        self.audio.play_sfx("ui_move")

    def _change_sfx_volume(self, delta: float) -> None:
        val = self.audio.adjust_sfx_volume(delta)
        self._show_toast(f"Volume SFX: {int(round(val * 100))}%", duration=1.5)
        self.audio.play_sfx("ui_move")

    def _handle_settings_event(self, event: pygame.event.Event) -> None:
        current_item = self.SETTINGS_MENU_ITEMS[self.settings_selected_index]

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.audio.play_sfx("ui_select")
                self.state = self.STATE_MENU
            elif event.key == pygame.K_UP:
                self.settings_selected_index = (self.settings_selected_index - 1) % len(self.SETTINGS_MENU_ITEMS)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_DOWN:
                self.settings_selected_index = (self.settings_selected_index + 1) % len(self.SETTINGS_MENU_ITEMS)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_LEFT:
                if current_item == "audio":
                    muted = self.audio.toggle_mute()
                    self._show_toast("Audio dimatikan." if muted else "Audio diaktifkan.")
                    if not muted:
                        self.audio.play_sfx("ui_move")
                elif current_item == "bgm_volume":
                    self._change_bgm_volume(-self.VOLUME_STEP)
                elif current_item == "sfx_volume":
                    self._change_sfx_volume(-self.VOLUME_STEP)
                elif current_item == "fullscreen":
                    self.toggle_fullscreen()
            elif event.key == pygame.K_RIGHT:
                if current_item == "audio":
                    muted = self.audio.toggle_mute()
                    self._show_toast("Audio dimatikan." if muted else "Audio diaktifkan.")
                    if not muted:
                        self.audio.play_sfx("ui_move")
                elif current_item == "bgm_volume":
                    self._change_bgm_volume(self.VOLUME_STEP)
                elif current_item == "sfx_volume":
                    self._change_sfx_volume(self.VOLUME_STEP)
                elif current_item == "fullscreen":
                    self.toggle_fullscreen()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if current_item == "audio":
                    muted = self.audio.toggle_mute()
                    self._show_toast("Audio dimatikan." if muted else "Audio diaktifkan.")
                    if not muted:
                        self.audio.play_sfx("ui_select")
                elif current_item == "bgm_volume":
                    self._change_bgm_volume(self.VOLUME_STEP)
                elif current_item == "sfx_volume":
                    self._change_sfx_volume(self.VOLUME_STEP)
                elif current_item == "fullscreen":
                    self.toggle_fullscreen()
                elif current_item == "reload":
                    self.reload_configs()
                elif current_item == "back":
                    self.audio.play_sfx("ui_select")
                    self.state = self.STATE_MENU

        elif event.type == pygame.MOUSEMOTION:
            for idx in range(len(self.SETTINGS_MENU_ITEMS)):
                r = self.settings_interactive_rects.get(f"row:{idx}")
                if r and r.collidepoint(event.pos):
                    self.settings_selected_index = idx
                    break

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            empty = pygame.Rect(0, 0, 0, 0)
            if self.settings_interactive_rects.get("prev:audio", empty).collidepoint(pos) or \
               self.settings_interactive_rects.get("next:audio", empty).collidepoint(pos):
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("audio")
                muted = self.audio.toggle_mute()
                self._show_toast("Audio dimatikan." if muted else "Audio diaktifkan.")
                if not muted:
                    self.audio.play_sfx("ui_move")
                return

            if self.settings_interactive_rects.get("prev:bgm_volume", empty).collidepoint(pos):
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("bgm_volume")
                self._change_bgm_volume(-self.VOLUME_STEP)
                return
            if self.settings_interactive_rects.get("next:bgm_volume", empty).collidepoint(pos):
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("bgm_volume")
                self._change_bgm_volume(self.VOLUME_STEP)
                return
            bgm_bar = self.settings_interactive_rects.get("bar:bgm_volume", empty)
            if bgm_bar.collidepoint(pos) and bgm_bar.width > 0:
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("bgm_volume")
                ratio = round(((pos[0] - bgm_bar.left) / bgm_bar.width) * 10) / 10.0
                val = self.audio.set_bgm_volume(ratio)
                self._show_toast(f"Volume BGM: {int(round(val * 100))}%", duration=1.5)
                self.audio.play_sfx("ui_move")
                return

            if self.settings_interactive_rects.get("prev:sfx_volume", empty).collidepoint(pos):
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("sfx_volume")
                self._change_sfx_volume(-self.VOLUME_STEP)
                return
            if self.settings_interactive_rects.get("next:sfx_volume", empty).collidepoint(pos):
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("sfx_volume")
                self._change_sfx_volume(self.VOLUME_STEP)
                return
            sfx_bar = self.settings_interactive_rects.get("bar:sfx_volume", empty)
            if sfx_bar.collidepoint(pos) and sfx_bar.width > 0:
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("sfx_volume")
                ratio = round(((pos[0] - sfx_bar.left) / sfx_bar.width) * 10) / 10.0
                val = self.audio.set_sfx_volume(ratio)
                self._show_toast(f"Volume SFX: {int(round(val * 100))}%", duration=1.5)
                self.audio.play_sfx("ui_move")
                return

            if self.settings_interactive_rects.get("prev:fullscreen", empty).collidepoint(pos) or \
               self.settings_interactive_rects.get("next:fullscreen", empty).collidepoint(pos):
                self.settings_selected_index = self.SETTINGS_MENU_ITEMS.index("fullscreen")
                self.toggle_fullscreen()
                return

            for idx, item_id in enumerate(self.SETTINGS_MENU_ITEMS):
                r = self.settings_interactive_rects.get(f"row:{idx}")
                if r and r.collidepoint(pos):
                    self.settings_selected_index = idx
                    if item_id == "audio":
                        muted = self.audio.toggle_mute()
                        self._show_toast("Audio dimatikan." if muted else "Audio diaktifkan.")
                        if not muted:
                            self.audio.play_sfx("ui_select")
                    elif item_id == "fullscreen":
                        self.toggle_fullscreen()
                    elif item_id == "reload":
                        self.reload_configs()
                    elif item_id == "back":
                        self.audio.play_sfx("ui_select")
                        self.state = self.STATE_MENU
                    return

    def _handle_playing_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.paused = not self.paused
                self.pause_selected_btn = 0
                self.audio.play_sfx("ui_move")
                return
            if event.key == pygame.K_m:
                self.audio.toggle_mute()
                return

        if self.paused:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    self.pause_selected_btn = (self.pause_selected_btn - 1) % len(self.pause_buttons)
                    self.audio.play_sfx("ui_move")
                elif event.key == pygame.K_DOWN:
                    self.pause_selected_btn = (self.pause_selected_btn + 1) % len(self.pause_buttons)
                    self.audio.play_sfx("ui_move")
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self._execute_action(self.pause_buttons[self.pause_selected_btn].action)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for idx, btn in enumerate(self.pause_buttons):
                    if btn.is_hovered(event.pos):
                        self.pause_selected_btn = idx
                        self._execute_action(btn.action)
                        return
            return

        if self.battle is not None:
            self.battle.handle_event(event)

    def _handle_end_event(self, event: pygame.event.Event, buttons: list[Button]) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT:
                self.end_selected_btn = (self.end_selected_btn - 1) % len(buttons)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_RIGHT:
                self.end_selected_btn = (self.end_selected_btn + 1) % len(buttons)
                self.audio.play_sfx("ui_move")
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._execute_action(buttons[self.end_selected_btn].action)
            elif event.key == pygame.K_ESCAPE:
                self.return_to_menu()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, btn in enumerate(buttons):
                if btn.is_hovered(event.pos):
                    self.end_selected_btn = idx
                    self._execute_action(btn.action)
                    return

    def update(self, dt: float) -> None:
        if self.toast_timer > 0:
            self.toast_timer = max(0.0, self.toast_timer - dt)
            if self.toast_timer <= 0:
                self.toast_message = ""

        if self.state == self.STATE_PLAYING and not self.paused and self.battle is not None:
            self.battle.update(dt)
            if self.battle.phase == BattleEngine.PHASE_VICTORY:
                self.last_stats = self.battle.stats
                self.victory_buttons = self._build_victory_buttons()
                self.end_selected_btn = 0
                self.state = self.STATE_VICTORY
            elif self.battle.phase == BattleEngine.PHASE_GAMEOVER:
                self.last_stats = self.battle.stats
                self.end_selected_btn = 0
                self.state = self.STATE_GAMEOVER

    def render(self) -> None:
        self._update_viewport()
        mouse_pos = self._screen_to_canvas(pygame.mouse.get_pos())

        if self.state == self.STATE_MENU:
            boss_cfg = self.config.get_boss(self.selected_boss_index)
            preview_sprite = self.sprite_loader.load_image(str(boss_cfg.get("image", "")), (96, 96))
            self.menu_interactive_rects = self.renderer.draw_main_menu(
                self.canvas,
                boss_index=self.selected_boss_index,
                difficulty_key=self.selected_difficulty,
                selected_index=self.menu_selected_index,
                mouse_pos=mouse_pos,
                boss_preview_sprite=preview_sprite,
            )
        elif self.state == self.STATE_SETTINGS:
            self.settings_interactive_rects = self.renderer.draw_settings_menu(
                self.canvas,
                selected_index=self.settings_selected_index,
                muted=self.audio.muted,
                bgm_volume=self.audio.bgm_volume,
                sfx_volume=self.audio.sfx_volume,
                fullscreen=self.fullscreen,
                mouse_pos=mouse_pos,
                toast_message=self.toast_message,
            )
        elif self.state == self.STATE_PLAYING and self.battle is not None:
            self.renderer.draw_battle(
                self.canvas,
                engine=self.battle,
                paused=self.paused,
                pause_buttons=self.pause_buttons,
                pause_selected=self.pause_selected_btn,
                mouse_pos=mouse_pos,
            )
        elif self.state == self.STATE_VICTORY:
            self.renderer.draw_end_screen(
                self.canvas,
                victory=True,
                stats=self.last_stats,
                buttons=self.victory_buttons,
                selected_button=self.end_selected_btn,
                mouse_pos=mouse_pos,
            )
        elif self.state == self.STATE_GAMEOVER:
            self.renderer.draw_end_screen(
                self.canvas,
                victory=False,
                stats=self.last_stats,
                buttons=self.gameover_buttons,
                selected_button=self.end_selected_btn,
                mouse_pos=mouse_pos,
            )

        if self.screen.get_size() == (self.width, self.height):
            self.screen.blit(self.canvas, (0, 0))
        else:
            bg_col = tuple(self.config.settings.get("theme", {}).get("bg_color", [18, 22, 34]))
            self.screen.fill(bg_col)
            scaled = pygame.transform.smoothscale(self.canvas, self._viewport.size)
            self.screen.blit(scaled, self._viewport.topleft)

        pygame.display.flip()

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(self.fps) / 1000.0)
            for raw_event in pygame.event.get():
                if raw_event.type == pygame.QUIT:
                    self.running = False
                    break
                if raw_event.type == pygame.VIDEORESIZE and not self.fullscreen:
                    self.screen = pygame.display.set_mode((raw_event.w, raw_event.h), pygame.RESIZABLE)
                    self._update_viewport()
                    continue
                if raw_event.type == pygame.KEYDOWN and (
                    raw_event.key == pygame.K_F11
                    or (raw_event.key == pygame.K_RETURN and (raw_event.mod & pygame.KMOD_ALT))
                ):
                    self.toggle_fullscreen()
                    continue

                event = self._remap_event(raw_event)
                if self.state == self.STATE_MENU:
                    self._handle_menu_event(event)
                elif self.state == self.STATE_SETTINGS:
                    self._handle_settings_event(event)
                elif self.state == self.STATE_PLAYING:
                    self._handle_playing_event(event)
                elif self.state == self.STATE_VICTORY:
                    self._handle_end_event(event, self.victory_buttons)
                elif self.state == self.STATE_GAMEOVER:
                    self._handle_end_event(event, self.gameover_buttons)

            self.update(dt)
            self.render()

        pygame.quit()
