import threading
import time
import pygame
from common.art import BLUE, GOLD, RED, sprite
from common.screen import MetricsTab, Screen
from common.ui import THEME, Button, Selector, Slider, TabBar, TextLabel, draw_rect
from tank.game import Action, Direction, GameState
from tank.players import AGENT_DIR, AgentLoader, HumanAgent, registry
from tank.report import run as run_report


class TankScreen(Screen):
    CELL = 44
    ANGLES = {Direction.UP: 0, Direction.LEFT: 90, Direction.DOWN: 180, Direction.RIGHT: 270}
    P1_KEYS = {pygame.K_w: Action.MOVE_UP, pygame.K_s: Action.MOVE_DOWN, pygame.K_a: Action.MOVE_LEFT, pygame.K_d: Action.MOVE_RIGHT, pygame.K_SPACE: Action.FIRE}
    P2_KEYS = {pygame.K_UP: Action.MOVE_UP, pygame.K_DOWN: Action.MOVE_DOWN, pygame.K_LEFT: Action.MOVE_LEFT, pygame.K_RIGHT: Action.MOVE_RIGHT, pygame.K_RETURN: Action.FIRE, pygame.K_KP_ENTER: Action.FIRE}

    def __init__(self, manager):
        self.manager = manager
        self.back_btn = Button((24, 18, 110, 36), 'Menu (Esc)', self.manager.pause)
        self.tabs = TabBar((160, 18, 340, 36), ['Chơi / Mô phỏng', 'Số liệu'])
        self.reg = registry()
        names = list(self.reg.keys())
        self.p1_sel = Selector((804, 142, 430, 34), names, names.index('Human') if 'Human' in names else 0, lambda _: self._restart(), 'P1 (Xanh)')
        self.p2_sel = Selector((804, 188, 430, 34), names, names.index('HeuristicAlphaBeta') if 'HeuristicAlphaBeta' in names else 0, lambda _: self._restart(), 'P2 (Đỏ)')
        self.restart_btn = Button((804, 238, 136, 36), 'Bắt đầu lại', self._restart, THEME['accent'], THEME['accent_hover'], (255, 255, 255))
        self.pause_btn = Button((950, 238, 136, 36), 'Tạm dừng', self._toggle_pause)
        self.step_btn = Button((1096, 238, 138, 36), 'Bước từng lượt', self._step_once)
        self.reload_btn = Button((804, 286, 200, 34), 'Tải lại agents/', self._reload_agents)
        self.speed_slider = Slider((804, 356, 430, 20), 1, 20, 5, 1, 'Tốc độ (lượt/s)')

        self.state = GameState.from_map()
        self.agents = [None, None]
        self.paused = False
        self.thinking = False
        self.pending_step = None
        self.accum = 0.0
        self.stats = [{'time_ms': 0.0, 'nodes': 0, 'act': '-'}, {'time_ms': 0.0, 'nodes': 0, 'act': '-'}]
        self._restart()

        self.depth_slider = Slider((580, 144, 220, 18), 1, 3, 2, 1, 'Độ sâu')
        self.seeds_slider = Slider((830, 144, 220, 18), 1, 10, 3, 1, 'Số seed')
        self.metrics = MetricsTab(
            'tank',
            ['decision', 'vs_random', 'duel'],
            lambda: run_report(depths=tuple(range(1, self.depth_slider.value + 1)), play_depth=self.depth_slider.value, duel_depth=self.depth_slider.value, seeds=self.seeds_slider.value),
            {'decision': ('depth', 'nodes', 'config'), 'vs_random': ('config', 'wins', None), 'duel': ('player0', 'turns', None)},
            [self.depth_slider, self.seeds_slider],
            self.manager.toast,
        )

    def _reload_agents(self):
        loader = AgentLoader(AGENT_DIR)
        bad = []
        if AGENT_DIR.is_dir():
            for p in sorted(AGENT_DIR.glob('*.py')):
                try:
                    loader.load(p)
                except Exception as ex:
                    bad.append(f'{p.name}: {ex}')
        self.reg = registry()
        names = list(self.reg.keys())
        self.p1_sel.set_options(names)
        self.p2_sel.set_options(names)
        if bad:
            self.manager.toast.show(f'Lỗi nạp agent: {bad[0]}', color=THEME['danger'])
        else:
            ext_n = sum(1 for k in names if k.startswith('ext:'))
            self.manager.toast.show(f'Đã tải lại agents/ ({ext_n} agent ngoài)', color=THEME['ok'])

    def _restart(self):
        self.state = GameState.from_map()
        self.prev, self.anim, self.booms = self.state, 1.0, []
        self.agents = [self.reg[self.p1_sel.value](0), self.reg[self.p2_sel.value](1)]
        self.paused = False
        self.pause_btn.text = 'Tạm dừng'
        self.thinking = False
        self.pending_step = None
        self.accum = 0.0
        self.stats = [{'time_ms': 0.0, 'nodes': 0, 'act': '-'}, {'time_ms': 0.0, 'nodes': 0, 'act': '-'}]

    def _toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.text = 'Tiếp tục' if self.paused else 'Tạm dừng'

    def _request_step(self):
        if self.thinking or self.state.is_terminal():
            return
        self.thinking = True
        snap = self.state.copy()
        a0, a1 = self.agents

        def worker():
            acts, st = [], []
            for ag in (a0, a1):
                t = time.perf_counter()
                try:
                    act = ag.choose_action(snap)
                except Exception:
                    act = Action.STAY
                dt_ms = (time.perf_counter() - t) * 1000.0
                acts.append(act)
                st.append({'time_ms': dt_ms, 'nodes': getattr(ag, 'nodes', 0), 'act': act.name})
            self.pending_step = (tuple(acts), st)
            self.thinking = False

        threading.Thread(target=worker, daemon=True).start()

    def _step_once(self):
        if not self.state.is_terminal():
            self._request_step()

    def reset(self):
        self._restart()

    def handle(self, event):
        if self.back_btn.handle(event) or self.tabs.handle(event):
            return
        if self.tabs.active == 1:
            self.metrics.handle(event)
            return
        if event.type == pygame.KEYDOWN:
            if isinstance(self.agents[0], HumanAgent) and event.key in self.P1_KEYS:
                self.agents[0].pending = self.P1_KEYS[event.key]
            if isinstance(self.agents[1], HumanAgent) and event.key in self.P2_KEYS:
                self.agents[1].pending = self.P2_KEYS[event.key]
        if self.p1_sel.handle(event) or self.p2_sel.handle(event):
            return
        for w in (self.restart_btn, self.pause_btn, self.step_btn, self.reload_btn, self.speed_slider):
            if w.handle(event):
                return

    def _animate(self, dt):
        self.booms = [(p, age + dt) for p, age in self.booms if age + dt < 0.35]
        if self.anim < 1.0:
            self.anim = min(1.0, self.anim + dt / min(0.45, 0.9 / self.speed_slider.value))
            if self.anim == 1.0:
                self.booms += [(end, 0.0) for _, end, hit in self.state.trails if hit and self.state.inside(end)]

    def update(self, dt):
        if self.tabs.active == 1:
            self.metrics.update(dt)
            return
        self._animate(dt)
        if self.anim < 1.0:
            return
        if self.pending_step is not None:
            acts, st = self.pending_step
            self.pending_step = None
            self.prev, self.state, self.anim = self.state, self.state.step(acts), 0.0
            self.stats = st
        if self.anim == 1.0 and not self.paused and not self.state.is_terminal():
            self.accum += dt * self.speed_slider.value
            if self.accum >= 1.0:
                self.accum = 0.0
                self._request_step()

    def _health(self, surface, pos, ratio):
        bar = pygame.Rect(int(pos[0]) + 5, int(pos[1]) - 2, self.CELL - 10, 6)
        draw_rect(surface, bar, (255, 255, 255), radius=3)
        draw_rect(surface, pygame.Rect(bar.x, bar.y, int(bar.w * max(0, ratio)), bar.h), THEME['ok'], radius=3)

    def _draw_board(self, surface):
        box = pygame.Rect(24, 122, 740, 610)
        draw_rect(surface, box, THEME['panel'], radius=10, border=1, border_color=THEME['border'])
        s, t, size = self.state, self.anim, self.CELL
        shown = self.prev if t < 1.0 else s
        ox, oy = box.centerx - size * s.w // 2, box.centery - size * s.h // 2
        at = lambda p: (ox + p[0] * size, oy + p[1] * size)
        mix = lambda a, b, k: (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        mid = lambda p: (ox + (p[0] + 0.5) * size, oy + (p[1] + 0.5) * size)
        for y in range(s.h):
            for x in range(s.w):
                pygame.draw.rect(surface, (232, 247, 226) if (x + y) % 2 else (243, 252, 238), (*at((x, y)), size, size))
        for pos, wall in shown.walls.items():
            surface.blit(sprite('wall', size), at(pos))
            self._health(surface, at(pos), wall.hp / 3)
        for i, color in enumerate((BLUE, RED)):
            base, tank = shown.bases[i], shown.tanks[i]
            if base.alive:
                surface.blit(sprite('base', size, color), at(base.pos))
                self._health(surface, at(base.pos), base.hp / 9)
            if tank.alive:
                pos = mix(at(self.prev.tanks[i].pos), at(s.tanks[i].pos), min(1.0, t * 1.5))
                surface.blit(pygame.transform.rotate(sprite('tank', size, color), self.ANGLES[s.tanks[i].dir]), pos)
                self._health(surface, pos, tank.hp / 6)
        if t < 1.0:
            for start, end, _ in s.trails:
                last = (max(-0.5, min(s.w - 0.5, end[0])), max(-0.5, min(s.h - 0.5, end[1])))
                for k in range(7, -1, -1):
                    pos = mix(mid(start), mid(last), max(0.0, t - k * 0.04))
                    pygame.draw.circle(surface, (255, 140 + k * 14, 40 + k * 20), pos, 7 - k * 0.7)
        else:
            for bullet in s.bullets:
                pygame.draw.circle(surface, (255, 140, 40), mid(bullet.pos), 7)
        for pos, age in self.booms:
            for radius, color in ((24, (255, 150, 60)), (16, GOLD), (8, (255, 250, 200))):
                pygame.draw.circle(surface, color, mid(pos), radius * (0.4 + age * 2))

    def draw(self, surface):
        surface.fill(THEME['bg'])
        draw_rect(surface, pygame.Rect(0, 0, 1280, 72), THEME['panel'])
        self.back_btn.draw(surface)
        self.tabs.draw(surface)
        TextLabel((540, 18, 700, 36), 'Tank Battle — Minimax & Alpha-Beta', 20, THEME['text'], True, 'right').draw(surface)
        if self.tabs.active == 1:
            self.metrics.draw(surface)
            return
        self._draw_board(surface)
        panel = pygame.Rect(784, 122, 472, 610)
        draw_rect(surface, panel, THEME['panel'], radius=10, border=1, border_color=THEME['border'])
        self.p1_sel.draw(surface)
        self.p2_sel.draw(surface)
        self.restart_btn.draw(surface)
        self.pause_btn.draw(surface)
        self.step_btn.draw(surface)
        self.reload_btn.draw(surface)
        self.speed_slider.draw(surface)

        info = pygame.Rect(804, 396, 430, 316)
        draw_rect(surface, info, THEME['card'], radius=8, border=1, border_color=THEME['border'])
        s = self.state
        w = s.winner() if s.is_terminal() else None
        status = f'Kết thúc — {"Hòa" if w is None else f"P{w + 1} thắng!"}' if s.is_terminal() else ('Tạm dừng' if self.paused else 'Đang chạy')
        status_col = THEME['ok'] if s.is_terminal() else THEME['warn']
        TextLabel((820, 410, 400, 28), f'Lượt: {s.turn} / {s.max_turns}   |   {status}', 16, status_col, True).draw(surface)
        for i, name in enumerate(('P1 (Xanh)', 'P2 (Đỏ)')):
            y = 452 + i * 96
            col = (82, 156, 255) if i == 0 else (240, 98, 108)
            TextLabel((820, y, 400, 24), f'{name}: Tank HP {s.tanks[i].hp}  |  Base HP {s.bases[i].hp}', 15, col, True).draw(surface)
            st = self.stats[i]
            TextLabel((820, y + 26, 400, 22), f'Hành động: {st["act"]}  |  States: {st["nodes"]}', 14, THEME['text']).draw(surface)
            TextLabel((820, y + 50, 400, 22), f'Thời gian suy nghĩ: {st["time_ms"]:.2f} ms', 14, THEME['muted']).draw(surface)
        TextLabel((820, 654, 400, 44), 'P1: WASD + Space   |   P2: Mũi tên + Enter', 13, THEME['muted'], align='center').draw(surface)
        self.p1_sel.draw_overlay(surface)
        self.p2_sel.draw_overlay(surface)
