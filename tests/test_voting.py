import itertools
import math
import unittest
from collections import Counter
from fractions import Fraction
from study.scheduler import Dispatcher, replay
from study.examples import timing_witness
from study.votes import INVALID, certified, first_stop, normalize, priority, safe_width, top

def oracle(xs):
    c = Counter(xs)
    return min(c, key=lambda x:(-c[x], priority(x)))

class VotingTests(unittest.TestCase):
    def test_format(self):
        for text in ("12", " +0012 ", "#### 12.000"):
            self.assertEqual(normalize(text), "12")
        self.assertEqual(normalize("-0"), "0")
        self.assertEqual(normalize("-2,004"), "-2004")
        for text in ("", "1,2", "12.30", "NaN", "Answer: 12", "1\n2", "3."):
            self.assertEqual(normalize(text), INVALID)

    def test_absent_tie_and_example(self):
        self.assertEqual(top({}), (None, 0, 0))
        self.assertFalse(certified({}, 3, "strict"))
        self.assertTrue(certified(Counter({"3":8,"2":2}), 5, "strict"))
        self.assertFalse(certified(Counter({"0":3,"1":1}), 2, "strict"))
        self.assertTrue(certified(Counter({"0":3,"1":1}), 2, "li"))
        self.assertFalse(certified(Counter({"0":2}), 2, "li"))
        self.assertTrue(certified(Counter({INVALID:3}), 2, "li"))
        self.assertEqual(oracle([INVALID,"0"]), "0")

    def test_all_tapes(self):
        for k in range(1,8):
            for tape in itertools.product(("1","0",INVALID), repeat=k):
                w = oracle(tape)
                for rule in ("strict","li"):
                    self.assertEqual(first_stop(tape,rule)[1], w)
                t, _ = first_stop(tape, "strict")
                i = 0
                while i < t:
                    _, a, b = top(Counter(tape[:i]))
                    step = safe_width(k-i, a-b)
                    self.assertLessEqual(i+step, t)
                    i += step
                self.assertEqual(t,i)

    def test_sharp_open_certificate(self):
        for t in range(1,5):
            for prefix in itertools.product(("1","0",INVALID), repeat=t):
                for r in range(4):
                    alphabet = ("-9","1","0",INVALID)
                    outcomes = {oracle(prefix+s) for s in itertools.product(alphabet, repeat=r)}
                    self.assertEqual(certified(Counter(prefix), r, "li"), len(outcomes)==1)

    def test_asc_matches_beta_integral(self):
        # Independent exact integral of x^a (1-x)^b on [1/2,1] and [0,1].
        for a in range(1,33):
            for b in range(min(a,32-a)+1):
                terms=[Fraction((-1)**j*math.comb(b,j),a+j+1) for j in range(b+1)]
                integral=sum(terms)
                upper=sum(v*(1-Fraction(1,2**(a+j+1))) for j,v in enumerate(terms))
                self.assertEqual(certified(Counter({"0":a,"1":b}),3,"asc"), upper/integral>=Fraction(19,20))

    def test_change_of_leader_and_tight_width(self):
        for n in range(5):
            for p in itertools.product(("0","1","2"),repeat=n):
                lead,a,b=top(Counter(p))
                for suffix in itertools.product(("0","1","2","3"),repeat=2):
                    _,c,d=top(Counter(p+suffix))
                    self.assertLessEqual(c-d,a-b+2)
                for r in range(max(1,a-b),8):
                    width=safe_width(r,a-b)
                    if width<r:
                        augmented=p+(lead or "0",)*width
                        _,c,d=top(Counter(augmented))
                        self.assertGreater(c-d,r-width)

    def test_wave_and_ownership(self):
        plan = Dispatcher(["A"], 3, 2, "safe")
        j0, j1 = plan.issue(), plan.issue()
        self.assertEqual(plan.receive(*j1,"1",.2),0)
        with self.assertRaises(ValueError):
            plan.receive(*j1,"1",.2)
        self.assertIsNone(plan.issue())
        self.assertEqual(plan.receive(*j0,"1",.4),2)
        self.assertIsNone(plan.issue())
        plan.finish()
        self.assertEqual(plan.questions["A"].issued,2)
        with self.assertRaises(ValueError): Dispatcher(["A"],0,1,"safe")

    def test_out_of_order(self):
        bank = {str(q):[dict(answer=x, latency_s=(1+((i+3*q)*7)%13)/10, tokens=1)
                        for i,x in enumerate(tape)] for q,tape in enumerate((
                            ("1",)*9, tuple("121212121"), tuple("353511240")))}
        for slots in (1,2,3,7,30):
            for method in ("safe","strict1","fixed2","fixed4","fixed8","rr","full","li1","li4","li_safe","asc"):
                plan, jobs, _ = replay(list(bank),bank,9,slots,method)
                self.assertEqual(len({(j["qid"], j["index"]) for j in jobs}),len(jobs))
                for qid,q in plan.questions.items():
                    xs = [j["answer"] for j in bank[qid]]
                    if method != "asc": self.assertEqual(q.winner,oracle(xs))
                    if method == "safe": self.assertEqual(q.issued,first_stop(xs,"strict")[0])
                    if method == "li_safe": self.assertEqual(q.issued,first_stop(xs,"li")[0])
                    self.assertEqual(sorted(j["index"] for j in jobs if j["qid"]==qid),list(range(q.issued)))

    def test_timing_can_degrade(self):
        x=timing_witness()
        self.assertEqual((x["k"],x["elapsed"]["strict1"],x["elapsed"]["safe"]),(2,3,4))

if __name__ == "__main__": unittest.main()
