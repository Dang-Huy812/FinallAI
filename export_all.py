from nqueens.report import run as nqueens
from tank.report import run as tank
from kakuro.report import run as kakuro

for f in (nqueens, tank, kakuro):
    f()