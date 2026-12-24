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
                          p/'case.csv' if mask&4 else None,'public test',(['PubMed'] if mask==1 else []),mode,'gemini-3.5-flash-lite',False)
                    r=list(investigate(*args,factory=Mock,fetch=lambda s,q: []))[-1]
                    self.assertEqual(len(r['routes']),mask.bit_count())
                    self.assertEqual(r['calls'],len(r['roles'])+len(r['audits']))
                    self.assertEqual('General' in r['reviews'],mode in ('Compare Both','Single Agent'))
                    self.assertNotIn('FAKE',str(r))
                    self.assertTrue(r['done'])
                    self.assertEqual(len(display(r)[-1]),5+sum(k in r['reviews'] for k in ('General','Chair')))
    def test_follow(self):
        def fetch(src,q):return [('Test',[entry(q,2025,'','evidence','')],None)]
        r=list(investigate('abc',[],None,'query',['PubMed'],'Compare Both','gemini-3.5-flash-lite',True,Mock,fetch,depth='Deep'))[-1]
        self.assertEqual(r['calls'],11)
        self.assertIn('First challenge',r['reviews'])
        self.assertEqual(len(r['papers']),2)
    def test_no_inputs(self):
        with self.assertRaises(ValueError):
            list(investigate('',[],None,'',[],'Tools only','',False))
    def test_interface(self):
        self.assertTrue(build().blocks)

class DepthTests(unittest.TestCase):
    def test_presets(self):
        class Meter(Mock):
            def __call__(self,role,data):
                result=super().__call__(role,data)
                self.last_input=20
                self.last_output=7
                self.last_thinking=3
                result.query='round '+str(self.calls)
                return result
        def fetch(src,q):
            return [('Test',[entry(q+str(i),2025,'','excerpt','') for i in range(40)],None)]
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'tiny.csv'
            file.write_text('col\n1\n2\n')
            for depth,papers,calls,rounds,budget in [('Quick',5,5,0,.03),('Standard',15,15,1,.12),('Deep',30,25,2,.30)]:
                for mode in MODES:
                    r=list(investigate('question',[],file,'query',['Crossref'],mode,'gemini-3.5-flash-lite',True,Meter,fetch,depth))[-1]
                    self.assertEqual(len(r['papers']),papers)
                    self.assertLessEqual(r['calls'],calls)
                    self.assertEqual(r['rounds'],rounds if 'Chair' in r['roles'] else 0)
                    self.assertAlmostEqual(r['estimated_usd'],r['calls']*.000031)
                    self.assertAlmostEqual(r['remaining_usd'],budget-r['estimated_usd'])
                    if mode=='Compare Both':
                        self.assertGreaterEqual(r['calls'],4 if depth=='Quick' else 7)
                        self.assertTrue({'Chair','General'}<=r['reviews'].keys())
                    self.assertFalse(r['partial'])
    def test_cost_stop(self):
        class High(Mock):
            def __call__(self,role,data):
                answer=super().__call__(role,data)
                self.last_input=100
                self.last_output=3900
                self.tokens+=3970
                return answer
        r=list(investigate('idea',[],None,'',[],'Compare Both','gemini-3.5-flash-lite',False,High,depth='Quick'))[-1]
        self.assertTrue(r['partial'])
        self.assertEqual(r['calls'],3)
        self.assertNotIn('General',r['reviews'])
    def test_custom_model(self):
        with self.assertRaisesRegex(ValueError,'rates'):
            list(investigate('idea',[],None,'',[],'Single Agent','other',False,Mock))

class Diagnostics(unittest.TestCase):
    def test_api_failures(self):
        from studio import diagnostic
        for status in [400,401,403,404,429,500,503,504]:
            exc=RuntimeError('private-value')
            exc.code=status
            self.assertIn(str(status),diagnostic(exc))
            self.assertNotIn('private-value',diagnostic(exc))
    def test_review_stops_safely(self):
        from unittest.mock import patch
        from studio import launch_review
        exc=RuntimeError('private-value')
        exc.code=429
        with patch('studio.Gemini.__init__',return_value=None),patch('studio.Gemini.__call__',side_effect=exc):
            from studio import Gemini
            with patch.object(Gemini,'tokens',0,create=True):
                out=list(launch_review('example',[],None,'',[],'Single Agent','gemini-3.5-flash-lite',False,True,'Quick',0,0))[-1]
        self.assertIn('429',out[0])
        self.assertIn('Single Agent',out[3])
        self.assertNotIn('private-value',str(out))
        self.assertTrue(out[-1])

class Reports(unittest.TestCase):
    def test_pdf_and_evaluator(self):
        import reporting
        from studio import investigate, display
        class Judge(Mock):
            def __call__(self,role,data):
                if role=='Evaluator':
                    assert set(data['committee'])=={'A','B'}
                x=super().__call__(role,data)
                x.summary='Pilot study & <comparison> '+('Brier score' if role=='General' else 'OULAD')
                return x
        for depth,expected in [('Quick',5),('Standard',10)]:
            r=list(investigate('Evaluate novelty and dataset','',None,'',[],'Compare Both','gemini-3.5-flash-lite',False,Judge,depth=depth,advanced=True))[-1]
            self.assertEqual(r['calls'],expected)
            self.assertIn('Evaluator',r['reviews'])
            files=display(r)[-1]
            self.assertEqual(r['comparison']['markers']['Brier score'][1],'—')
            self.assertEqual(len(reporting.preview(files,'Executive')),1)
            for path in files[:3]:
                with pymupdf.open(path) as doc:
                    self.assertLessEqual(len(doc),5 if 'Scientific' in str(path) else 2)
                    body=' '.join(p.get_text() for p in doc)
                    self.assertIn('RESEARCHCOUNCIL',body)
                    self.assertNotIn('dropout',body)
    def test_unpaired(self):
        from reporting import analyze
        self.assertFalse(analyze(dict(reviews={},usage={}))['paired'])
