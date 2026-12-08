import random
import sys
import pygame as pg

W, H, CELL, N_MAP, TICK = 900, 660, 40, 15, 450
BG, PANEL, INK, LINE = (244, 249, 255), (255, 255, 255), (52, 73, 102), (205, 220, 238)
BLUE, RED, GOLD, ACCENT = (66, 153, 240), (245, 101, 101), (255, 196, 57), (112, 193, 179)
DIRS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}
ANGLE = {"U": 0, "L": 90, "D": 180, "R": 270}
KEYS = [
    {pg.K_w: "U", pg.K_s: "D", pg.K_a: "L", pg.K_d: "R", pg.K_SPACE: "F"},
    {pg.K_UP: "U", pg.K_DOWN: "D", pg.K_LEFT: "L", pg.K_RIGHT: "R", pg.K_RETURN: "F"},
]


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def sprite(paint, size):
    s = pg.Surface((200, 200), pg.SRCALPHA)
    paint(s)
    return pg.transform.smoothscale(s, (size, size))


def box(s, c, rect, r=8, edge=5):
    pg.draw.rect(s, c, rect, border_radius=r)
    pg.draw.rect(s, shade(c, 0.65), rect, edge, border_radius=r)


def blob(s, c, pos, r):
    pg.draw.circle(s, c, pos, r)
    pg.draw.circle(s, shade(c, 0.65), pos, r, 5)


def queen(s, c=GOLD):
    pts = [(48, 140), (25, 58), (68, 98), (66, 40), (100, 90), (134, 40), (132, 98), (175, 58), (152, 140)]
    pg.draw.polygon(s, c, pts)
    pg.draw.polygon(s, shade(c, 0.65), pts, 6)
    for p in [(25, 52), (66, 34), (100, 26), (134, 34), (175, 52)]:
        blob(s, (255, 126, 150), p, 13)
    pg.draw.line(s, shade(c, 0.65), (100, 38), (100, 90), 6)
    box(s, c, (45, 134, 110, 24))
    box(s, shade(c, 1.1), (32, 156, 136, 26), 12)
    for x, col in [(72, BLUE), (100, RED), (128, ACCENT)]:
        blob(s, col, (x, 146), 8)


def tank(c):
    def paint(s):
        for x in (22, 134):
            box(s, shade(c, 0.8), (x, 40, 44, 145), 18)
            for y in range(56, 175, 20):
                pg.draw.line(s, shade(c, 1.2), (x + 8, y), (x + 36, y), 7)
        box(s, c, (52, 56, 96, 116), 20)
        box(s, shade(c, 1.15), (87, 5, 26, 100), 6)
        box(s, shade(c, 0.9), (80, 4, 40, 22), 5)
        blob(s, shade(c, 1.15), (100, 118), 36)
        blob(s, (255, 255, 255), (100, 118), 13)
    return paint


def wall(s):
    box(s, (255, 214, 165), (6, 6, 188, 188), 16)
    for row in range(4):
        for x in range(-40 if row % 2 else 8, 190, 92):
            r = pg.Rect(x, 14 + row * 44, 86, 38).clip((14, 14, 172, 172))
            box(s, (244, 156, 105), r, 6, 4)


def base(c):
    def paint(s):
        box(s, (255, 244, 214), (22, 78, 156, 112), 10)
        roof = [(8, 88), (100, 18), (192, 88)]
        pg.draw.polygon(s, c, roof)
        pg.draw.polygon(s, shade(c, 0.65), roof, 6)
        box(s, shade(c, 1.1), (78, 126, 44, 64), 18)
        pg.draw.line(s, INK, (100, 22), (100, 0), 6)
        pg.draw.polygon(s, c, [(103, 0), (148, 12), (103, 26)])
    return paint


class Button:
    def __init__(self, text, rect, action, color=BLUE):
        self.text, self.rect, self.action, self.color = text, pg.Rect(rect), action, color

    def draw(self, app):
        hover = self.rect.collidepoint(pg.mouse.get_pos())
        pg.draw.rect(app.screen, shade(self.color, 1.12) if hover else self.color, self.rect, border_radius=14)
        app.text(self.text, self.rect.center, (255, 255, 255))


