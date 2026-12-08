import time
from itertools import permutations
import pandas as pd
from tank.game import GameState
from tank.players import MinimaxAgent, AlphaBetaAgent, HeuristicMinimaxAgent, HeuristicAlphaBetaAgent, RandomAgent

SCENARIO = [".......",
            ".#...#.",
            "BT...tb",
            ".#...#.",
            "......."]

CONFIGS = {'Minimax': MinimaxAgent, 'AlphaBeta': AlphaBetaAgent,
           'HeuristicMinimax': HeuristicMinimaxAgent, 'HeuristicAlphaBeta': HeuristicAlphaBetaAgent}

LABEL = {0: 'player0', 1: 'player1', None: 'draw'}


class Experiment:
    def __init__(self, hp=2, max_turns=10, rows=SCENARIO):
        self.state = GameState.from_map(rows, tank_hp=hp, base_hp=hp, wall_hp=hp, max_turns=max_turns)

    def decision(self, cls, depth):
        a, t = cls(0, depth), time.perf_counter()
        act = a.choose_action(self.state)
        return act, time.perf_counter() - t, a.nodes

    def match(self, a0, a1):
        s, agents, nodes, secs = self.state, (a0, a1), [0, 0], [0.0, 0.0]
        while not s.is_terminal():
            acts = []
            for i, a in enumerate(agents):
                t = time.perf_counter()
                acts.append(a.choose_action(s))
                secs[i] += time.perf_counter() - t
                nodes[i] += a.nodes
            s = s.step(tuple(acts))
        return s.winner(), s.turn, nodes, secs

    def scaling(self, depths):
        rows = [{'depth': d, 'config': n, 'time_s': t, 'nodes': k, 'action': a.name}
                for d in depths for n, c in CONFIGS.items() for a, t, k in [self.decision(c, d)]]
        df = pd.DataFrame(rows)
        mm = df[df.config == 'Minimax'].set_index('depth')
        df['nodes_vs_minimax'] = df.nodes / df.depth.map(mm.nodes)
        df['same_action_as_minimax'] = df.action == df.depth.map(mm.action)
        return df

    def vs_random(self, depth, seeds):
        rows = []
        for n, c in CONFIGS.items():
            res = [self.match(c(0, depth), RandomAgent(1, s)) for s in range(seeds)]
            rows.append({'config': n, 'depth': depth, 'games': seeds,
                         'wins': sum(r[0] == 0 for r in res), 'draws': sum(r[0] is None for r in res),
                         'losses': sum(r[0] == 1 for r in res), 'avg_turns': sum(r[1] for r in res) / seeds,
                         'avg_nodes': sum(r[2][0] for r in res) / seeds, 'avg_time_s': sum(r[3][0] for r in res) / seeds})
        return pd.DataFrame(rows)

    def duel(self, depth):
        rows = []
        for (n0, c0), (n1, c1) in permutations(CONFIGS.items(), 2):
            w, turns, nodes, secs = self.match(c0(0, depth), c1(1, depth))
            rows.append({'player0': n0, 'player1': n1, 'depth': depth, 'result': LABEL[w], 'turns': turns,
                         'nodes0': nodes[0], 'nodes1': nodes[1], 'time0_s': secs[0], 'time1_s': secs[1]})
        return pd.DataFrame(rows)