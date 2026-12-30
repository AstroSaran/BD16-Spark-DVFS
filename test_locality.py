import unittest
from locality_baseline import Node,shortlist,schedule,NODES,JOBS
class Placement(unittest.TestCase):
    def test_replicas_and_racks_change_ranking(self):
        for method in ['greedy','pareto']:
            def winner(rack):
                nodes=(Node('a','east',5,10,(1,)),Node('b','west',5,10,(1,)),Node('c',rack,1,100,(2,)))
                return shortlist(nodes,[1,2],1,method,0)[0].name
            self.assertEqual([winner('east'),winner('west')],['a','b'])
            for i in [0,1]:
                pool=(Node('x','r',10,10,(0,)),Node('y','r',10,10,(1,)))
                self.assertEqual(shortlist(pool,[i],1,method,0)[0],pool[i])
    def test_assignment(self):
        for job in JOBS:
            for method in ['random','greedy','pareto']:
                r=schedule(NODES,job,method,13)
                self.assertEqual(r,schedule(NODES,job,method,13))
                self.assertEqual([t['block'] for t in r['tasks']],list(job))
                self.assertTrue(all(t['node'] in r['pool'] for t in r['tasks']))
                self.assertGreater(r['estimated_active_j'],0)
                self.assertGreater(schedule(NODES,job,method,13,0)['tardy_s'],0)
