from common.export import publish
from tank.experiment import Experiment


def run(depths=(1, 2, 3), play_depth=2, duel_depth=2, seeds=3):
    e = Experiment()
    return publish({'decision': e.scaling(depths), 'vs_random': e.vs_random(play_depth, seeds), 'duel': e.duel(duel_depth)}, 'tank')


if __name__ == '__main__':
    run()