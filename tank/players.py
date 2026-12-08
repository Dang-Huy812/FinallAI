import importlib.util
import inspect
import math
import random
from abc import ABC, abstractmethod
from pathlib import Path
from tank.game import Action, add

AGENT_DIR = Path(__file__).parent / 'agents'


class Agent(ABC):
    def __init__(self, player=0):
        self.player, self.nodes = player, 0

    @abstractmethod
    def choose_action(self, state):
        ...


class RandomAgent(Agent):
    def __init__(self, player=0, seed=None):
        super().__init__(player)
        self.rng = random.Random(seed)

    def choose_action(self, state):
        return self.rng.choice(state.legal_actions(self.player))


class HumanAgent(Agent):
    def __init__(self, player=0):
        super().__init__(player)
        self.pending = Action.STAY

    def choose_action(self, state):
        a, self.pending = self.pending, Action.STAY
        return a


class MinimaxAgent(Agent):
    prune = False

    def __init__(self, player=0, depth=3):
        super().__init__(player)
        self.depth = depth

    def moves(self, s, p):
        return s.legal_actions(p)

    def leaf(self, s, d):
        return s.utility(self.player) * (d + 1) if s.is_terminal() else 0

    def join(self, a, b):
        return (a, b) if self.player == 0 else (b, a)

    def value(self, s, d, al, be):
        self.nodes += 1
        if d == 0 or s.is_terminal():
            return self.leaf(s, d)
        v = -math.inf
        for a in self.moves(s, self.player):
            v = max(v, self.reply(s, a, d, al, be))
            al = max(al, v)
            if self.prune and al >= be:
                break
        return v

    def reply(self, s, a, d, al, be):
        v = math.inf
        for b in self.moves(s, 1 - self.player):
            v = min(v, self.value(s.step(self.join(a, b)), d - 1, al, be))
            be = min(be, v)
            if self.prune and al >= be:
                break
        return v

    def choose_action(self, state):
        self.nodes = 0
        best, bv, al = None, -math.inf, -math.inf
        for a in self.moves(state, self.player):
            v = self.reply(state, a, self.depth, al, math.inf)
            if v > bv:
                best, bv, al = a, v, max(al, v)
        return best


class AlphaBetaAgent(MinimaxAgent):
    prune = True


class Evaluator:
    def __init__(self, hp=10, base=12, dist=-2, aim=8, threat=6):
        self.hp, self.base, self.dist, self.aim, self.threat = hp, base, dist, aim, threat

    def aims(self, s, pos, d, target):
        x, y = pos
        for _ in range(max(s.w, s.h)):
            x, y = x + d.value[0], y + d.value[1]
            if (x, y) == target:
                return True
            if (x, y) in s.walls or not s.inside((x, y)):
                return False
        return False

    def __call__(self, s, p):
        o = 1 - p
        mt, et, mb, eb = s.tanks[p], s.tanks[o], s.bases[p], s.bases[o]
        dist = lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1])
        sc = self.hp * (mt.hp - et.hp) + self.base * (mb.hp - eb.hp)
        sc += self.dist * (dist(mt.pos, eb.pos) - dist(et.pos, mb.pos))
        sc += self.aim * (self.aims(s, mt.pos, mt.dir, eb.pos) + self.aims(s, mt.pos, mt.dir, et.pos)
                          - self.aims(s, et.pos, et.dir, mt.pos) - self.aims(s, et.pos, et.dir, mb.pos))
        sc -= self.threat * sum(b.owner == o and self.aims(s, b.pos, b.dir, mt.pos) for b in s.bullets)
        sc += self.threat * sum(b.owner == p and self.aims(s, b.pos, b.dir, et.pos) for b in s.bullets)
        return sc


class HeuristicMinimaxAgent(MinimaxAgent):
    def __init__(self, player=0, depth=3, evaluator=None):
        super().__init__(player, depth)
        self.evaluator = evaluator or Evaluator()

    def leaf(self, s, d):
        return s.utility(self.player) * (d + 1) if s.is_terminal() else self.evaluator(s, self.player)


class HeuristicAlphaBetaAgent(HeuristicMinimaxAgent):
    prune = True

    def moves(self, s, p):
        t, goal, foe = s.tanks[p], s.bases[1 - p].pos, s.tanks[1 - p].pos

        def key(a):
            if a is Action.FIRE:
                return (0, 0) if self.evaluator.aims(s, t.pos, t.dir, goal) or self.evaluator.aims(s, t.pos, t.dir, foe) else (2, 0)
            if a.direction is None:
                return (3, 0)
            q = add(t.pos, a.direction.value)
            return (1, abs(q[0] - goal[0]) + abs(q[1] - goal[1]))

        return sorted(s.legal_actions(p), key=key)


class AgentLoader:
    def __init__(self, folder=AGENT_DIR):
        self.folder = Path(folder)

    def load(self, path):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return next(c for _, c in inspect.getmembers(mod, inspect.isclass) if c.__module__ == mod.__name__ and hasattr(c, 'choose_action'))

    def discover(self):
        found = {}
        for p in sorted(self.folder.glob('*.py')) if self.folder.is_dir() else []:
            try:
                found[p.stem] = self.load(p)
            except Exception:
                pass
        return found


def registry(folder=AGENT_DIR):
    reg = {'Human': HumanAgent, 'Random': RandomAgent,
           'Minimax': lambda p: MinimaxAgent(p, 2),
           'AlphaBeta': lambda p: AlphaBetaAgent(p, 3),
           'HeuristicMinimax': lambda p: HeuristicMinimaxAgent(p, 2),
           'HeuristicAlphaBeta': lambda p: HeuristicAlphaBetaAgent(p, 3)}
    reg.update({f'ext:{k}': v for k, v in AgentLoader(folder).discover().items()})
    return reg