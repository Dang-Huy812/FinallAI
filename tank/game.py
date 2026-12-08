from dataclasses import dataclass, replace
from enum import Enum


class Direction(Enum):
    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)


class Action(Enum):
    MOVE_UP = Direction.UP
    MOVE_DOWN = Direction.DOWN
    MOVE_LEFT = Direction.LEFT
    MOVE_RIGHT = Direction.RIGHT
    FIRE = 'fire'
    STAY = 'stay'

    @property
    def direction(self):
        return self.value if isinstance(self.value, Direction) else None


def add(p, d):
    return p[0] + d[0], p[1] + d[1]


@dataclass
class Entity:
    pos: tuple
    hp: int = 1

    def hit(self):
        self.hp -= 1

    @property
    def alive(self):
        return self.hp > 0


@dataclass
class Tank(Entity):
    hp: int = 6
    dir: Direction = Direction.UP


@dataclass
class Base(Entity):
    hp: int = 9


@dataclass
class Wall(Entity):
    hp: int = 3


@dataclass
class Bullet:
    pos: tuple
    dir: Direction
    owner: int


MAP = ["...........",
       "..#.....#..",
       "..#.....#..",
       "....#.#....",
       "BT...#...tb",
       "....#.#....",
       "..#.....#..",
       "..#.....#..",
       "..........."]


class GameState:
    def __init__(self, w, h, tanks, bases, walls, bullets=(), turn=0, max_turns=200):
        self.w, self.h, self.tanks, self.bases, self.walls = w, h, tanks, bases, walls
        self.bullets, self.turn, self.max_turns = list(bullets), turn, max_turns
        self.trails = []

    @classmethod
    def from_map(cls, rows=MAP, tank_hp=6, base_hp=9, wall_hp=3, max_turns=200):
        tanks, bases, walls = [None, None], [None, None], {}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch == '#':
                    walls[(x, y)] = Wall((x, y), wall_hp)
                elif ch in 'Tt':
                    i = 'Tt'.index(ch)
                    tanks[i] = Tank((x, y), tank_hp, Direction.RIGHT if i == 0 else Direction.LEFT)
                elif ch in 'Bb':
                    bases[('Bb'.index(ch))] = Base((x, y), base_hp)
        return cls(len(rows[0]), len(rows), tanks, bases, walls, max_turns=max_turns)

    def copy(self):
        return GameState(self.w, self.h, [replace(t) for t in self.tanks], [replace(b) for b in self.bases],
                         {p: replace(w) for p, w in self.walls.items()}, [replace(b) for b in self.bullets],
                         self.turn, self.max_turns)

    def inside(self, p):
        return 0 <= p[0] < self.w and 0 <= p[1] < self.h

    def blocked(self, p):
        return not self.inside(p) or p in self.walls or any(e.pos == p and e.alive for e in (*self.tanks, *self.bases))

    def legal_actions(self, player):
        t = self.tanks[player]
        return [a for a in Action if a.direction is None or a.direction != t.dir or not self.blocked(add(t.pos, a.direction.value))]

    def step(self, actions):
        s = self.copy()
        s.turn += 1
        for t, a in zip(s.tanks, actions):
            if a.direction:
                t.dir = a.direction
        goal = [add(t.pos, a.direction.value) if a.direction and not s.blocked(add(t.pos, a.direction.value)) else t.pos
                for t, a in zip(s.tanks, actions)]
        if goal[0] == goal[1]:
            goal = [t.pos for t in s.tanks]
        for t, g in zip(s.tanks, goal):
            t.pos = g
        s.bullets += [Bullet(t.pos, t.dir, i) for i, (t, a) in enumerate(zip(s.tanks, actions)) if a is Action.FIRE]
        s.bullets = [b for b in s.bullets if not s.fly(b)]
        return s

    def fly(self, b):
        start, hit = b.pos, False
        for _ in range(3):
            b.pos = add(b.pos, b.dir.value)
            if hit := self.absorb(b.pos):
                break
        self.trails.append((start, b.pos, hit))
        return hit

    def absorb(self, p):
        if not self.inside(p):
            return True
        e = next((e for e in (*self.tanks, *self.bases, *self.walls.values()) if e.pos == p and e.alive), None)
        if e is None:
            return False
        e.hit()
        if isinstance(e, Wall) and not e.alive:
            del self.walls[p]
        return True

    def is_terminal(self):
        return self.turn >= self.max_turns or any(not e.alive for e in (*self.tanks, *self.bases))

    def winner(self):
        lost = [not t.alive or not b.alive for t, b in zip(self.tanks, self.bases)]
        if lost[0] != lost[1]:
            return int(lost[0])
        if lost[0]:
            return None
        h = [t.hp + b.hp for t, b in zip(self.tanks, self.bases)]
        return None if h[0] == h[1] else int(h[1] > h[0])

    def utility(self, player):
        w = self.winner()
        return 0 if w is None else 1000 if w == player else -1000