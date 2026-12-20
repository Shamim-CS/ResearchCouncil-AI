import tempfile, unittest
from pathlib import Path
import pandas as pd
import pymupdf
from council import Review, Finding, pipeline, report
from evidence import audit, extract, entry

class Tests(unittest.TestCase):
    def test_committee(self):
        calls=[]
        def ai(role,d):
            calls.append(role)
            if role=='General':
                self.assertFalse(d['committee'])
            return Review(summary=role,findings=[Finding(observation='check',action='audit',sources=[i]) for i in ['S1','S99']],query='replication')
        def fetch(s,q):
            return [('a',[entry('study',2020,'10.1234/a','excerpt','')]*2,None),('b',[],'429')]
        r=list(pipeline('topic','review',['a'],[],{},'Compare',ai,True,fetch))[-1]
        self.assertEqual(len(calls),9)
        self.assertEqual(len(r['papers']),1)
        self.assertNotIn('S99',report(r))
        self.assertIn('429',report(r))
        self.assertIn('Chair',r['reviews'])

    def test_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            t=Path(folder)
            d=pymupdf.open()
            d.new_page().insert_text((50,50),'Peer learning')
            d.save(t/'sample.pdf')
            self.assertEqual(extract([t/'sample.pdf']),[('D1p1','Peer learning')])
            df=pd.DataFrame({'x':[1,2,3,3],'y':[3,4,5,5]})
            df.to_csv(t/'sample.csv',index=False)
            df.to_excel(t/'sample.xlsx',index=False)
            self.assertEqual(audit(t/'sample.csv'),audit(t/'sample.xlsx'))
            self.assertEqual(audit(t/'sample.csv')['duplicates'],1)

    def test_no_calls(self):
        r=list(pipeline('test','',[],[],{},'Tools only',None,False))[-1]
        self.assertEqual(r['calls'],0)

if __name__=='__main__':
    unittest.main()
