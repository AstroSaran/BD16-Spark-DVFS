"""Offline invariants for a single-job, shuffle-boundary YARN test."""
import json,unittest,statistics
from pathlib import Path

class StageProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((Path(__file__).parent/'evidence/yarn_shuffle.json').read_text())
        cls.rows=cls.data['jobs']

    def test_paired_design(self):
        self.assertEqual(self.data['master'],'yarn')
        self.assertIsNone(self.data['physical_energy_j'])
        self.assertFalse(self.data['frequency_control'])
        self.assertEqual(len(self.rows),19)
        warm=self.rows[:3]
        self.assertEqual([x['rep'] for x in warm],[-3,-2,-1])
        limit=round(1.5*statistics.median(x['wall_ms'] for x in warm),3)
        self.assertEqual(limit,self.data['deadline_ms'])
        for rep in range(8):
            pair=self.rows[3+2*rep:5+2*rep]
            self.assertEqual([r['rep'] for r in pair],[rep,rep])
            self.assertEqual([r['path'] for r in pair],['LSL','LLL'] if rep%2 else ['LLL','LSL'])
            for r in pair:
                self.assertEqual(r['late'],r['wall_ms']>limit)
        self.assertEqual(len({r['answer_sha256'] for r in self.rows}),1)
        self.assertEqual(len({r['job'] for r in self.rows}),19)

    def test_shuffle_boundaries_and_containers(self):
        seen=set()
        for job in self.rows:
            self.assertEqual(len(job['stages']),3)
            for i,s in enumerate(job['stages']):
                self.assertNotIn(s['stage'],seen)
                seen.add(s['stage'])
                self.assertEqual(sum(s['tasks'].values()),[16,1,8][i])
                self.assertGreater(s['stage_ms'],0)
                if i<2:self.assertGreater(s['shuffle_write'],0)
                if i>0:self.assertGreater(s['shuffle_read'],0)
                for cid in s['tasks']:
                    self.assertIn(self.data['app'].split('_')[1],cid)
                    node,c,m=self.data['containers'][cid]
                    self.assertIn(node,('nm1','nm2'))
                    self.assertEqual([c,m],[1,1024] if job['path'][i]=='S' else [2,1536])
        self.assertEqual(len(seen),57)
