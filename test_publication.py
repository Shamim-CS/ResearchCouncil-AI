from pathlib import Path
import tempfile,unittest,pymupdf
from publication import DESIGN,prepare,final_pdf,Assessment

class PublicationTests(unittest.TestCase):
    def test_publication(self):
        self.assertIn('priorities',str(Assessment.model_json_schema()))
        evidence={f'S{i}':{'excerpt':'Study methods'} for i in range(6)}
        evidence['S6']={'excerpt':'METADATA ONLY'}
        studies=[dict(source=k,comparison='Contrast',method='Trial',data='Survey',limitation='Limited') for k in ['S6','S0','S0','invalid','S1','S2','S3','S4','S5']]
        meta=dict(studies=studies,novelty_matrix=[dict(claim='Claim',source='S6',gap='Uncertain',test='Compare')],
                  experimental_design=[dict(component=k,specification='Protocol',rationale='Reduce bias') for k in DESIGN],
                  priorities=[dict(action='Replicate',justification='Check confounding',verification='Independent sample') for _ in range(3)])
        a=dict(summary='Summary',meta=meta,findings=[dict(section='Section '+str(i),observation=('Scientific review. '*325)+f'ENDMARK{i}',action='Investigate.',sources=[]) for i in range(8)])
        prepare(a,evidence)
        self.assertEqual(len(meta['studies']),5)
        self.assertEqual(meta['novelty_matrix'][0]['source'],'')
        self.assertEqual(a['publication']['issues'],[])
        self.assertGreater(a['publication']['words'],5000)
        r=dict(depth='Quick',papers=[],reviews=dict(General=a))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'paper.pdf'
            final_pdf(r,'General',p)
            with pymupdf.open(p) as doc:
                text=' '.join(page.get_text() for page in doc)
                self.assertEqual(' '.join(text.split()).count('Scientific review.'),2600)
                for item in ['ENDMARK7','Comparative literature matrix','Novelty justification matrix','Experimental design','Prioritized recommendations',f'{len(doc)} / {len(doc)}']:
                    self.assertIn(item,text)
                self.assertGreater(len(doc),10)
                for page in doc:
                    for b in page.get_text('blocks'):self.assertTrue(page.rect.contains(b[:4]))
    def test_word_count(self):
        a=dict(summary='word '*4999,findings=[],meta={'title':'word '*100})
        prepare(a,{})
        self.assertEqual(a['publication']['words'],4999)
        self.assertEqual(a['publication']['status'],'Incomplete draft')
