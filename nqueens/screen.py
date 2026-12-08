import threading
import pandas as pd
import pygame
from common.screen import MetricsTab, Screen
from common.ui import THEME, Button, Selector, Slider, TabBar, TableView, TextLabel, draw_rect, font
from nqueens.core import Board, CNFBuilder, HeuristicMinConflicts, MinConflicts, SatSolver
from nqueens.report import run as run_report


class NQueensScreen(Screen):
    ALGOS = ['SAT (Glucose3)', 'Min-Conflicts', 'Min-Conflicts Heuristic']

    def __init__(self, manager):
        self.manager = manager
        self.back_btn = Button((24, 18, 110, 36), 'Về menu', lambda: self.manager.go('menu'))
        self.tabs = TabBar((160, 18, 340, 36), ['Mô phỏng', 'Số liệu'])
        self.n_slider = Slider((724, 154, 240, 20), 4, 40, 8, 1, 'Kích thước N', on_change=lambda _: self._reset_board())
        self.algo_sel = Selector((984, 142, 250, 34), self.ALGOS, 0, label='Thuật toán')
        self.solve_btn = Button((724, 198, 110, 36), 'Giải', self._solve, THEME['accent'], THEME['accent_hover'], (15, 20, 30))
        self.step_btn = Button((844, 198, 120, 36), 'Từng bước', self._step_once)
        self.play_btn = Button((974, 198, 110, 36), 'Play', self._toggle_play)
        self.cmp_btn = Button((1094, 198, 140, 36), 'So sánh nhanh', self._quick_compare)
        self.speed_slider = Slider((724, 270, 510, 20), 1, 60, 12, 1, 'Tốc độ (bước/s)')
        self.cmp_table = TableView((724, 510, 510, 206))
        self.queens = []
        self.steps_hist = []
        self.step_idx = 0
        self.playing = False
        self.accum = 0.0
        self.info = {'vars': 64, 'clauses': 744, 'steps': 0, 'time_s': 0.0, 'conflicts': 0, 'valid': None}
        self._reset_board()

        self.sat_max = Slider((580, 144, 220, 18), 10, 35, 30, 1, 'SAT N tối đa')
        self.mc_runs = Slider((830, 144, 220, 18), 5, 30, 20, 1, 'Số lần chạy MC')
        self.metrics = MetricsTab(
            'nqueens',
            ['sat', 'min_conflicts'],
            lambda: run_report(sat_ns=range(4, self.sat_max.value + 1), mc_ns=(8, 16, 32, 64, 100), runs=self.mc_runs.value, max_steps=5000),
            {'sat': ('N', 'time_s', None), 'min_conflicts': ('N', 'avg_time_s', 'algorithm')},
            [self.sat_max, self.mc_runs],
            self.manager.toast,
        )

    def _reset_board(self):
        n = self.n_slider.value
        self.queens = []
        self.steps_hist = []
        self.step_idx = 0
        self.playing = False
        self.play_btn.text = 'Play'
        self.info = {'vars': n * n, 'clauses': CNFBuilder(n).count(), 'steps': 0, 'time_s': 0.0, 'conflicts': 0, 'valid': None}

    def _conflicts_set(self, q):
        if not q:
            return set()
        n = len(q)
        return {c for c in range(n) if any(q[k] == q[c] or abs(q[k] - q[c]) == abs(k - c) for k in range(n) if k != c)}

    def _solve(self):
        n = self.n_slider.value
        idx = self.algo_sel.index
        self.playing = False
        self.play_btn.text = 'Play'
        if idx == 0:
            sol, t = SatSolver.solve(n)
            self.queens = sol or []
            self.steps_hist = []
            self.info.update({'vars': n * n, 'clauses': CNFBuilder(n).count(), 'steps': 1, 'time_s': t, 'conflicts': 0 if sol else -1, 'valid': Board.is_valid(sol)})
            return
        cls = MinConflicts if idx == 1 else HeuristicMinConflicts
        hist = []
        sol, steps, t = cls(5000, 0).solve(n, on_step=lambda q, c, r, cf, st: hist.append((q, c, r, cf, st)))
        self.steps_hist = hist
        self.step_idx = len(hist) - 1 if hist else 0
        self.queens = sol if sol is not None else (hist[-1][0] if hist else [])
        cf = len(self._conflicts_set(self.queens))
        self.info.update({'vars': n * n, 'clauses': CNFBuilder(n).count(), 'steps': steps, 'time_s': t, 'conflicts': cf, 'valid': Board.is_valid(sol)})

    def _prepare_steps(self):
        n = self.n_slider.value
        idx = self.algo_sel.index
        if idx == 0:
            self._solve()
            return
        cls = MinConflicts if idx == 1 else HeuristicMinConflicts
        hist = []
        sol, steps, t = cls(5000, 0).solve(n, on_step=lambda q, c, r, cf, st: hist.append((q, c, r, cf, st)))
        self.steps_hist = hist
        self.step_idx = 0
        if hist:
            self.queens = hist[0][0]
            self.info.update({'vars': n * n, 'clauses': CNFBuilder(n).count(), 'steps': 0, 'time_s': t, 'conflicts': hist[0][3], 'valid': Board.is_valid(self.queens)})

    def _step_once(self):
        if not self.steps_hist:
            self._prepare_steps()
            return
        if self.step_idx + 1 < len(self.steps_hist):
            self.step_idx += 1
            q, _, _, cf, st = self.steps_hist[self.step_idx]
            self.queens = q
            self.info.update({'steps': st, 'conflicts': cf, 'valid': Board.is_valid(q)})
        else:
            self.playing = False
            self.play_btn.text = 'Play'

    def _toggle_play(self):
        if not self.steps_hist and self.algo_sel.index != 0:
            self._prepare_steps()
        if self.algo_sel.index == 0:
            self._solve()
            return
        self.playing = not self.playing
        self.play_btn.text = 'Pause' if self.playing else 'Play'

    def _quick_compare(self):
        n = self.n_slider.value

        def worker():
            rows = []
            sol, t = SatSolver.solve(n)
            rows.append({'Thuật toán': 'SAT', 'Bước': 1, 'Thời gian (s)': t, 'Hợp lệ': Board.is_valid(sol)})
            for name, cls in (('Min-Conflicts', MinConflicts), ('MC Heuristic', HeuristicMinConflicts)):
                sol, st, t = cls(5000, 0).solve(n)
                rows.append({'Thuật toán': name, 'Bước': st, 'Thời gian (s)': t, 'Hợp lệ': Board.is_valid(sol)})
            self.cmp_table.set_df(pd.DataFrame(rows))
            self.manager.toast.show(f'Đã so sánh N={n}', color=THEME['ok'])

        threading.Thread(target=worker, daemon=True).start()

    def handle(self, event):
        if self.back_btn.handle(event) or self.tabs.handle(event):
            return
        if self.tabs.active == 1:
            self.metrics.handle(event)
            return
        if self.algo_sel.handle(event):
            return
        for w in (self.n_slider, self.solve_btn, self.step_btn, self.play_btn, self.cmp_btn, self.speed_slider, self.cmp_table):
            if w.handle(event):
                return

    def update(self, dt):
        if self.tabs.active == 1:
            self.metrics.update(dt)
            return
        if self.playing:
            self.accum += dt * self.speed_slider.value
            while self.accum >= 1.0 and self.playing:
                self.accum -= 1.0
                self._step_once()

    def _draw_board(self, surface):
        box = pygame.Rect(24, 122, 660, 610)
        draw_rect(surface, box, THEME['panel'], radius=10, border=1, border_color=THEME['border'])
        n = self.n_slider.value
        size = min(box.w - 28, box.h - 28)
        cell = size / n
        ox = box.x + (box.w - size) / 2
        oy = box.y + (box.h - size) / 2
        bad = self._conflicts_set(self.queens) if len(self.queens) == n else set()
        hl_col = self.steps_hist[self.step_idx][1] if self.steps_hist and self.step_idx < len(self.steps_hist) else None
        for r in range(n):
            for c in range(n):
                rect = pygame.Rect(int(ox + c * cell), int(oy + r * cell), int(cell) + 1, int(cell) + 1)
                col = (54, 64, 86) if (r + c) % 2 == 0 else (36, 43, 59)
                if len(self.queens) == n and self.queens[c] == r and c in bad:
                    col = (140, 48, 58)
                elif c == hl_col:
                    col = (58, 88, 130) if (r + c) % 2 == 0 else (44, 68, 102)
                pygame.draw.rect(surface, col, rect)
        if len(self.queens) == n:
            rad = max(2, int(cell * 0.34))
            f = font(max(10, int(cell * 0.55)), True) if cell >= 16 else None
            for c, r in enumerate(self.queens):
                cx = int(ox + (c + 0.5) * cell)
                cy = int(oy + (r + 0.5) * cell)
                q_col = THEME['danger'] if c in bad else THEME['warn']
                pygame.draw.circle(surface, q_col, (cx, cy), rad)
                if f:
                    img = f.render('Q', True, (20, 24, 34))
                    surface.blit(img, (cx - img.get_width() // 2, cy - img.get_height() // 2))

    def draw(self, surface):
        surface.fill(THEME['bg'])
        draw_rect(surface, pygame.Rect(0, 0, 1280, 72), THEME['panel'])
        self.back_btn.draw(surface)
        self.tabs.draw(surface)
        TextLabel((540, 18, 700, 36), 'N-Queens — SAT & Local Search', 20, THEME['text'], True, 'right').draw(surface)
        if self.tabs.active == 1:
            self.metrics.draw(surface)
            return
        self._draw_board(surface)
        panel = pygame.Rect(704, 122, 552, 610)
        draw_rect(surface, panel, THEME['panel'], radius=10, border=1, border_color=THEME['border'])
        self.n_slider.draw(surface)
        self.algo_sel.draw(surface)
        self.solve_btn.draw(surface)
        self.step_btn.draw(surface)
        self.play_btn.draw(surface)
        self.cmp_btn.draw(surface)
        self.speed_slider.draw(surface)
        info_box = pygame.Rect(724, 314, 510, 178)
        draw_rect(surface, info_box, THEME['card'], radius=8, border=1, border_color=THEME['border'])
        v = self.info['valid']
        v_txt = 'Hợp lệ' if v is True else ('Không hợp lệ' if v is False else 'Chưa giải')
        v_col = THEME['ok'] if v is True else (THEME['danger'] if v is False else THEME['muted'])
        lines = [
            (f'N = {self.n_slider.value}   |   Số biến: {self.info["vars"]}   |   Số clause: {self.info["clauses"]}', THEME['text']),
            (f'Số bước: {self.info["steps"]}   |   Xung đột còn lại: {self.info["conflicts"]}', THEME['text']),
            (f'Thời gian: {self.info["time_s"]:.5f} s', THEME['text']),
            (f'Kết quả: {v_txt}', v_col),
        ]
        for i, (txt, col) in enumerate(lines):
            TextLabel((740, 330 + i * 36, 480, 30), txt, 15, col, i == 3).draw(surface)
        self.cmp_table.draw(surface)
        self.algo_sel.draw_overlay(surface)
