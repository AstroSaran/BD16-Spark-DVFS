import unittest,tempfile
from pathlib import Path
from dedicated.worker_meter import Meter
from dedicated.control import choose
class Safety(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name)
        self.cpus=[base/'policy0',base/'policy1']
        self.energy=base/'mock-package'/'energy_uj'
        self.energy.parent.mkdir()
        self.energy.write_text('900000')
        (self.energy.parent/'name').write_text('package-0')
        (self.energy.parent/'max_energy_range_uj').write_text('1000000')
        for p in self.cpus:
            p.mkdir()
            for k,n in [('min',800),('max',2400),('cur',1300)]:
                (p/('scaling_'+k+'_freq')).write_text(str(n))
        self.m=Meter(base,base,[1600,3200],fixture_packages=[self.energy.parent])
    def check_max(self,n):
        self.assertTrue(all(int((p/'scaling_max_freq').read_text())==n for p in self.cpus))
    def test_reject(self):
        for value in (1800,3200,-1):
            with self.assertRaises(ValueError):self.m.begin(value)
            self.check_max(2400)
    def test_wrap(self):
        self.m.begin(1600)
        self.check_max(1600)
        self.energy.write_text('100000')
        r=self.m.end()
        self.assertEqual(r['counter_wraps'],1)
        self.assertAlmostEqual(r['package_j'],.2)
        self.check_max(2400)
    def test_expire(self):
        self.m.begin(1600)
        self.m.start-=100
        with self.assertRaises(RuntimeError):self.m.end()
        self.check_max(2400)
    def test_restore_on_error(self):
        self.m.begin(1600)
        self.energy.write_text('invalid')
        with self.assertRaises(ValueError):self.m.end()
        self.check_max(2400)
    def test_joint(self):
        options=[{(0,1000):(2,3),(1,2000):(1,6)}]*3
        self.assertEqual(choose(options,6),(0,1000))
        self.assertEqual(choose(options,3),(1,2000))
        self.assertEqual(choose(options,1),(1,2000))
