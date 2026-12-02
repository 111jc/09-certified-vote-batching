"""Shortest negative controls, found in increasing K on a binary alphabet."""
from collections import Counter
from itertools import product
from .io_utils import ROOT, write_json
from .votes import certified, first_stop, top

def find_examples():
    found = {}
    for k in range(1,10):
        for tape in product(("0","1"),repeat=k):
            winner = top(Counter(tape))[0]
            for t in range(1,k):
                c = Counter(tape[:t])
                now,a,b = top(c)
                for name, bad in (("replace_gt_with_ge", a-b >= k-t),("asc_095",certified(c,k-t,"asc"))):
                    if name not in found and bad and now != winner:
                        found[name] = dict(k=k,tape=list(tape),prefix=t,early=now,full=winner)
            if len(found) == 2:
                return found

if __name__ == "__main__":
    case = find_examples()
    case["extra_speculation"] = dict(k=3,tape=["0","0","0"],initial_safe_width=2,strict_stop=2,issued_if_one_more=3)
    case["given_example"] = dict(k=15,prefix=["2"]*2+["8"]*8,remaining=5,margin=6,winner="8")
    write_json(ROOT/"logs/counterexamples.json",case)
