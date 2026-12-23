import unittest,copy,json
from project_b.benchmark import load_rows,split,screen
from project_b.checks import KINDS,Baseline,rules,statistical
from project_b.inject import inject
class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        train,cal,test=split(load_rows())
        cls.base=Baseline(train)
        cls.rows=screen(test,cls.base)[:600]
    def test_all_injectors(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                original=copy.deepcopy(self.rows)
                dirty,truth=inject(self.rows,kind,.15,311,self.base)
                self.assertEqual(self.rows,original)
                self.assertGreater(len(truth),0)
                self.assertEqual(len(dirty),len(original))
                self.assertEqual(dirty,inject(self.rows,kind,.15,311,self.base)[0])
                self.assertTrue(all(dirty[i]!=original[i] for i in truth))
                self.assertTrue(all(dirty[i]==original[i] for i in set(range(len(dirty)))-truth))
                self.assertTrue(all(a.kind in KINDS and 0<=a.index<len(dirty) for fn in (rules,statistical) for a in fn(dirty,self.base)))
    def test_rule_hard_defects(self):
        for kind in ["schema","type","date_format","swapped_geo","exact_duplicate","time_order","zip_borough","complaint_descriptor","resolution_status","pii"]:
            with self.subTest(kind=kind):
                dirty,truth=inject(self.rows,kind,.1,312,self.base)
                pred={a.index for a in rules(dirty,self.base) if a.kind==kind}
                self.assertEqual(pred&truth,truth)
    def test_near_duplicate(self):
        dirty,truth=inject(self.rows,"near_duplicate",.1,312,self.base)
        pred={a.index for a in rules(dirty,self.base) if a.kind=="near_duplicate"}
        self.assertGreaterEqual(len(truth&pred)/len(truth),.8)
    def test_statistical_null_spike(self):
        dirty,truth=inject(self.rows,"agency_null_spike",.1,312,self.base)
        pred={a.index for a in statistical(dirty,self.base) if a.kind=="agency_null_spike"}
        self.assertEqual(pred&truth,truth)
    def test_empty(self):
        self.assertEqual(rules([],self.base),[])
        self.assertEqual(statistical([],self.base),[])