class Queens:
    def __init__(self, n=8):
        self.n, self.cols, self.steps, self.clock = n, random.choices(range(n), k=n), 0, 0

    def conflicts(self, c, r):
        return sum(x != c and (y == r or abs(y - r) == abs(x - c)) for x, y in enumerate(self.cols))

    def bad(self):
        return [c for c, r in enumerate(self.cols) if self.conflicts(c, r)]

    def update(self, dt):
        self.clock += dt
        if self.clock < 250 or not (bad := self.bad()):
            return
        c = random.choice(bad)
        scores = [self.conflicts(c, r) for r in range(self.n)]
        self.cols[c] = random.choice([r for r, v in enumerate(scores) if v == min(scores)])
        self.clock, self.steps = 0, self.steps + 1

    def key(self, k):
        if k in (pg.K_UP, pg.K_DOWN):
            self.__init__(max(4, min(14, self.n + (1 if k == pg.K_UP else -1))))

    def draw(self, app):
        size = 560 // self.n
        img, bad = sprite(queen, size - 4), set(self.bad())
        for x in range(self.n):
            for y in range(self.n):
                color = (255, 205, 210) if x in bad and self.cols[x] == y else (255, 255, 255) if (x + y) % 2 == 0 else (196, 226, 250)
                pg.draw.rect(app.screen, color, (30 + x * size, 60 + y * size, size, size))
            app.screen.blit(img, (32 + x * size, 62 + self.cols[x] * size))
        for i, t in enumerate([f"N = {self.n}", f"Số bước: {self.steps}", f"Xung đột: {len(bad)} quân", "Phím ↑ ↓ đổi N", "Esc: tạm dừng"]):
            app.text(t, (750, 120 + i * 45))


