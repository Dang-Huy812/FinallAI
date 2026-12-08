import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def save(tables, game):
    folder = ROOT / 'results' / game
    folder.mkdir(parents=True, exist_ok=True)
    flat = {k: v.reset_index(drop=isinstance(v.index, pd.RangeIndex)) for k, v in tables.items()}
    for k, v in flat.items():
        v.to_csv(folder / f'{k}.csv', index=False, encoding='utf-8-sig')
    data = {k: json.loads(v.to_json(orient='records')) for k, v in flat.items()}
    (folder / 'summary.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return flat, folder


def publish(tables, game):
    flat, folder = save(tables, game)
    for k, v in flat.items():
        print(f'\n[{game}] {k}\n{v.to_string(index=False)}')
    print(f'\nSaved to {folder}')
    return flat