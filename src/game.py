"""Main game application coordinating Menu Utama, Permainan, Menang, and Akhir."""

from __future__ import annotations

import pygame

from src.assets import SpriteLoader
from src.audio import AudioManager
from src.battle import BattleEngine, BattleStats
from src.config import GameConfig
from src.renderer import GameRenderer
from src.ui import Button, FontBank


class ShadowDodgeGame:
    STATE_MENU = "MENU"
    STATE_PLAYING = "PLAYING"
    STATE_VICTORY = "VICTORY"
    STATE_GAMEOVER = "GAMEOVER"

    def __init__(self) -> None:
        pygame.init()
        self.config = GameConfig()
        win_cfg = self.config.settings["window"]
        self.width = int(win_cfg.get("width", 1024))
        self.height = int(win_cfg.get("height", 680))
        self.fps = int(win_cfg.get("fps", 60))

        self.screen = pygame.display.set_mode((self.width, self.height))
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
        self.menu_selected_btn = 0
        self.pause_selected_btn = 0
        self.end_selected_btn = 0
        self.menu_interactive_rects: dict[str, pygame.Rect] = {}

        # Toast feedback (e.g. JSON reloaded)
        self.toast_message = ""
        self.toast_timer = 0.0

        # Active battle & final stats
        self.battle: BattleEngine | None = None
        self.last_stats = BattleStats()

        # Prebuilt button layouts
        self.menu_buttons = self._build_menu_buttons()
        self.pause_buttons = self._build_pause_buttons()
        self.victory_buttons: list[Button] = []
        self.gameover_buttons = self._build_gameover_buttons()

        self.audio.play_bgm("menu")

    def _build_menu_buttons(self) -> list[Button]:
        bw, bh, gap = 240, 50, 18
        total_w = bw * 3 + gap * 2
        start_x = (self.width - total_w) // 2
        y = 456
        return [
            Button(pygame.Rect(start_x, y, bw, bh), "MULAI PERMAINAN", "start", accent=(80, 220, 140)),
            Button(
                pygame.Rect(start_x + bw + gap, y, bw, bh),
                "RELOAD JSON (F5)",
                "reload",
                accent=(95, 185, 255),
            ),
            Button(
                pygame.Rect(start_x + (bw + gap) * 2, y, bw, bh),
                "KELUAR",
                "quit",
                danger=True,
            ),
        ]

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

    def _show_toast(self, message: str, duration: float = 2.4) -> None:
        self.toast_message = message
        self.toast_timer = duration

    def reload_configs(self) -> None:
        try:
            self.config.reload()
            self.sprite_loader.clear()
            self.audio.reload_audio()
            self.selected_boss_index %= len(self.config.bosses)
            if self.selected_difficulty not in self.config.difficulties:
                self.selected_difficulty = self.config.difficulty_keys[0]
            self.audio.play_sfx("ui_select")
            self._show_toast("Konfigurasi JSON berhasil dimuat ulang!")
        except Exception as exc:
            self._show_toast(f"Gagal reload JSON: {exc}", duration=3.5)

    def start_battle(self) -> None:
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
        self.battle = None
        self.paused = False
        self.state = self.STATE_MENU
        self.menu_selected_btn = 0
        self.audio.play_bgm("menu")

    def _execute_action(self, action: str) -> None:
        self.audio.play_sfx("ui_select")
        if action == "start":
            self.start_battle()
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
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.key == pygame.K_F5:
                self.reload_configs()
            elif event.key == pygame.K_m:
                muted = self.audio.toggle_mute()
                self._show_toast("Audio dimatikan." if muted else "Audio diaktifkan.")
            elif event.key == pygame.K_a:
                self.selected_boss_index = (self.selected_boss_index - 1) % len(self.config.bosses)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_d:
                self.selected_boss_index = (self.selected_boss_index + 1) % len(self.config.bosses)
                self.audio.play_sfx("ui_move")
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                idx = event.key - pygame.K_1
                if idx < len(self.config.difficulty_keys):
                    self.selected_difficulty = self.config.difficulty_keys[idx]
                    self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_LEFT:
                self.menu_selected_btn = (self.menu_selected_btn - 1) % len(self.menu_buttons)
                self.audio.play_sfx("ui_move")
            elif event.key == pygame.K_RIGHT:
                self.menu_selected_btn = (self.menu_selected_btn + 1) % len(self.menu_buttons)
                self.audio.play_sfx("ui_move")
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._execute_action(self.menu_buttons[self.menu_selected_btn].action)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.menu_interactive_rects.get("boss_prev", pygame.Rect(0, 0, 0, 0)).collidepoint(pos):
                self.selected_boss_index = (self.selected_boss_index - 1) % len(self.config.bosses)
                self.audio.play_sfx("ui_move")
                return
            if self.menu_interactive_rects.get("boss_next", pygame.Rect(0, 0, 0, 0)).collidepoint(pos):
                self.selected_boss_index = (self.selected_boss_index + 1) % len(self.config.bosses)
                self.audio.play_sfx("ui_move")
                return
            for key, rect in self.menu_interactive_rects.items():
                if key.startswith("diff:") and rect.collidepoint(pos):
                    self.selected_difficulty = key.split(":", 1)[1]
                    self.audio.play_sfx("ui_move")
                    return
            for idx, btn in enumerate(self.menu_buttons):
                if btn.is_hovered(pos):
                    self.menu_selected_btn = idx
                    self._execute_action(btn.action)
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
        mouse_pos = pygame.mouse.get_pos()

        if self.state == self.STATE_MENU:
            boss_cfg = self.config.get_boss(self.selected_boss_index)
            preview_sprite = self.sprite_loader.load_image(str(boss_cfg.get("image", "")), (88, 88))
            self.menu_interactive_rects = self.renderer.draw_main_menu(
                self.screen,
                boss_index=self.selected_boss_index,
                difficulty_key=self.selected_difficulty,
                buttons=self.menu_buttons,
                selected_button=self.menu_selected_btn,
                mouse_pos=mouse_pos,
                muted=self.audio.muted,
                toast_message=self.toast_message,
                boss_preview_sprite=preview_sprite,
            )
        elif self.state == self.STATE_PLAYING and self.battle is not None:
            self.renderer.draw_battle(
                self.screen,
                engine=self.battle,
                paused=self.paused,
                pause_buttons=self.pause_buttons,
                pause_selected=self.pause_selected_btn,
                mouse_pos=mouse_pos,
            )
        elif self.state == self.STATE_VICTORY:
            self.renderer.draw_end_screen(
                self.screen,
                victory=True,
                stats=self.last_stats,
                buttons=self.victory_buttons,
                selected_button=self.end_selected_btn,
                mouse_pos=mouse_pos,
            )
        elif self.state == self.STATE_GAMEOVER:
            self.renderer.draw_end_screen(
                self.screen,
                victory=False,
                stats=self.last_stats,
                buttons=self.gameover_buttons,
                selected_button=self.end_selected_btn,
                mouse_pos=mouse_pos,
            )

        pygame.display.flip()

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(self.fps) / 1000.0)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    break
                if self.state == self.STATE_MENU:
                    self._handle_menu_event(event)
                elif self.state == self.STATE_PLAYING:
                    self._handle_playing_event(event)
                elif self.state == self.STATE_VICTORY:
                    self._handle_end_event(event, self.victory_buttons)
                elif self.state == self.STATE_GAMEOVER:
                    self._handle_end_event(event, self.gameover_buttons)

            self.update(dt)
            self.render()

        pygame.quit()