class Tanks:
    def __init__(self):
        self.pos, self.face, self.hp = [(1, 7), (13, 7)], ["R", "L"], [6, 6]
        self.bases, self.base_hp = [(0, 7), (14, 7)], [9, 9]
        self.walls = {(x, y): 3 for x in (4, 7, 10) for y in range(2, 13) if y not in (4, 10)}
        self.queue, self.bullets, self.shots, self.booms, self.clock, self.winner = [None, None], [], [], [], 0, None
        self.prev = self.pos[:]
        self.images = [sprite(tank(c), CELL) for c in (BLUE, RED)]
        self.base_images = [sprite(base(c), CELL) for c in (BLUE, RED)]
        self.wall_image = sprite(wall, CELL)

    def key(self, k):
        for i, keys in enumerate(KEYS):
            if k in keys:
                self.queue[i] = keys[k]

    def free(self, p):
        return all(0 <= v < N_MAP for v in p) and p not in self.walls and p not in self.bases and p not in self.pos

    def solid(self, p):
        return p in self.walls or p in self.bases or p in self.pos

    def trace(self, start, face, fresh):
        (x, y), (dx, dy), path = start, DIRS[face], [start]
        if not fresh and self.solid(start):
            return [start, start], start, face
        for _ in range(3):
            x, y = x + dx, y + dy
            if not (0 <= x < N_MAP and 0 <= y < N_MAP):
                return path, None, None
            path.append((x, y))
            if self.solid((x, y)):
                return path, (x, y), face
        return path, None, face

    def hit(self, p):
        if p in self.walls:
            self.walls[p] -= 1
            if not self.walls[p]:
                del self.walls[p]
        for spots, hps in ((self.pos, self.hp), (self.bases, self.base_hp)):
            if p in spots:
                hps[spots.index(p)] -= 1

    def finish(self):
        self.bullets = [(path[-1], face, False) for path, target, face in self.shots if face and not target]
        for _, target, _ in self.shots:
            if target:
                self.hit(target)
                self.booms.append([target, 0])
        self.shots = []
        lost = [min(self.hp[i], self.base_hp[i]) <= 0 for i in (0, 1)]
        if any(lost):
            self.winner = "Hòa" if all(lost) else "Đỏ thắng" if lost[0] else "Xanh thắng"

    def step(self):
        actions, self.queue, self.prev = self.queue, [None, None], self.pos[:]
        for i, a in enumerate(actions):
            if a in DIRS:
                self.face[i] = a
                p = tuple(v + d for v, d in zip(self.pos[i], DIRS[a]))
                if self.free(p):
                    self.pos[i] = p
        self.bullets += [(self.pos[i], self.face[i], True) for i, a in enumerate(actions) if a == "F"]
        self.shots = [self.trace(*b) for b in self.bullets]

    def update(self, dt):
        self.booms = [[p, t + dt] for p, t in self.booms if t + dt < 350]
        if self.winner:
            return
        self.clock += dt
        if self.clock >= TICK:
            self.finish()
            self.clock = 0
            if not self.winner:
                self.step()

    def draw(self, app):
        at = lambda p: (30 + p[0] * CELL, 45 + p[1] * CELL)
        mid = lambda p: tuple(v + CELL // 2 for v in at(p))
        lerp = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        for x in range(N_MAP):
            for y in range(N_MAP):
                pg.draw.rect(app.screen, (232, 247, 226) if (x + y) % 2 else (241, 251, 235), (*at((x, y)), CELL, CELL))
        for p, hp in self.walls.items():
            app.screen.blit(self.wall_image, at(p))
            app.bar(at(p), hp / 3)
        t = min(1, self.clock / TICK)
        for i in (0, 1):
            app.screen.blit(self.base_images[i], at(self.bases[i]))
            app.bar(at(self.bases[i]), self.base_hp[i] / 9)
            p = lerp(self.prev[i], self.pos[i], min(1, t * 1.5))
            app.screen.blit(pg.transform.rotate(self.images[i], ANGLE[self.face[i]]), at(p))
            app.bar(at(p), self.hp[i] / 6)
        for path, _, _ in self.shots:
            s = t * (len(path) - 1)
            for k in range(7, -1, -1):
                u = max(0, s - k * 0.12)
                j = min(int(u), len(path) - 2)
                if j >= 0:
                    pg.draw.circle(app.screen, (255, 140 + k * 14, 40 + k * 20), lerp(mid(path[j]), mid(path[j + 1]), u - j), 7 - k * 0.7)
        for p, age in self.booms:
            for r, c in ((24, (255, 150, 60)), (16, GOLD), (8, (255, 250, 200))):
                pg.draw.circle(app.screen, c, mid(p), r * (0.4 + age / 500))
        for i, (name, color, keys) in enumerate([("Xanh", BLUE, "WASD + Space"), ("Đỏ", RED, "Mũi tên + Enter")]):
            for j, line in enumerate([f"Tank {name}", f"HP tank: {self.hp[i]}/6", f"HP căn cứ: {self.base_hp[i]}/9", keys]):
                app.text(line, (766, 100 + i * 200 + j * 34), color if j == 0 else INK)
        app.text("Esc: tạm dừng", (766, 520))
        if self.winner:
            app.text(f"{self.winner}! Nhấn Esc để chơi lại", (330, 24), RED)


class App:
    def __init__(self):
        pg.init()
        self.screen = pg.display.set_mode((W, H))
        pg.display.set_caption("AI Games")
        self.font = pg.font.SysFont("segoeui,arial,dejavusans", 21, bold=True)
        self.title = pg.font.SysFont("segoeui,arial,dejavusans", 44, bold=True)
        self.game, self.kind, self.paused = None, None, False

    def text(self, t, pos, color=INK, font=None):
        img = (font or self.font).render(t, True, color)
        self.screen.blit(img, img.get_rect(center=pos))

    def bar(self, pos, ratio):
        pg.draw.rect(self.screen, (255, 255, 255), (pos[0] + 4, pos[1] - 3, CELL - 8, 6), border_radius=3)
        pg.draw.rect(self.screen, (72, 201, 120), (pos[0] + 4, pos[1] - 3, (CELL - 8) * max(0, ratio), 6), border_radius=3)

    def open(self, kind):
        self.kind, self.game, self.paused = kind, kind and kind(), False

    def resume(self):
        self.paused = False

    def quit(self):
        pg.quit()
        sys.exit()

    def buttons(self):
        make = lambda items, top: [Button(t, (320, top + i * 74, 260, 56), a, c) for i, (t, a, c) in enumerate(items)]
        if not self.game:
            return make([("N-Queens", lambda: self.open(Queens), BLUE), ("Tank Battle", lambda: self.open(Tanks), ACCENT), ("Thoát", self.quit, RED)], 260)
        if self.paused:
            return make([("Tiếp tục", self.resume, ACCENT), ("Reset", lambda: self.open(self.kind), BLUE), ("Menu chính", lambda: self.open(None), (160, 140, 230)), ("Thoát", self.quit, RED)], 200)
        return [Button("Tạm dừng", (700, 590, 140, 44), lambda: setattr(self, "paused", True), ACCENT)]

    def draw(self):
        self.screen.fill(BG)
        if self.game:
            self.game.draw(self)
        else:
            self.text("AI GAMES", (450, 90), BLUE, self.title)
            for x, paint in ((340, queen), (450, tank(BLUE)), (560, tank(RED))):
                self.screen.blit(sprite(paint, 90), (x - 45, 135))
        if self.paused:
            veil = pg.Surface((W, H), pg.SRCALPHA)
            veil.fill((255, 255, 255, 190))
            self.screen.blit(veil, (0, 0))
            pg.draw.rect(self.screen, PANEL, (280, 110, 340, 410), border_radius=24)
            pg.draw.rect(self.screen, LINE, (280, 110, 340, 410), 3, border_radius=24)
            self.text("TẠM DỪNG", (450, 155), BLUE)
        for b in self.buttons():
            b.draw(self)

    def run(self):
        clock = pg.time.Clock()
        while True:
            dt = clock.tick(60)
            for e in pg.event.get():
                if e.type == pg.QUIT:
                    self.quit()
                if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
                    next((b.action() for b in self.buttons() if b.rect.collidepoint(e.pos)), None)
                if e.type == pg.KEYDOWN and self.game:
                    if e.key == pg.K_ESCAPE:
                        self.paused = not self.paused
                    elif not self.paused:
                        self.game.key(e.key)
            if self.game and not self.paused:
                self.game.update(dt)
            self.draw()
            pg.display.flip()


if __name__ == "__main__":
    App().run()