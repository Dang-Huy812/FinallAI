import threading
from pathlib import Path
import pygame
from common.screen import MetricsTab, Screen
from common.ui import THEME, Button, Selector, Slider, TabBar, TextLabel, draw_rect, font
from kakuro.core import CSP, BacktrackingSolver, Benchmark, KakuroBoard, SolverLimit, Verifier
from kakuro.report import run as run_report

DATA_DIR = Path(__file__).resolve().parent / 'data'
MAX_EVENTS = 20000


class KakuroScreen(Screen):
    def __init__(self, manager):
        self.manager = manager
        self.back_btn = Button((24, 18, 110, 36), 'Menu (Esc)', self.manager.pause)
        self.tabs = TabBar((160, 18, 340, 36), ['Mô phỏng', 'Số liệu'])
        boards = self._discover_boards()
        self.board_sel = Selector((744, 142, 240, 34), boards, 0, lambda _: self._load_board(), 'Bàn')
        self.cfg_sel = Selector((994, 142, 240, 34), list(Benchmark.CONFIGS.keys()), 3, label='Cấu hình')
        self.solve_btn = Button((744, 188, 160, 36), 'Giải & phát lại', self._solve_async, THEME['accent'], THEME['accent_hover'], (255, 255, 255))
        self.prune_btn = Button((914, 188, 150, 36), 'Hiện prune: BẬT', self._toggle_prune)
        self.prev_btn = Button((744, 236, 90, 34), 'Lùi', lambda: self._step(-1))
        self.next_btn = Button((844, 236, 90, 34), 'Tới', lambda: self._step(1))
        self.play_btn = Button((944, 236, 110, 34), 'Play', self._toggle_play)
        self.speed_slider = Slider((744, 304, 490, 20), 1, 60, 12, 1, 'Tốc độ (bước/s)')
        self.seek_slider = Slider((744, 362, 490, 20), 0, 1, 0, 1, 'Vị trí bước', on_change=self._on_seek)

        self.skip_prune = False
        self.board = None
        self.events = []
        self.ev_idx = 0
        self.playing = False
        self.solving = False
        self.accum = 0.0
        self.stats = {'assignments': 0, 'backtracks': 0, 'valid': None, 'truncated': False}
        self._load_board()

        self.runs_slider = Slider((580, 144, 220, 18), 1, 10, 3, 1, 'Số lần chạy')
        self.limit_slider = Slider((830, 144, 220, 18), 10, 200, 50, 10, 'Giới hạn (x1000)')
        self.metrics = MetricsTab(
            'kakuro',
            ['benchmark', 'solutions'],
            lambda: run_report(runs=self.runs_slider.value, limit=self.limit_slider.value * 1000),
            {'benchmark': ('config', 'assignments', None), 'solutions': ('row', 'value', None)},
            [self.runs_slider, self.limit_slider],
            self.manager.toast,
        )

    def _discover_boards(self):
        if not DATA_DIR.is_dir():
            return []
        return [p.name for p in sorted(DATA_DIR.glob('*.txt')) if p.read_text(encoding='utf-8').strip()]

    def _load_board(self):
        self.events = []
        self.ev_idx = 0
        self.playing = False
        self.play_btn.text = 'Play'
        self.stats = {'assignments': 0, 'backtracks': 0, 'valid': None, 'truncated': False}
        name = self.board_sel.value
        if not name:
            self.board = None
            return
        p = DATA_DIR / name
        if not p.is_file() or not p.read_text(encoding='utf-8').strip():
            self.board = None
            self.manager.toast.show(f'File bàn {name} đang rỗng', color=THEME['warn'])
            return
        self.board = KakuroBoard.load(p)

    def _toggle_prune(self):
        self.skip_prune = not self.skip_prune
        self.prune_btn.text = 'Hiện prune: TẮT' if self.skip_prune else 'Hiện prune: BẬT'

    def _toggle_play(self):
        if not self.events:
            return
        self.playing = not self.playing
        self.play_btn.text = 'Pause' if self.playing else 'Play'

    def _step(self, delta):
        if not self.events:
            return
        self.playing = False
        self.play_btn.text = 'Play'
        self.ev_idx = max(0, min(len(self.events) - 1, self.ev_idx + delta))
        self.seek_slider.value = self.ev_idx

    def _on_seek(self, val):
        if self.events:
            self.ev_idx = max(0, min(len(self.events) - 1, int(val)))

    def _solve_async(self):
        if self.solving:
            return
        if self.board is None:
            self.manager.toast.show('Không có bàn Kakuro hợp lệ', color=THEME['warn'])
            return
        self.solving = True
        self.solve_btn.enabled = False
        self.playing = False
        self.play_btn.text = 'Play'
        board = self.board
        cfg_name = self.cfg_sel.value
        skip_prune = self.skip_prune

        def worker():
            csp = CSP(board)
            kw = Benchmark.CONFIGS[cfg_name]
            solver = BacktrackingSolver(csp, limit=200000, **kw)
            evs = []
            truncated = False

            def listener(ev):
                nonlocal truncated
                if skip_prune and ev.kind == 'prune':
                    return
                if len(evs) < MAX_EVENTS:
                    evs.append(ev)
                else:
                    truncated = True

            solver.listeners.append(listener)
            try:
                sol = solver.solve()
            except SolverLimit:
                sol = None
            self.events = evs
            self.ev_idx = 0
            self.seek_slider.max_val = max(1, len(evs) - 1)
            self.seek_slider.value = 0
            self.stats = {'assignments': solver.assignments, 'backtracks': solver.backtracks, 'valid': Verifier.check(csp, sol), 'truncated': truncated}
            self.solving = False
            self.solve_btn.enabled = True
            self.manager.toast.show('Đã giải xong, sẵn sàng phát lại', color=THEME['ok'])

        threading.Thread(target=worker, daemon=True).start()

    def reset(self):
        self._load_board()

    def handle(self, event):
        if self.back_btn.handle(event) or self.tabs.handle(event):
            return
        if self.tabs.active == 1:
            self.metrics.handle(event)
            return
        if self.board_sel.handle(event) or self.cfg_sel.handle(event):
            return
        for w in (self.solve_btn, self.prune_btn, self.prev_btn, self.next_btn, self.play_btn, self.speed_slider, self.seek_slider):
            if w.handle(event):
                return

    def update(self, dt):
        if self.tabs.active == 1:
            self.metrics.update(dt)
            return
        if self.playing and self.events:
            self.accum += dt * self.speed_slider.value
            while self.accum >= 1.0 and self.playing:
                self.accum -= 1.0
                if self.ev_idx + 1 < len(self.events):
                    self.ev_idx += 1
                    self.seek_slider.value = self.ev_idx
                else:
                    self.playing = False
                    self.play_btn.text = 'Play'

    def _draw_board(self, surface):
        box = pygame.Rect(24, 122, 680, 610)
        draw_rect(surface, box, THEME['panel'], radius=10, border=1, border_color=THEME['border'])
        if self.board is None:
            TextLabel(box, 'Không có bàn Kakuro (kiểm tra kakuro/data/*.txt)', 16, THEME['muted'], align='center').draw(surface)
            return
        b = self.board
        cell = min((box.w - 36) / b.w, (box.h - 36) / b.h)
        ox = box.x + (box.w - cell * b.w) / 2
        oy = box.y + (box.h - cell * b.h) / 2
        ev = self.events[self.ev_idx] if self.events and self.ev_idx < len(self.events) else None
        doms = ev.domains if ev and ev.domains else {}
        assign = ev.assign if ev and ev.assign else {}
        clue_f = font(max(10, int(cell * 0.22)), True)
        val_f = font(max(14, int(cell * 0.45)), True)
        dom_f = font(max(9, int(cell * 0.18)), False)

        for r in range(b.h):
            for c in range(b.w):
                rect = pygame.Rect(int(ox + c * cell), int(oy + r * cell), int(cell) + 1, int(cell) + 1)
                v = b.cells[r][c]
                if v is not None:
                    pygame.draw.rect(surface, (218, 230, 246), rect)
                    pygame.draw.rect(surface, THEME['border'], rect, 1)
                    if v != (0, 0):
                        pygame.draw.line(surface, (140, 168, 205), rect.topleft, rect.bottomright, 1)
                        down, right = v
                        if down:
                            img = clue_f.render(str(down), True, THEME['warn'])
                            surface.blit(img, (rect.x + 5, rect.bottom - img.get_height() - 3))
                        if right:
                            img = clue_f.render(str(right), True, THEME['accent'])
                            surface.blit(img, (rect.right - img.get_width() - 5, rect.y + 3))
                    continue

                bg = (255, 255, 255)
                if ev and ev.cell == (r, c):
                    if ev.kind == 'assign':
                        bg = (196, 242, 212)
                    elif ev.kind == 'unassign':
                        bg = (255, 224, 180)
                    elif ev.kind == 'prune':
                        bg = (255, 204, 210)
                pygame.draw.rect(surface, bg, rect)
                pygame.draw.rect(surface, THEME['border'], rect, 1)

                if (r, c) in assign:
                    img = val_f.render(str(assign[(r, c)]), True, THEME['text'])
                    surface.blit(img, (rect.centerx - img.get_width() // 2, rect.centery - img.get_height() // 2))
                else:
                    dset = doms.get((r, c), set())
                    rem = ev.removed if (ev and ev.kind == 'prune' and ev.cell == (r, c) and ev.removed) else set()
                    sub = cell / 3.0
                    for d in range(1, 10):
                        if d not in dset and d not in rem:
                            continue
                        sr, sc = divmod(d - 1, 3)
                        col = THEME['danger'] if d in rem else THEME['muted']
                        img = dom_f.render(str(d), True, col)
                        cx = int(rect.x + (sc + 0.5) * sub - img.get_width() / 2)
                        cy = int(rect.y + (sr + 0.5) * sub - img.get_height() / 2)
                        surface.blit(img, (cx, cy))

    def draw(self, surface):
        surface.fill(THEME['bg'])
        draw_rect(surface, pygame.Rect(0, 0, 1280, 72), THEME['panel'])
        self.back_btn.draw(surface)
        self.tabs.draw(surface)
        TextLabel((540, 18, 700, 36), 'Kakuro — CSP & Constraint Propagation', 20, THEME['text'], True, 'right').draw(surface)
        if self.tabs.active == 1:
            self.metrics.draw(surface)
            return
        self._draw_board(surface)
        panel = pygame.Rect(724, 122, 532, 610)
        draw_rect(surface, panel, THEME['panel'], radius=10, border=1, border_color=THEME['border'])
        self.board_sel.draw(surface)
        self.cfg_sel.draw(surface)
        self.solve_btn.draw(surface)
        self.prune_btn.draw(surface)
        self.prev_btn.draw(surface)
        self.next_btn.draw(surface)
        self.play_btn.draw(surface)
        self.speed_slider.draw(surface)
        self.seek_slider.draw(surface)

        info = pygame.Rect(744, 412, 490, 298)
        draw_rect(surface, info, THEME['card'], radius=8, border=1, border_color=THEME['border'])
        ev = self.events[self.ev_idx] if self.events and self.ev_idx < len(self.events) else None
        ev_txt = f'Bước {self.ev_idx + 1}/{len(self.events)}: {ev.kind} {ev.cell or ""}' if ev else ('Đang giải...' if self.solving else 'Chưa chạy solver')
        v = self.stats['valid']
        v_txt = 'Hợp lệ' if v is True else ('Không hợp lệ' if v is False else '-')
        v_col = THEME['ok'] if v is True else (THEME['danger'] if v is False else THEME['muted'])
        lines = [
            (ev_txt, THEME['accent']),
            (f'Số lần gán (assignments): {self.stats["assignments"]}', THEME['text']),
            (f'Số lần quay lui (backtracks): {self.stats["backtracks"]}', THEME['text']),
            (f'Verifier: {v_txt}', v_col),
        ]
        if self.stats['truncated']:
            lines.append((f'Lưu ý: Đã giới hạn hiển thị tối đa {MAX_EVENTS} bước', THEME['warn']))
        for i, (txt, col) in enumerate(lines):
            TextLabel((760, 428 + i * 38, 460, 30), txt, 15, col, i in (0, 3)).draw(surface)
        TextLabel((760, 646, 460, 48), 'Xanh lá: Gán  |  Cam: Quay lui  |  Đỏ: Loại miền (Prune)', 13, THEME['muted'], align='center').draw(surface)
        self.board_sel.draw_overlay(surface)
        self.cfg_sel.draw_overlay(surface)
