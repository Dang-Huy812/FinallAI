from functools import lru_cache
import pygame as pg

BLUE, RED, GOLD, TEAL = (66, 153, 240), (245, 101, 101), (255, 196, 57), (112, 193, 179)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def box(s, c, rect, r=8, edge=5):
    pg.draw.rect(s, c, rect, border_radius=r)
    pg.draw.rect(s, shade(c, 0.65), rect, edge, border_radius=r)


def blob(s, c, pos, r):
    pg.draw.circle(s, c, pos, r)
    pg.draw.circle(s, shade(c, 0.65), pos, r, 5)


def poly(s, c, pts):
    pg.draw.polygon(s, c, pts)
    pg.draw.polygon(s, shade(c, 0.65), pts, 6)


def queen(s, c):
    poly(s, c, [(48, 140), (25, 58), (68, 98), (66, 40), (100, 90), (134, 40), (132, 98), (175, 58), (152, 140)])
    for p in [(25, 52), (66, 34), (100, 26), (134, 34), (175, 52)]:
        blob(s, (255, 126, 150), p, 13)
    box(s, c, (45, 134, 110, 24))
    box(s, shade(c, 1.1), (32, 156, 136, 26), 12)
    for x, col in [(72, BLUE), (100, RED), (128, TEAL)]:
        blob(s, col, (x, 146), 8)


def tank(s, c):
    for x in (22, 134):
        box(s, shade(c, 0.8), (x, 40, 44, 145), 18)
        for y in range(56, 175, 20):
            pg.draw.line(s, shade(c, 1.2), (x + 8, y), (x + 36, y), 7)
    box(s, c, (52, 56, 96, 116), 20)
    box(s, shade(c, 1.15), (87, 5, 26, 100), 6)
    box(s, shade(c, 0.9), (80, 4, 40, 22), 5)
    blob(s, shade(c, 1.15), (100, 118), 36)
    blob(s, (255, 255, 255), (100, 118), 13)


def wall(s, c):
    box(s, (255, 214, 165), (6, 6, 188, 188), 16)
    for row in range(4):
        for x in range(-40 if row % 2 else 8, 190, 92):
            box(s, c, pg.Rect(x, 14 + row * 44, 86, 38).clip((14, 14, 172, 172)), 6, 4)


def base(s, c):
    box(s, (255, 244, 214), (22, 78, 156, 112), 10)
    poly(s, c, [(8, 88), (100, 18), (192, 88)])
    box(s, shade(c, 1.1), (78, 126, 44, 64), 18)
    pg.draw.line(s, shade(c, 0.65), (100, 22), (100, 0), 6)
    pg.draw.polygon(s, c, [(103, 0), (148, 12), (103, 26)])


def grid(s, c):
    for i in range(9):
        x, y = 12 + i % 3 * 60, 12 + i // 3 * 60
        box(s, c if i in (0, 1, 3) else (255, 255, 255), (x, y, 56, 56), 8)


PAINTERS = {'queen': (queen, GOLD), 'tank': (tank, BLUE), 'wall': (wall, (244, 156, 105)), 'base': (base, BLUE), 'grid': (grid, GOLD)}


@lru_cache(maxsize=None)
def sprite(name, size, color=None):
    paint, default = PAINTERS[name]
    s = pg.Surface((200, 200), pg.SRCALPHA)
    paint(s, color or default)
    return pg.transform.smoothscale(s, (size, size))
