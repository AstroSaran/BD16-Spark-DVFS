import unittest
from itertools import product
from replay import (Stage, plan, simulate, FIXED, choices, transition, estimate,
                    frontier, Setting)


class TestReplay(unittest.TestCase):
    def setUp(self):
        self.stages = [{2:Stage(140, .7, 488), 4:Stage(100, .75, 580)},
                       {2:Stage(120, .45, 490), 4:Stage(105, .34, 495)},
                       {2:Stage(200, .9, 650), 4:Stage(130, .96, 820)}]

    def test_optimum(self):
        all_plans = []
        for path in product(*(choices(s, "Joint") for s in self.stages)):
            t = e = 0
            prev = FIXED
            for s, cfg in zip(self.stages, path):
                a, b = estimate(s[cfg.slots], cfg)
                switch = transition(prev, cfg, 2)
                t += a+switch
                e += b+switch*.01
                prev = cfg
            all_plans.append((t, e))
        for budget in (335, 360, 440, 600, 1000):
            got = plan(self.stages, "Joint", budget)
            self.assertAlmostEqual(got[1], min(e for t,e in all_plans if t<=budget+1e-8))

    def test_deadline_fallback(self):
        t, _, _ = plan(self.stages, "Joint", 1)
        self.assertAlmostEqual(t, 335)

    def test_resource_limits(self):
        for s in self.stages:
            for cfg in choices(s, "Joint"):
                self.assertGreaterEqual(cfg.heap, s[cfg.slots].minimum)
            self.assertTrue(all(cfg.f==1 for cfg in choices(s,"Size")))
            self.assertTrue(all(cfg[:2]==FIXED[:2] for cfg in choices(s,"DVFS")))

    def test_accounting(self):
        ms, j, trace = simulate(self.stages,self.stages,"Joint",420)
        self.assertAlmostEqual(ms, sum(t[4]+t[5] for t in trace))
        self.assertAlmostEqual(j, sum(t[6] for t in trace))
        self.assertAlmostEqual(420-ms,trace[-1][-1])

    def test_feedback(self):
        slowed=[{c:s._replace(ms=s.ms*3) for c,s in self.stages[0].items()}]+self.stages[1:]
        a=simulate(self.stages,slowed,"Joint",490)
        b=simulate(self.stages,slowed,"OpenLoop",490)
        self.assertEqual(a[2][0],b[2][0])
        self.assertLess(a[0],b[0])

    def test_no_deadline(self):
        self.assertEqual(plan(self.stages,"NoDeadline",0),plan(self.stages,"Joint",1e9))

    def test_pruning(self):
        self.assertEqual(list(frontier([(10,5),(10,3),(11,4),(12,2)])),[(10,3),(12,2)])


if __name__=="__main__":
    unittest.main()
