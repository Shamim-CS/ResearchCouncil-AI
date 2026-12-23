import unittest
from unittest.mock import patch
import pandas as pd
import pymupdf
from live import checks, example, blind, reveal
from studio import investigate, display
from council import Assessment, Scores
from test_studio import Mock
from evidence import search


class LiveTests(unittest.TestCase):
    def test_local(self):
        text,path=example()
        r=list(investigate(text,[],path,'',[],'Tools only','',False))[-1]
        self.assertEqual(r['calls'],0)
        self.assertIn('1 of 6',r['checks']['Timing audit'])
        self.assertIn('1 shared',r['checks']['Split audit'])
        self.assertIn('50.0 percentage',r['checks']['Recall gap'])
        self.assertEqual(len(display(r)[-1]),5)

    def test_undefined(self):
        d=pd.DataFrame(dict(group=['X','Y'],actual=[0,0],predicted=[0,1],split=['test']*2))
        self.assertIn('undefined',dict(checks(d))['Recall gap'])

    def test_judge(self):
        text,path=example()
        seen={}
        class Client(Mock):
            def __call__(self,role,packet):
                seen[role]=packet
                r=super().__call__(role,packet)
                if role=='Evaluator':
                    grades={k:Scores(**{key:4 if v['summary']=='Chair' else 2 for key in Scores.model_fields})
                            for k,v in packet['committee'].items()}
                    return Assessment(**r.model_dump(),**grades)
                return r
        for depth in ['Quick','Standard','Deep']:
          for scope in ['Council only','Both systems','Off']:
            r=list(investigate(text,[],path,'public',['arXiv'],'Compare Both','gemini-3.5-flash-lite',True,
                               Client,depth=depth,advanced=True,scope=scope,fetch=lambda s,q: []))[-1]
            self.assertLessEqual(r['calls'],r['limits']['calls'])
            self.assertEqual(r['ledger'][-1]['role'],'Evaluator')
            self.assertEqual('CHECKS' in seen['General']['evidence'],scope=='Both systems')
            self.assertEqual('CHECKS' in seen['Chair']['evidence'],scope!='Off')
            self.assertEqual(r['scores']['Rigor'],[2,4])
            out=display(r)
            self.assertIn('Rigor',out[4])
            with pymupdf.open(out[-1][0]) as pdf:
                self.assertIn('WEIGHTED QUALITY',pdf[0].get_text())
            html,key=blind(r)
            self.assertIn('Answer A',html)
            self.assertIn('Council',reveal('B',key))

    def test_arxiv(self):
        xml=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Example</title><published>2026</published><id>https://arxiv.org/abs/1234.56789</id></entry></feed>'
        with patch('evidence.get',return_value=xml):
            self.assertEqual(list(search('arXiv','education'))[0]['title'],'Example')

class ReportLimitTests(unittest.TestCase):
    def test_long_comparison(self):
        import reporting, tempfile
        from pathlib import Path
        pair=dict(topic='Topic '*60,General=dict(quote='word '*200,depth=1),
                  Chair=dict(quote='word '*200,depth=3),explanation='why '*100,kind='finding')
        r=dict(mode='Compare Both',task='question '*100,generated='',totals=[60,80],
               scores={'Rigor':[3,4]},weights={'Rigor':15},reviews={},checks={},events=['Done'],
               estimated_usd=0,calls=2,tokens=2,rounds=0,papers=[],contrasts=[pair]*12)
        with tempfile.TemporaryDirectory() as tmp:
            for kind in reporting.KINDS:
                path=Path(tmp)/(kind+'.pdf')
                reporting.pdf(r,kind,path)
                with pymupdf.open(path) as doc:
                    self.assertEqual(len(doc),5 if kind=='Scientific' else 1)
                    for page in doc:
                        self.assertTrue(page.get_text().strip())
