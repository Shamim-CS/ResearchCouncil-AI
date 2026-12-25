import base64,json,unittest,pymupdf
import bridge,trio_review as tr
from test_research import Client,PILOT

class Sim(Client):
    def __call__(self,role,data):
        if role=='Evaluator':
            self.calls+=1
            self.tokens+=80
            assert set(data)=={'three_way','answers','criteria','proposal'}
            return tr.Verdict(ratings=[tr.Rating(criterion=k,A=8,B=8,C=8,reason='Similar evidence') for k in tr.WEIGHTS],contrasts=[tr.Contrast(topic='Test',A='fabricated',B='Validation needed.',C='Validation needed.')])
        if data.get('direct'):
            assert not data['committee'] and set(data['evidence'])=={'PROPOSAL'}
        return super().__call__(role,data)

def sample(**kw):
    s=dict(text=PILOT,mode='all',depth='standard',scope='Both systems',model='gemini-3.5-flash-lite',query='',providers=[],follow=False,judge=True)
    return ''.join(bridge.stream(dict(s,**kw),[],None,factory=Sim))

class TestTrio(unittest.TestCase):
    def test_depth(self):
        for d,cap in [('quick',10),('standard',25),('deep',45)]:
            data=json.loads(sample(depth=d).splitlines()[-1])
            r=data['final']
            self.assertEqual(r['triple']['winner'],'Tie')
            self.assertNotIn('fabricated',str(r['triple']))
            self.assertEqual(r['usage']['Traditional LLM']['calls'],1)
            self.assertLessEqual(r['calls'],cap)
            self.assertEqual(r['calls'],sum(v['calls'] for v in r['usage'].values()))
            for name in tr.LABELS[:3]:
                with pymupdf.open(stream=base64.b64decode(data['downloads'][name+'.pdf']),filetype='pdf') as doc:
                    self.assertIn('Incomplete draft',doc[0].get_text())
    def test_no_judge(self):
        r=json.loads(sample(judge=False).splitlines()[-1])['final']
        self.assertIsNone(r['triple']['totals'])
    def test_direct(self):
        r=json.loads(sample(mode='plain').splitlines()[-1])['final']
        self.assertEqual(list(r['reviews']),['Traditional'])
        self.assertEqual(r['calls'],1)
    def test_three_way_schema_and_isolation(self):
        from test_science import Fake,Simulated,fixture
        from types import SimpleNamespace
        from evidence import entry
        import tempfile
        from pathlib import Path
        searches=[]
        def fetch(providers,q):
            searches.append(q)
            yield 'Crossref',[entry('Student retention study '+str(len(searches)),2024,'','Student retention analysis','')],False
        class Backend(Simulated):
            def generate_content(self,model,contents,config):
                data=json.loads(contents)
                if data.get('three_way'):
                    assert config['response_schema'] is tr.Verdict
                    assert 'committee' not in contents
                    assert 'Student retention study 1' not in str(data['answers']) or 'Single Agent' not in contents
                    x=dict(ratings=[dict(criterion=k,A=6,B=7,C=8,reason='B improves on A') for k in tr.WEIGHTS],contrasts=[])
                    return SimpleNamespace(text=json.dumps(x),candidates=[SimpleNamespace(finish_reason=None)],usage_metadata=SimpleNamespace(prompt_token_count=200,total_token_count=800))
                if data.get('direct'):
                    assert set(data['evidence'])=={'DATA','PROPOSAL'}
                if len(searches)==2:assert 'Student retention study 1' not in contents
                return super().generate_content(model,contents,config)
        class Engine(Fake):
            def __init__(self,model):
                super().__init__(model)
                self.client.models=Backend()
        s=dict(text='Student retention',mode='all',depth='standard',scope='Both systems',model='gemini-3.5-flash-lite',query='student retention',providers=['Crossref'],follow=False,judge=True)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'data.csv'
            fixture().to_csv(file,index=False)
            response=list(bridge.stream(s,[],str(file),factory=Engine,fetch=fetch))
            r=json.loads(response[-1])['final']
        self.assertEqual(len(searches),2)
        self.assertEqual(len(r['triple']['passes']),2)
        self.assertIn('2-S1',r['evidence'])
        self.assertIn('3-S1',r['evidence'])
        self.assertTrue(r['activity'])
        self.assertLessEqual(r['calls'],25)
    def test_missing_criteria(self):
        rows={k:dict(values=[6,8,9]) for k in list(tr.WEIGHTS)[1:]}
        self.assertIsNone(tr.aggregate([dict(rows=rows)])['totals'])
    def test_mapping(self):
        v=tr.Verdict(ratings=[tr.Rating(criterion=k,A=8,B=4,C=6,reason='B needs more evidence') for k in tr.WEIGHTS],contrasts=[])
        self.assertEqual(tr.aggregate([tr.normalize(v,[2,0,1],[])])['totals'],[40,60,80])
