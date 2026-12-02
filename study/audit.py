"""Independent checks of tickets, time order, oracle endpoints and expected costs."""
from collections import Counter, defaultdict
from .analysis import bank_map, winner
from .live import signature
from .votes import first_stop, normalize

def audit_events(jobs, k, slots):
    groups, last_end, arrived, prefix = defaultdict(list), {}, defaultdict(set), Counter()
    inversions = 0
    for j in jobs:
        q,s,i = j["qid"],j["slot"],j["index"]
        assert 0<=s<slots and 0<=i<k and i not in arrived[q]
        assert last_end.get(s,0) <= j["start_s"] <= j["end_s"] <= j["received_s"]
        assert j["latency_s"]>0 and j["latency_s"] <= j["end_s"]-j["start_s"]+1e-6
        assert j["tokens"]==len(j["token_ids"]) and j["answer"]==normalize(j["raw"])
        assert j["engine_ms"]["predicted_n"]==j["tokens"] and j["engine_ms"]["cache_n"]==0
        last_end[s] = j["received_s"]
        inversions += i != prefix[q]
        arrived[q].add(i)
        while prefix[q] in arrived[q]: prefix[q] += 1
        assert prefix[q]==j["committed"]
        groups[q].append(j)
    for q, js in groups.items():
        assert {j["index"] for j in js} == set(range(len(js)))
        assert [j["index"] for j in sorted(js,key=lambda j:j["start_s"])] == list(range(len(js)))
    return inversions

def audit_bank(jobs, rows, cfg):
    inv = audit_events(jobs, cfg["bank_k"],cfg["slots"])
    bank = bank_map(jobs)
    assert set(rows)==set(bank)
    for qid, js in bank.items():
        assert len(js)==cfg["bank_k"]
        assert [j["seed"] for j in js]==rows[qid]["seeds"]
        assert len(set(rows[qid]["seeds"]))==cfg["bank_k"]
    return bank,inv

def audit_live(r,bank):
    jobs, m, k = r["jobs"], r["policy"],r["k"]
    inv = audit_events(jobs,k,r["slots"])
    assert set(r["questions"])==set(bank)
    for j in jobs:
        original = bank[j["qid"]][j["index"]]
        assert j["seed"]==original["seed"] and signature(j)==signature(original)
    assert all(j["received_s"]<=r["elapsed_s"] for j in jobs)
    for qid,q in r["questions"].items():
        tape=[j["answer"] for j in bank[qid][:k]]
        assert q["winner"]==winner(tape[:q["prefix"]])
        if m!="asc": assert q["winner"]==winner(tape)
        assert q["issued"]==sum(j["qid"]==qid for j in jobs)
        assert q["prefix"]<=q["issued"]<=k
        rule = "asc" if m=="asc" else "li" if m.startswith("li") else "strict"
        first,_ = first_stop(tape,rule)
        if m=="full":
            assert q["prefix"]==q["issued"]==k
        elif m=="rr":
            assert q["prefix"]==first
        elif m=="li4" or m.startswith("fixed"):
            width=4 if m=="li4" else int(m[5:])
            assert q["prefix"]==q["issued"]==min(k,width*((first+width-1)//width))
        else:
            assert q["prefix"]==q["issued"]==first
    return inv
