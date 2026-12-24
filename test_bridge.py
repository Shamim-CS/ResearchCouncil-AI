import unittest
import json
from bridge import stream
from live import example
from test_studio import Mock


class InterfaceTests(unittest.TestCase):
    def test_stream(self):
        question,path=example()
        settings=dict(text=question,query='',providers=[],mode='tools',model='gemini-3.5-flash-lite',
                      follow=False,depth='deep',judge=True,scope='Council only')
        for mode in ('tools','compare','single','multi'):
            settings['mode']=mode
            rows=[json.loads(x) for x in stream(settings,[],path,factory=Mock)]
            self.assertEqual(rows[0]['calls'],0)
            self.assertIn('Executive.pdf',rows[-1]['downloads'])
            if mode=='tools':
                self.assertEqual(rows[-1]['final']['calls'],0)
                self.assertIn('Recall gap',rows[-1]['final']['checks'])
            if mode=='compare':
                self.assertTrue(any(r.get('active')=='Evaluator' for r in rows))

    def test_error(self):
        settings=dict(text='',query='',providers=[],mode='tools',model='',follow=False,
                      depth='deep',judge=False,scope='Off')
        self.assertIn('error',json.loads(next(stream(settings,[],None))))

class ReaderTests(unittest.TestCase):
    def test_page(self):
        import pymupdf
        from bridge import render_page
        from fastapi import HTTPException
        with pymupdf.open() as doc:
            doc.new_page()
            doc.new_page().insert_text((80,80),'Second page')
            data=doc.tobytes()
        r=render_page(data,2)
        self.assertEqual(r.headers['x-page-count'],'2')
        self.assertTrue(r.body.startswith(b'\x89PNG'))
        for invalid in (0,3):
            with self.assertRaises(HTTPException):render_page(data,invalid)
        with self.assertRaises(HTTPException):render_page(b'bad',1)

    def test_exclusions_and_mapping(self):
        from council import Scores, Contrast, DetailedAssessment
        from studio import investigate
        class Judge(Mock):
            def __call__(self,role,data):
                r=super().__call__(role,data)
                if role!='Evaluator':return r
                pair={letter:Scores(**{k:-1 if k=='grounding' else
                    3 if k!='correctness' else 5 if answer['summary']=='Chair' else 0
                    for k in Scores.model_fields}) for letter,answer in data['committee'].items()}
                return DetailedAssessment(**r.model_dump(),**pair,reasons=['test']*8,
                    contrasts=[Contrast(topic='test',kind='finding',a_depth=2,b_depth=1,
                    a_excerpt='invented',b_excerpt='invented',explanation='test')])
        r=list(investigate('Study',[],None,'',[],'Compare Both','gemini-3.5-flash-lite',False,Judge,advanced=True))[-1]
        self.assertNotIn('Grounding',r['scores'])
        self.assertNotIn('totals',r)
        self.assertIn('inconclusive',r)
        self.assertIsNone(r['contrasts'][0]['Chair']['depth'])
        self.assertFalse(r['contrasts'][0]['Chair']['quote'])
