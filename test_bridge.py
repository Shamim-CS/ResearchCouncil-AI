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
