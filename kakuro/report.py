from pathlib import Path
import pandas as pd
from common.export import publish
from kakuro.core import KakuroBoard, CSP, BacktrackingSolver, Verifier, Benchmark

DATA = Path(__file__).parent / 'data'


def run(runs=3, limit=50000):
    bench, sols = [], []
    for p in sorted(DATA.glob('*.txt')):
        if not p.read_text(encoding='utf-8').strip():
            continue
        board = KakuroBoard.load(p)
        df = Benchmark.run(board, runs, limit).reset_index()
        df.insert(0, 'board', p.stem)
        bench.append(df)
        csp = CSP(board)
        sol = BacktrackingSolver(csp).solve()
        sols += [{'board': p.stem, 'row': r, 'col': c, 'value': v, 'valid': Verifier.check(csp, sol)} for (r, c), v in sorted((sol or {}).items())]
    return publish({'benchmark': pd.concat(bench, ignore_index=True), 'solutions': pd.DataFrame(sols)}, 'kakuro')


if __name__ == '__main__':
    run()