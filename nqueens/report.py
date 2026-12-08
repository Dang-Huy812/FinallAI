from common.export import publish
from nqueens.core import Benchmark


def run(sat_ns=range(4, 31), mc_ns=(8, 16, 32, 64, 100), runs=20, max_steps=5000):
    return publish({'sat': Benchmark.sat(sat_ns), 'min_conflicts': Benchmark.min_conflicts(mc_ns, runs, max_steps)}, 'nqueens')


if __name__ == '__main__':
    run()