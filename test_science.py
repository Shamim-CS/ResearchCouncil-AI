import unittest, json, tempfile, base64
from types import SimpleNamespace
from pathlib import Path
import pandas as pd
import pymupdf
import science, bridge
from council import Gemini,FinalReview,Audit,ToolReview,DetailedAssessment,Scores

def fixture():
    rows=[]
    for test in [False,True]:
        for group in range(2):
            for i in range(500 if test else 1000):
                device=i%50+group*50
                rows.append(dict(subject_id=device+100*(test and device>=8),split='test' if test else 'train',
                    actual=int(i<(20 if test else 200)),predicted=int(i<[16,4][group] or 20<=i<25),
                    group=group,hours_from_cutoff=int(test and 30<=i<45),packets=i+1,duration=i*4+1))
    return pd.DataFrame(rows)

class Simulated:
    def generate_content(self,model,contents,config):
        data=json.loads(contents)
        schema=config['response_schema']
        f=dict(observation='Investigate the timing of uploaded records.',action='Check collection times before training.',sources=['DATA'])
        x=dict(summary='Review',findings=[f],query='')
        if schema.__name__=='Decision':
            x=dict(requests=[] if data['observations'] else [dict(tool='sources',argument='',purpose='Inspect source coverage')])
        if schema is ToolReview:x['charts']=[k for k in ('confusion','performance') if k in data['chart_tools']]
        if issubclass(schema,FinalReview):
            x={k:dict(f,observation=k+' requires a device-disjoint evaluation.',chart='') for k in FinalReview.model_fields}
            x['meta']=dict(title='Cross-site transfer on unseen devices',recommendation='Major revision',studies=[],workflow=['Split devices','Fit on training','Freeze','Evaluate'])
            x['meta'].update(novelty_matrix=[],experimental_design=[],priorities=[])
            x['summary']='Use a held-out site.' if 'draft' in data else 'Draft'
            x['statistics'].update(chart='confusion',observation='Recall was 50%. Half the attacks were missed.',sources=['STAT1'])
            x['weaknesses'].update(chart='recall',observation='Recall varies across groups.',sources=['STAT1'])
            x['dataset'].update(chart='shift',sources=['STAT1'])
            x['methodology'].update(chart='performance',sources=['STAT1'])
        if issubclass(schema,Audit):
            assert 'committee' not in data
            x=dict(revise=True,corrections=['Test a held-out site.'],reviewers=[])
        if schema is DetailedAssessment:
            assert all(a['summary']=='Use a held-out site.' for a in data['committee'].values())
            x['A']=x['B']={k:4 for k in Scores.model_fields}
            x.update(reasons=['Similar']*8,contrasts=[])
        return SimpleNamespace(text=json.dumps(x),candidates=[SimpleNamespace(finish_reason=None)],usage_metadata=SimpleNamespace(prompt_token_count=200,total_token_count=800,candidates_token_count=600))
class Fake(Gemini):
    def __init__(self,model):
        self.model=model
        self.client=SimpleNamespace(models=Simulated())
        self.calls=self.tokens=0

def sample():
    settings=dict(text='Audit this synthetic transfer study for leakage',query='',providers=[],mode='compare',model='gemini-3.5-flash-lite',follow=False,depth='deep',judge=True,scope='Both systems')
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'test.csv'
        fixture().to_csv(path,index=False)
        return ''.join(bridge.stream(settings,[],str(path),factory=Fake))

class ScienceTests(unittest.TestCase):
    def test_numbers(self):
        s=science.metrics(fixture())
        self.assertEqual(s['percent'],{'Accuracy':97,'Majority baseline':96,'Precision':66.67,'Recall':50,'Specificity':98.96,'F1':57.14,'Balanced accuracy':74.48})
        self.assertEqual(s['test minus train pp'],-16)
        self.assertEqual(s['advantage_pp'],1)
        s=science.metrics(pd.DataFrame({'actual':[0,0],'predicted':[0,0]}))
        self.assertIsNone(s['percent']['Recall'])
        self.assertIsNone(s['percent']['Balanced accuracy'])
    def test_audited_pair(self):
        response=json.loads(sample().splitlines()[-1])
        self.assertIn('final',response,response.get('error'))
        r=response['final']
        self.assertEqual(r['calls'],36)
        self.assertEqual(r['ledger'][-1]['role'],'Evaluator')
        self.assertEqual(len(r['plots']),10)
        self.assertTrue(all(r['plots'].values()))
        self.assertIn('30 of 3000',r['checks']['Timing audit'])
        self.assertIn('8 shared',r['checks']['Split audit'])
        for key in ('General','Chair'):
            self.assertEqual(r['audits'][key]['status'],'Provisional')
            self.assertEqual(r['audits'][key]['revisions'],3)
        for name in ['Council.pdf','Single Agent.pdf']:
            with pymupdf.open(stream=base64.b64decode(response['downloads'][name]),filetype='pdf') as pdf:
                self.assertGreater(len(pdf),1)
                self.assertIn('Majority baseline',pdf[0].get_text())
                self.assertIn('Confusion matrix',''.join(page.get_text() for page in pdf))
