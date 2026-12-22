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
        for scope in ['Council only','Both systems','Off']:
            r=list(investigate(text,[],path,'',[],'Compare Both','gemini-3.5-flash-lite',False,
                               Client,depth='Deep',advanced=True,scope=scope))[-1]
            self.assertEqual('CHECKS' in seen['General']['evidence'],scope=='Both systems')
            self.assertEqual('CHECKS' in seen['Chair']['evidence'],scope!='Off')
            self.assertEqual(r['scores']['Rigor'],[2,4])
            out=display(r)
            self.assertIn('Rigor',out[4])
            with pymupdf.open(out[-1][0]) as pdf:
                self.assertIn('Rigor',pdf[0].get_text())
            html,key=blind(r)
            self.assertIn('Answer A',html)
            self.assertIn('Council',reveal('B',key))

    def test_arxiv(self):
        xml=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Example</title><published>2026</published><id>https://arxiv.org/abs/1234.56789</id></entry></feed>'
        with patch('evidence.get',return_value=xml):
            self.assertEqual(list(search('arXiv','education'))[0]['title'],'Example')
