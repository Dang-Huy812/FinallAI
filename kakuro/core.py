import time
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
import pandas as pd


class KakuroBoard:
    def __init__(self, cells):
        self.cells, self.h, self.w = cells, len(cells), len(cells[0])

    @staticmethod
    def parse(tok):
        return None if tok == '.' else (0, 0) if tok == '#' else tuple(map(int, tok.split('/')))

    @classmethod
    def load(cls, path):
        with open(path, encoding='utf-8') as f:
            return cls([[cls.parse(t) for t in ln.split()] for ln in f if ln.strip()])

    def is_white(self, r, c):
        return 0 <= r < self.h and 0 <= c < self.w and self.cells[r][c] is None


@dataclass
class Run:
    cells: list
    total: int


def find_runs(board):
    runs = []
    for r in range(board.h):
        for c in range(board.w):
            clue = board.cells[r][c]
            if clue is None:
                continue
            for total, (dr, dc) in zip(clue, ((1, 0), (0, 1))):
                cells, rr, cc = [], r + dr, c + dc
                while board.is_white(rr, cc):
                    cells.append((rr, cc))
                    rr, cc = rr + dr, cc + dc
                if total and cells:
                    runs.append(Run(cells, total))
    return runs


class Constraint:
    def __init__(self, run):
        self.run = run

    def ok(self, assign):
        vals = [assign[c] for c in self.run.cells if c in assign]
        s = sum(vals)
        return len(set(vals)) == len(vals) and (s == self.run.total if len(vals) == len(self.run.cells) else s < self.run.total)


class CSP:
    def __init__(self, board):
        self.runs = find_runs(board)
        self.constraints = [Constraint(r) for r in self.runs]
        self.vars = [(r, c) for r in range(board.h) for c in range(board.w) if board.is_white(r, c)]
        self.domains = {v: set(range(1, 10)) for v in self.vars}
        self.runs_of = {v: [i for i, r in enumerate(self.runs) if v in r.cells] for v in self.vars}
        self.neighbors = {v: {c for i in self.runs_of[v] for c in self.runs[i].cells if c != v} for v in self.vars}


@lru_cache(maxsize=None)
def combos(total, length):
    return tuple(frozenset(c) for c in combinations(range(1, 10), length) if sum(c) == total)


def matchable(doms, vals):
    return not doms or any(matchable(doms[1:], vals - {v}) for v in doms[0] & vals)


class DomainReducer:
    @staticmethod
    def reduce(csp):
        doms = dict(csp.domains)
        for run in csp.runs:
            allowed = set().union(*combos(run.total, len(run.cells)))
            for c in run.cells:
                doms[c] = doms[c] & allowed
        return doms


class Propagator:
    def __init__(self, csp, emit=lambda *a: None):
        self.csp, self.emit = csp, emit

    def prune_run(self, doms, run):
        cells = run.cells
        ds = [doms[c] for c in cells]
        new = [set() for _ in cells]
        for combo in combos(run.total, len(cells)):
            for k in range(len(cells)):
                for v in combo & ds[k]:
                    if v not in new[k] and matchable(ds[:k] + ds[k + 1:], combo - {v}):
                        new[k].add(v)
        return dict(zip(cells, new))

    def propagate(self, doms, queue=None):
        runs = self.csp.runs
        q = deque(range(len(runs)) if queue is None else queue)
        while q:
            i = q.popleft()
            for c, nd in self.prune_run(doms, runs[i]).items():
                if nd != doms[c]:
                    if not nd:
                        return False
                    removed, doms[c] = doms[c] - nd, nd
                    self.emit('prune', c, None, doms, removed)
                    q.extend(j for j in self.csp.runs_of[c] if j != i and j not in q)
        return True


@dataclass
class SolverEvent:
    kind: str
    cell: tuple
    value: int
    removed: set
    domains: dict
    assign: dict


class SolverLimit(Exception):
    pass


