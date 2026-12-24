import unittest,tempfile
from pathlib import Path
import pandas as pd
import pymupdf
import toolbox,research
from test_research import run,Client,PILOT
from council import Finding
from toolbox import Decision,Action

class Adaptive(Client):
    supports_actions=True
    def __call__(self,role,data):
        if data.get('deciding'):
            self.calls+=1
            self.tokens+=65
            obs=data['observations']
            if len(obs)>1:return Decision(requests=[])
            name='quote' if not obs else 'numbers'
            arg='missing text here' if not obs else ''
            return Decision(requests=[Action(tool=name,argument=arg,purpose='Check quantitative evidence')])
        if role=='General':
            assert not data['committee']
            assert all(v['tool']=='numbers' for k,v in data['evidence'].items() if k.startswith('T'))
        answer=super().__call__(role,data)
        if role=='Chair':
            key=next((k for k in data['evidence'] if k.startswith('T')),None)
            if key:answer.findings[4].sources.append(key)
        return answer

class ToolTests(unittest.TestCase):
    def test_recovery(self):
        r=run(factory=Adaptive,depth='Deep')
        events=r['activity']
        self.assertIn('Insufficient',events[0]['status'])
        self.assertTrue(events[1]['cited'])
        self.assertEqual(events[1]['tool'],'numbers')
        self.assertEqual(r['ledger'][-1]['role'],'Evaluator')
        self.assertEqual(r['calls'],sum(g['calls'] for g in r['usage'].values()))
        self.assertEqual(r['calls'],sum(g['calls'] for g in r['full_usage'].values())+1)
        self.assertLessEqual(r['calls'],45)
    def test_limits(self):
        for d,cap in [('Quick',2),('Standard',5),('Deep',10)]:
            r=run(factory=Adaptive,depth=d)
            self.assertLessEqual(r['calls'],r['limits']['calls'])
            self.assertEqual(r['ledger'][-1]['role'],'Evaluator')
            for role in r['roles']:self.assertLessEqual(sum(x['role']==role for x in r['activity']),cap)
        self.assertFalse(run(factory=Adaptive,scope='Off')['activity'])
        self.assertNotIn('search',toolbox.catalog('Deep',None,[],False))
    def test_reject(self):
        class Bad(Adaptive):
            def __call__(self,role,data):
                if data.get('deciding'):
                    self.calls+=1
                    return Decision(requests=[Action(tool='search',argument='private',purpose='test')])
                return super().__call__(role,data)
        r=run(factory=Bad,depth='Standard',fetch=lambda *x:self.fail('unauthorized search'))
        self.assertTrue(all('Rejected' in x['status'] for x in r['activity']))
    def test_numbers(self):
        self.assertEqual(research.pairs('F1 was measured. The threshold increased from 0.2 to 0.8.',[]),[])
        self.assertEqual([x['delta'] for x in research.pairs('F1 rose from 0.48 to 0.90 but fell from 0.87 to 0.79.',[])],[.42,-.08])
        self.assertFalse(research.relevant(dict(title='Neural dropout layers',excerpt='Regularization'),'university student dropout prediction'))
    def test_calculations(self):
        df=pd.DataFrame({'a':[1,2,4,8],'b':[2,3,4,5]})
        for name in toolbox.DATA:
            value=toolbox.compute(name,'1,2' if name in ('paired','correlate','effect') else '1',df)
            self.assertTrue(value)
        self.assertAlmostEqual(toolbox.compute('paired','1,2',df)['mean'],.25)
        with self.assertRaises(ValueError):toolbox.compute('paired','1,1',df)
    def test_paper(self):
        class Paper(Client):
            def __call__(self,role,data):
                a=super().__call__(role,data)
                if role in ('General','Chair'):
                    a.findings[0].observation='Study used a baseline.'
                    a.findings[0].sources=['[d1p1]']
                return a
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'study.pdf'
            with pymupdf.open() as doc:
                doc.new_page().insert_text((42,42),'Study used a baseline.')
                doc.save(path)
            r=run(files=[path],factory=Paper,depth='Quick')
            self.assertEqual(r['reviews']['Chair']['findings'][0]['sources'],['D1p1'])
    def test_zero_findings(self):
        class Repair(Adaptive):
            def __call__(self,role,data):
                a=super().__call__(role,data)
                if role=='Literature' and not data.get('deciding'):
                    a.findings=[Finding(observation='Evidence',action='check',sources=['PILOT' if 'repair' in data else 'MISSING'])]
                return a
        r=run(factory=Repair,depth='Deep')
        self.assertEqual(r['contributions']['Literature'],dict(accepted=1,rejected=1,attempts=2))
