import os
import subprocess
import sys
import threading
from abc import ABC, abstractmethod
from pathlib import Path
import pandas as pd
import pygame
from common.export import save
from common.ui import THEME, Button, Selector, TabBar, TableView, ChartView, TextLabel, Toast, draw_rect

ROOT = Path(__file__).resolve().parents[1]


class Screen(ABC):
    @abstractmethod
    def handle(self, event):
        ...

    @abstractmethod
    def update(self, dt):
        ...

    @abstractmethod
    def draw(self, surface):
        ...


class ScreenManager:
    def __init__(self):
        self.screens = {}
        self.current = None
        self.toast = Toast()
        self.paused = False
        items = [('Tiếp tục', self.resume, 'ok'), ('Reset', self.reset, 'accent'), ('Xuất số liệu', self.export, 'warn'),
                 ('Menu chính', lambda: self.go('menu'), 'muted'), ('Thoát', lambda: pygame.event.post(pygame.event.Event(pygame.QUIT)), 'danger')]
        self.pause_buttons = [Button((510, 220 + i * 62, 260, 48), text, action, THEME[color], THEME[color], (255, 255, 255), 17)
                              for i, (text, action, color) in enumerate(items)]

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def reset(self):
        self.screens[self.current].reset()
        self.resume()

    def export(self):
        self.screens[self.current].metrics._export()

    def draw_pause(self, surface):
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        veil.fill((235, 244, 255, 200))
        surface.blit(veil, (0, 0))
        draw_rect(surface, pygame.Rect(470, 130, 340, 420), THEME['panel'], radius=20, border=2, border_color=THEME['border'])
        TextLabel((470, 150, 340, 48), 'TẠM DỪNG', 26, THEME['accent'], True, 'center').draw(surface)
        for button in self.pause_buttons:
            button.draw(surface)

    def register(self, name, screen):
        self.screens[name] = screen
        if self.current is None:
            self.current = name

    def go(self, name):
        self.paused = False
        if name in self.screens:
            self.current = name
            scr = self.screens[name]
            if hasattr(scr, 'on_enter'):
                scr.on_enter()

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE and self.current != 'menu':
            self.paused = not self.paused
        elif self.paused:
            any(button.handle(event) for button in self.pause_buttons)
        elif self.current:
            self.screens[self.current].handle(event)

    def update(self, dt):
        self.toast.update(dt)
        if self.current and not self.paused:
            self.screens[self.current].update(dt)

    def draw(self, surface):
        if self.current:
            self.screens[self.current].draw(surface)
        if self.paused:
            self.draw_pause(surface)
        self.toast.draw(surface)