class BacktrackingSolver:
    def __init__(self, csp, mrv=True, degree=True, lcv=True, inference='mac', reduce=True, limit=10 ** 9):
        self.csp, self.mrv, self.degree, self.lcv = csp, mrv, degree, lcv
        self.inference, self.reduce, self.limit = inference, reduce, limit
        self.listeners, self.assign, self.assignments, self.backtracks = [], {}, 0, 0
        self.prop = Propagator(csp, self.emit)

    def emit(self, kind, cell=None, value=None, domains=None, removed=None):
        if self.listeners:
            ev = SolverEvent(kind, cell, value, removed, dict(domains) if domains else None, dict(self.assign))
            for fn in self.listeners:
                fn(ev)

    def select(self, doms):
        free = [v for v in self.csp.vars if v not in self.assign]
        return min(free, key=lambda v: (len(doms[v]) if self.mrv else 0,
                                        -sum(n not in self.assign for n in self.csp.neighbors[v]) if self.degree else 0))

    def order(self, v, doms):
        vals = sorted(doms[v])
        return sorted(vals, key=lambda x: sum(x in doms[n] for n in self.csp.neighbors[v] if n not in self.assign)) if self.lcv else vals

    def infer(self, v, val, doms):
        if self.inference == 'mac':
            return self.prop.propagate(doms, self.csp.runs_of[v])
        if self.inference == 'fc':
            for n in self.csp.neighbors[v]:
                if n not in self.assign and val in doms[n]:
                    doms[n] = doms[n] - {val}
                    self.emit('prune', n, None, doms, {val})
                    if not doms[n]:
                        return False
        return True

    def search(self, doms):
        a = self.assign
        if len(a) == len(self.csp.vars):
            return dict(a)
        v = self.select(doms)
        for val in self.order(v, doms):
            self.assignments += 1
            if self.assignments > self.limit:
                raise SolverLimit
            a[v] = val
            ok = all(self.csp.constraints[i].ok(a) for i in self.csp.runs_of[v])
            if ok:
                nd = dict(doms)
                nd[v] = {val}
                self.emit('assign', v, val, nd)
                if self.infer(v, val, nd) and (r := self.search(nd)):
                    return r
            del a[v]
            self.backtracks += 1
            if ok:
                self.emit('unassign', v, val, doms)
        return None

    def solve(self):
        self.assign, self.assignments, self.backtracks = {}, 0, 0
        doms = DomainReducer.reduce(self.csp) if self.reduce else dict(self.csp.domains)
        self.emit('init', domains=doms)
        if self.inference == 'mac' and not self.prop.propagate(doms):
            return None
        sol = self.search(doms)
        if sol:
            self.emit('solution', domains={v: {x} for v, x in sol.items()})
        return sol


class Verifier:
    @staticmethod
    def check(csp, sol):
        return bool(sol) and len(sol) == len(csp.vars) and all(
            1 <= x <= 9 for x in sol.values()) and all(
            sum(sol[c] for c in r.cells) == r.total and len({sol[c] for c in r.cells}) == len(r.cells) for r in csp.runs)


class Benchmark:
    CONFIGS = {'no heuristic': dict(mrv=False, degree=False, lcv=False, inference=None, reduce=False),
               'MRV only': dict(mrv=True, degree=False, lcv=False, inference=None, reduce=False),
               'MRV+degree+LCV+FC': dict(inference='fc'),
               'MRV+degree+LCV+MAC': dict(inference='mac')}

    @staticmethod
    def run(board, runs=5, limit=200000):
        rows = []
        for name, kw in Benchmark.CONFIGS.items():
            for _ in range(runs):
                csp = CSP(board)
                s = BacktrackingSolver(csp, limit=limit, **kw)
                t = time.perf_counter()
                try:
                    sol = s.solve()
                except SolverLimit:
                    sol = None
                rows.append({'config': name, 'time_s': time.perf_counter() - t, 'assignments': s.assignments,
                             'backtracks': s.backtracks, 'correct': Verifier.check(csp, sol)})
        return pd.DataFrame(rows).groupby('config', sort=False).mean()