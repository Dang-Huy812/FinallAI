import random
import time
from collections import defaultdict
from itertools import combinations
import pandas as pd
from pysat.solvers import Glucose3


class Board:
    def __init__(self, n):
        self.n = n

    def var(self, i, j):
        return i * self.n + j + 1

    def cell(self, v):
        return divmod(v - 1, self.n)

    def to_queens(self, model):
        q = [0] * self.n
        for v in model:
            if 0 < v <= self.n ** 2:
                i, j = self.cell(v)
                q[j] = i
        return q

    @staticmethod
    def is_valid(q):
        n = len(q) if q else 0
        return n > 0 and all(len({f(r, c) for c, r in enumerate(q)}) == n for f in (lambda r, c: r, lambda r, c: r - c, lambda r, c: r + c))


class CNFBuilder:
    def __init__(self, n):
        self.n = n
        self.board = Board(n)

    def build(self):
        n, v = self.n, self.board.var
        groups = defaultdict(list)
        for i in range(n):
            for j in range(n):
                for key in (('r', i), ('c', j), ('d', i - j), ('a', i + j)):
                    groups[key].append(v(i, j))
        clauses = [g for k, g in groups.items() if k[0] in 'rc']
        clauses += [[-a, -b] for g in groups.values() for a, b in combinations(g, 2)]
        return clauses

    def count(self):
        return len(self.build())


class SatSolver:
    @staticmethod
    def solve(n):
        t = time.perf_counter()
        with Glucose3(bootstrap_with=CNFBuilder(n).build()) as s:
            model = s.get_model() if s.solve() else None
        return (Board(n).to_queens(model) if model else None), time.perf_counter() - t


class MinConflicts:
    def __init__(self, max_steps=10000, seed=None):
        self.max_steps, self.rng = max_steps, random.Random(seed)

    def init(self, n):
        return [self.rng.randrange(n) for _ in range(n)]

    def conflicts(self, q, c, r):
        return sum(q[k] == r or abs(q[k] - r) == abs(k - c) for k in range(len(q)) if k != c)

    def conflicted(self, q):
        return [c for c in range(len(q)) if self.conflicts(q, c, q[c])]

    def pick(self, q, cs):
        return self.rng.choice(cs)

    def solve(self, n, on_step=None):
        q, t = self.init(n), time.perf_counter()
        if on_step:
            on_step(list(q), None, None, len(self.conflicted(q)), 0)
        for step in range(self.max_steps + 1):
            cs = self.conflicted(q)
            if not cs:
                return q, step, time.perf_counter() - t
            c = self.pick(q, cs)
            vals = [self.conflicts(q, c, r) for r in range(n)]
            m = min(vals)
            q[c] = self.rng.choice([r for r, v in enumerate(vals) if v == m])
            if on_step:
                on_step(list(q), c, q[c], len(self.conflicted(q)), step + 1)
        return None, self.max_steps, time.perf_counter() - t


class HeuristicMinConflicts(MinConflicts):
    def init(self, n):
        q = []
        for c in range(n):
            vals = [sum(q[k] == r or abs(q[k] - r) == c - k for k in range(c)) for r in range(n)]
            m = min(vals)
            q.append(self.rng.choice([r for r, v in enumerate(vals) if v == m]))
        return q

    def pick(self, q, cs):
        s = {c: self.conflicts(q, c, q[c]) for c in cs}
        m = max(s.values())
        return self.rng.choice([c for c, v in s.items() if v == m])


class Benchmark:
    @staticmethod
    def sat(ns):
        rows = []
        for n in ns:
            sol, t = SatSolver.solve(n)
            rows.append({'N': n, 'variables': n * n, 'clauses': CNFBuilder(n).count(), 'time_s': t, 'valid': Board.is_valid(sol)})
        return pd.DataFrame(rows)

    @staticmethod
    def min_conflicts(ns, runs=20, max_steps=5000):
        rows = []
        for cls in (MinConflicts, HeuristicMinConflicts):
            for n in ns:
                res = [cls(max_steps, seed).solve(n) for seed in range(runs)]
                ok = [r for r in res if r[0] is not None]
                rows.append({'algorithm': cls.__name__, 'N': n, 'success_rate': len(ok) / runs,
                             'avg_steps': pd.Series([r[1] for r in ok], dtype=float).mean(),
                             'avg_time_s': pd.Series([r[2] for r in ok], dtype=float).mean()})
        return pd.DataFrame(rows)