import unittest, tempfile
from pathlib import Path
import pymupdf
from studio import investigate, display, MODES, build
from council import Review, Finding
from evidence import entry

class Mock:
    def __init__(self,model):
        self.calls=self.tokens=0
    def __call__(self,role,data):
        if role=='General' and data['committee']: raise AssertionError('baseline polluted')
        self.calls+=1
        self.tokens+=30
        return Review(summary=role,query='alternative' if role=='Challenge' else '',findings=[
            Finding(observation='test',action='check',sources=[key]) for key in [*data['evidence'],'FAKE']])

class StudioTests(unittest.TestCase):
    def test_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with pymupdf.open() as d:
                d.new_page().insert_text((50,50),'Research question')
                d.save(p/'case.pdf')
            (p/'case.csv').write_text('a,b\n1,2\n3,4\n5,6\n')
            for mask in range(1,8):
                for mode in MODES:
                    args=('idea' if mask&1 else '',[p/'case.pdf'] if mask&2 else [],
                          p/'case.csv' if mask&4 else None,'public test',(['PubMed'] if mask==1 else []),mode,'mock',False)
                    r=list(investigate(*args,factory=Mock,fetch=lambda s,q: []))[-1]
                    self.assertEqual(len(r['routes']),mask.bit_count())
                    self.assertEqual(r['calls'],len(r['roles']))
                    self.assertEqual('General' in r['reviews'],mode in ('Compare Both','Single Agent'))
                    self.assertNotIn('FAKE',str(r))
                    self.assertTrue(r['done'])
                    self.assertEqual(len(display(r)[-1]),2)
    def test_follow(self):
        def fetch(src,q):return [('Test',[entry(q,2025,'','evidence','')],None)]
        r=list(investigate('abc',[],None,'query',['PubMed'],'Compare Both','mock',True,Mock,fetch))[-1]
        self.assertEqual(r['calls'],8)
        self.assertIn('First challenge',r['reviews'])
        self.assertEqual(len(r['papers']),2)
    def test_no_inputs(self):
        with self.assertRaises(ValueError):
            list(investigate('',[],None,'',[],'Tools only','',False))
    def test_interface(self):
        self.assertTrue(build().blocks)