def open_folder(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith('win'):
        os.startfile(str(p))
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', str(p)])
    else:
        subprocess.Popen(['xdg-open', str(p)])


class MetricsTab:
    def __init__(self, game, table_names, run_fn, chart_specs, param_widgets=(), toast=None):
        self.game = game
        self.table_names = list(table_names)
        self.run_fn = run_fn
        self.chart_specs = chart_specs
        self.param_widgets = list(param_widgets)
        self.toast = toast
        self.tables = {}
        self.running = False
        self.progress = 0.0
        self.status = 'Sẵn sàng'
        self.sub_tabs = TabBar((24, 128, 520, 34), self.table_names, 0, lambda _: self._sync_view())
        self.table_view = TableView((24, 174, 720, 480))
        self.chart_view = ChartView((760, 214, 496, 440))
        self.col_sel = Selector((760, 174, 260, 32), [], 0, lambda _: self._sync_chart(), 'Cột')
        self.run_btn = Button((24, 672, 170, 38), 'Chạy thí nghiệm', self._start_run, THEME['accent'], THEME['accent_hover'], (255, 255, 255))
        self.export_btn = Button((206, 672, 130, 38), 'Xuất file', self._export)
        self.open_btn = Button((348, 672, 190, 38), 'Mở thư mục kết quả', lambda: open_folder(ROOT / 'results' / self.game))
        self.load_existing()

    def load_existing(self):
        folder = ROOT / 'results' / self.game
        for name in self.table_names:
            p = folder / f'{name}.csv'
            if p.is_file():
                try:
                    self.tables[name] = pd.read_csv(p)
                except Exception:
                    pass
        self._sync_view()

    def _current_name(self):
        return self.table_names[self.sub_tabs.active] if self.table_names else None

    def _sync_view(self):
        name = self._current_name()
        df = self.tables.get(name)
        self.table_view.set_df(df)
        if df is not None and not df.empty:
            num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
            x_col, _, group_col = self.chart_specs.get(name, (None, None, None))
            num_cols = [c for c in num_cols if c != x_col] or num_cols
            self.col_sel.set_options(num_cols, keep_value=False)
            spec_y = self.chart_specs.get(name, (None, None, None))[1]
            if spec_y in num_cols:
                self.col_sel.index = num_cols.index(spec_y)
        else:
            self.col_sel.set_options([], keep_value=False)
        self._sync_chart()

    def _sync_chart(self):
        name = self._current_name()
        df = self.tables.get(name)
        x_col, _, group_col = self.chart_specs.get(name, (None, None, None))
        self.chart_view.set_data(df, x_col, self.col_sel.value, group_col)

    def _start_run(self):
        if self.running:
            return
        self.running = True
        self.run_btn.enabled = False
        self.status = 'Đang chạy thí nghiệm...'

        def worker():
            try:
                res = self.run_fn()
                self.tables = {k: v.reset_index(drop=isinstance(v.index, pd.RangeIndex)) for k, v in res.items()}
                self.status = 'Hoàn tất thí nghiệm'
                if self.toast:
                    self.toast.show('Đã chạy xong thí nghiệm', color=THEME['ok'])
            except Exception as ex:
                self.status = f'Lỗi: {ex}'
                if self.toast:
                    self.toast.show(f'Lỗi: {ex}', color=THEME['danger'])
            finally:
                self.running = False
                self.run_btn.enabled = True
                self._sync_view()

        threading.Thread(target=worker, daemon=True).start()

    def _export(self):
        if not self.tables:
            if self.toast:
                self.toast.show('Chưa có bảng để xuất', color=THEME['warn'])
            return
        _, folder = save(self.tables, self.game)
        if self.toast:
            self.toast.show(f'Đã xuất: {folder}', color=THEME['ok'])

    def handle(self, event):
        if self.col_sel.handle(event):
            return
        for w in self.param_widgets:
            if w.handle(event):
                return
        self.sub_tabs.handle(event)
        self.table_view.handle(event)
        self.run_btn.handle(event)
        self.export_btn.handle(event)
        self.open_btn.handle(event)

    def update(self, dt):
        if self.running:
            self.progress = (self.progress + dt * 1.4) % 1.0

    def draw(self, surface):
        self.sub_tabs.draw(surface)
        for w in self.param_widgets:
            w.draw(surface)
        self.table_view.draw(surface)
        self.chart_view.draw(surface)
        self.col_sel.draw(surface)
        self.run_btn.draw(surface)
        self.export_btn.draw(surface)
        self.open_btn.draw(surface)
        TextLabel((560, 672, 420, 38), self.status, 14, THEME['warn'] if self.running else THEME['muted']).draw(surface)
        if self.running:
            bar = pygame.Rect(980, 684, 270, 14)
            draw_rect(surface, bar, THEME['card'], radius=6, border=1, border_color=THEME['border'])
            w = 70
            x = int(bar.x + self.progress * (bar.w - w))
            draw_rect(surface, pygame.Rect(x, bar.y + 2, w, bar.h - 4), THEME['accent'], radius=5)
        self.col_sel.draw_overlay(surface)
        for w in self.param_widgets:
            if hasattr(w, 'draw_overlay'):
                w.draw_overlay(surface)
