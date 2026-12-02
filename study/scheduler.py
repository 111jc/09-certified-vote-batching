"""One deterministic dispatcher drives both physical HTTP requests and discrete events."""
from collections import Counter
from dataclasses import dataclass, field
from heapq import heappop, heappush
from .votes import certified, safe_width, top

def rule_for(policy):
    if policy.startswith("li"): return "li"
    if policy == "asc": return "asc"
    return "strict"

def width(policy, counts, remaining):
    if policy in ("rr", "full"):
        return remaining
    if policy in ("strict1", "li1", "asc"):
        return 1
    if policy.startswith("fixed"):
        return min(int(policy[5:]), remaining)
    if policy == "li4":
        return min(4, remaining)
    _, first, second = top(counts)
    gap = first - second
    if policy == "safe":
        return safe_width(remaining, gap)
    if policy == "li_safe":
        # A tie-aware certificate can trigger already at equality.
        return min(remaining, max(1, (remaining - gap + 1) // 2))
    raise ValueError(policy)

@dataclass
class Question:
    issued: int = 0
    committed: int = 0
    horizon: int = 0
    buffer: dict = field(default_factory=dict)
    counts: Counter = field(default_factory=Counter)
    winner: str | None = None
    decision_prefix: int = 0
    decision_s: float = 0.0

class Dispatcher:
    def __init__(self, qids, k, slots, policy):
        if not qids or k < 1 or slots < 1 or len(set(qids)) != len(qids):
            raise ValueError("expected distinct questions, positive K and positive capacity")
        self.qids, self.k, self.slots, self.policy = list(qids), k, slots, policy
        self.rule = rule_for(policy)
        self.questions = {qid: Question(horizon=width(policy, {}, k)) for qid in qids}
        self.cursor = 0
        self.owners = {}
        self.free = list(range(slots))

    def issue(self):
        if not self.free:
            return None
        for _ in self.qids:
            qid = self.qids[self.cursor]
            self.cursor = (self.cursor + 1) % len(self.qids)
            q = self.questions[qid]
            if q.winner is None and q.issued < q.horizon:
                slot = heappop(self.free)
                ticket = (qid, q.issued)
                q.issued += 1
                assert slot not in self.owners and q.issued <= self.k
                self.owners[slot] = ticket
                return slot, *ticket
        return None

    def receive(self, slot, qid, index, answer, now):
        if self.owners.get(slot) != (qid, index):
            raise ValueError("ticket/slot ownership mismatch")
        del self.owners[slot]
        heappush(self.free, slot)
        q = self.questions[qid]
        assert index >= q.committed and index not in q.buffer
        q.buffer[index] = answer
        while q.committed in q.buffer:
            q.counts[q.buffer.pop(q.committed)] += 1
            q.committed += 1
            if q.winner is not None:
                continue
            at_barrier = q.committed == q.horizon
            if self.policy != "rr" and not at_barrier:
                continue
            remaining = self.k - q.committed
            if remaining == 0 or (self.policy != "full" and certified(q.counts, remaining, self.rule)):
                q.winner = top(q.counts)[0]
                q.decision_prefix, q.decision_s = q.committed, now
            elif at_barrier:
                assert not q.buffer and q.issued == q.committed
                q.horizon = q.committed + width(self.policy, q.counts, remaining)
        return q.committed

    def finish(self):
        assert not self.owners and len(self.free) == self.slots
        assert all(q.winner is not None and q.issued == q.committed and not q.buffer for q in self.questions.values())

def replay(qids, bank, k, slots, policy):
    plan = Dispatcher(qids, k, slots, policy)
    active, jobs, now = [], [], 0.0
    while True:
        while (ticket := plan.issue()) is not None:
            slot, qid, index = ticket
            row = bank[qid][index]
            duration = row["latency_s"]
            heappush(active, (now + duration, slot, qid, index, now))
        if not active:
            break
        now, slot, qid, index, start = heappop(active)
        row = bank[qid][index]
        prefix = plan.receive(slot, qid, index, row["answer"], now)
        jobs.append(dict(qid=qid, index=index, slot=slot, start_s=start, end_s=now,
                         latency_s=row["latency_s"], tokens=row["tokens"], committed=prefix))
    plan.finish()
    return plan, jobs, now
