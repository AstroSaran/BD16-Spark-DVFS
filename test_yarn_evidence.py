"""Cross-check both archived YARN logs against the online controller."""
import json,unittest,itertools,statistics
from pathlib import Path
DATA=Path(__file__).resolve().parent/'evidence'
class Receipts(unittest.TestCase):
    def test_cold(self):
        a=json.loads((DATA/'yarn_profiles.json').read_text())
        self.assertEqual(a['master'],'yarn')
        self.assertEqual([v['request'][0] for v in a['experiments']],[1,1,2,2,1])
        for row in a['experiments']:
            self.assertEqual(row['cut'],88835)
            for c in row['containers']:
                self.assertEqual([c['vcores'],c['mb']-384],row['request'])
    def test_pipeline(self):
        for file in ('yarn_adaptive.json','yarn_narrow.json'):
            t=json.loads((DATA/file).read_text())
            self.assertEqual(t['master'],'yarn')
            self.assertEqual(len(t['jobs']),16)
            self.assertFalse(t['dvfs'])
            self.assertIsNone(t['hardware_energy'])
            self.assertEqual({x[0] for x in t['containers'].values()},{'nm1','nm2'})
            cal=t['calibration']
            for i,label in enumerate(('cal-small','cal-large')):
                for k in range(3):
                    seq=[j['actions'][k] for j in t['jobs'] if j['policy']==label]
                    self.assertEqual(len(seq),3)
                    self.assertEqual(cal[k][i][0],statistics.median(a['elapsed'] for a in seq))
                    self.assertAlmostEqual(cal[k][i][1],statistics.median(a['elapsed']*len(a['containers'])*(2,3.5)[i] for a in seq))
            expected=None
            for j in t['jobs']:
                self.assertEqual(len(j['actions']),3)
                if j['deadline_ms']:
                    self.assertEqual(j['deadline_ms'],round(1.5*sum(row[1][0] for row in cal),3))
                    self.assertEqual(j['late'],j['wall_ms']>j['deadline_ms'])
                answer=[j['blocks']]+[a['value'] for a in j['actions']]
                if expected is None: expected=answer
                self.assertEqual(answer,expected)
                for k,a in enumerate(j['actions']):
                    if j['policy']=='sizing':
                        options=[]
                        for path in itertools.product([0,1],repeat=3-k):
                            options.append((sum(cal[k+i][p][0] for i,p in enumerate(path)),sum(cal[k+i][p][1] for i,p in enumerate(path)),path))
                        ok=[z for z in options if z[0]<=a['remaining']]
                        best=min(ok,key=lambda z:(z[1],z[0])) if ok else min(options)
                        self.assertEqual(a['index'],best[2][0])
                    else:
                        self.assertEqual(a['index'],int(j['policy']!='cal-small'))
                    self.assertTrue(a['containers'])
                    for cid in a['containers']:
                        self.assertIn(t['app'].split('_')[1],cid)
                        self.assertEqual(t['containers'][cid][1:],[[1,1024],[2,1536]][a['index']])
