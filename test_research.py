import unittest,tempfile
from pathlib import Path
import pymupdf
import research,studio,reporting
from test_studio import Mock
from council import FinalAnswer,ReportSection,ReportMeta,Audit

PILOT="""The pilot scored only 0.48 to 0.53 macro F1.
This raised recent Logical Impact from 0.48 to 0.90 and recent Mitigation from 0.53 to 0.85.
On older Logical Impact CVEs, the paper's prompt is still ahead (0.87 vs 0.79)."""
class Client(Mock):
    def __call__(self,role,data):
        result=super().__call__(role,data)
        if data.get('plan_search'):result.query='automated document classification'
        if role=='Auditor':return Audit(revise=False,corrections=[])
        if role in ('General','Chair'):
            return FinalAnswer(summary='Validation needed.',query='',meta=ReportMeta(title='Label evaluation',recommendation='Proceed',studies=[],workflow=[]),
                findings=[ReportSection(observation='Reported decline on older examples.' if i==4 else 'Review section '+str(i),sources=['PILOT'] if i==4 else [],action='Check predictions.',chart='') for i in range(8)])
        return result
def run(text=PILOT,files=(),**kw):
    settings=dict(text=text,pdfs=files,dataset=None,query='',providers=[],mode='Compare Both',model='gemini-3.5-flash-lite',follow=False,advanced=True,scope='Both systems',factory=Client)
    return list(studio.investigate(**dict(settings,**kw)))[-1]

class TestResearch(unittest.TestCase):
    def test_pairs(self):
        rows=research.pairs(PILOT,[])
        self.assertEqual([v['delta'] for v in rows],[.42,.32,-.08])
        self.assertEqual(research.pairs('F1 ranges from 0.3 to 0.8. No results yet.',[]),[])
        self.assertEqual(research.pairs('We propose an evaluation.',[]),[])
    def test_pair_outputs(self):
        for depth in ['Quick','Standard','Deep']:
            r=run(depth=depth)
            self.assertEqual(r['ledger'][-1]['role'],'Evaluator')
            for key in ['Chair','General']:
                self.assertTrue(r['plots'][key+'-reported'])
                self.assertEqual(r['audits'][key]['status'],'Provisional')
                self.assertNotEqual(r['reviews'][key]['meta']['recommendation'],'Proceed')
                with tempfile.TemporaryDirectory() as d:
                    path=Path(d)/'out.pdf'
                    reporting.final_pdf(r,key,path)
                    with pymupdf.open(path) as doc:
                        expected={'Quick':6,'Standard':8,'Deep':10}[depth]
                        self.assertEqual(len(doc),expected)
                        for number,page in enumerate(doc,1):
                            spans=[s for block in page.get_text('dict',flags=0)['blocks'] for line in block.get('lines',[]) for s in line['spans']]
                            self.assertTrue(any(s['text']==f'{number} / {expected}' and s['size']>=18 for s in spans))
                            self.assertTrue(all(page.rect.contains(s['bbox']) for s in spans))
                            self.assertGreater(len(page.get_text().strip()),145)
                        body=''.join(p.get_text() for p in doc)
                        for term in ('-0.08','+0.42','+0.32','Improved proposal','Reported F1'):self.assertIn(term,body)
    def test_document(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'input.pdf'
            with pymupdf.open() as doc:
                doc.new_page().insert_textbox((24,24,540,530),PILOT)
                doc.save(path)
            r=run('',[path],depth='Quick',scope='Off')
            self.assertEqual(r['evidence']['PILOT'][2]['source'],'D1p1')
            self.assertFalse(r['plots'])
    def test_search_permission(self):
        calls=[]
        def fetch(providers,q):
            calls.append(q)
            return [('arXiv',[],'unavailable')]
        with self.assertRaises(ValueError):run(providers=['arXiv'],fetch=fetch)
        run(fetch=fetch,follow=True,depth='Quick')
        self.assertFalse(calls)
        r=run(providers=['arXiv'],follow=True,fetch=fetch,depth='Quick')
        self.assertEqual(calls,['automated document classification'])
        self.assertEqual(r['calls'],6)
        self.assertIn('Evaluator',r['reviews'])
        self.assertFalse(research.public('person@example.com'))
    def test_topic_and_evidence(self):
        self.assertFalse(research.relevant(dict(title='Neural network regularization',excerpt='Training loss'),'student dropout prediction'))
        self.assertTrue(research.flags(dict(summary='F1 was 0.99',findings=[]),{'PILOT':research.pairs(PILOT,[])}))
        self.assertFalse(research.pairs('F1 raised performance from 0.8 to 0.3.',[]))
    def test_unavailable_judge(self):
        class Failed(Client):
            def __call__(self,role,data):
                if role=='Evaluator':raise ValueError('unavailable')
                return super().__call__(role,data)
        r=run(factory=Failed,depth='Quick')
        self.assertTrue({'General','Chair'}<=r['reviews'].keys())
        self.assertNotIn('scores',r)
        self.assertNotIn('judge_map',r)
    def test_reinvestigate(self):
        class Review(Client):
            def __call__(self,role,data):
                result=super().__call__(role,data)
                if role=='Auditor' and not data['draft']['summary'].endswith('Again'):
                    return Audit(revise=True,corrections=['Check pilot decline.'])
                if 'draft' in data and role in ('General','Chair'):result.summary+=' Again'
                return result
        r=run(factory=Review,depth='Deep')
        self.assertTrue(any('Follow-up' in item['group'] for item in r['ledger']))
        self.assertEqual(r['ledger'][-1]['role'],'Evaluator')
        for k in ('General','Chair'):self.assertEqual(r['audits'][k]['revisions'],1)
