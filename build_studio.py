"""Rebuild the portable notebook from the checked-in source files."""
from pathlib import Path
import json,base64,zlib,textwrap

cells=[]
def cell(src,md=False):
    cells.append(dict(cell_type='markdown' if md else 'code',metadata={},source=src.splitlines(True),
                      **({} if md else dict(outputs=[],execution_count=None))))

cell("""# ResearchCouncil AI — Studio
Run all in a fresh CPU runtime. Use **GEMINI_API_KEY** in Colab Secrets for model reviews. Tools only works without a key. Keep private materials out of shared sessions. Use only authorized, nonsensitive files. Running the app creates a password-protected public tunnel. Do not save outputs with passwords.

## 1 · Prepare the runtime
Each run gets a temporary directory. The source is included so this private project needs no GitHub token at runtime.""",True)
cell("""import os,sys,tempfile
os.chdir(tempfile.mkdtemp(prefix='studio-'))
sys.path.insert(0,os.getcwd())
os.environ['GRADIO_ANALYTICS_ENABLED']='False'""")
for f in ['requirements.txt','research.py','toolbox.py','evidence.py','council.py','reporting.py','figures.py','science.py','live.py','studio.py','bridge.py','publication.py','test_publication.py','trio_review.py','test_trio.py','test_council.py','test_studio.py','test_live.py','test_bridge.py','test_science.py','test_research.py','test_tools.py']:
    if f=='evidence.py':
        cell('%pip -q install -r requirements.txt')
        cell('## 2 · Collect evidence\nRead extract and audit to see how Python computes facts without asking the model to guess.',True)
    if f=='council.py':cell('## 3 · Define the roles\nROLES separates the instructions. Gemini returns structured observations, evidence IDs and actions.',True)
    if f=='studio.py':cell('## 4 · Coordinate an investigation\nThe investigate generator emits progress after each action. The independent reviewer receives no council conclusions.',True)
    if f=='test_council.py':cell('## 5 · Offline checks\nThese tests use real document and table tools with a mock model.',True)
    cell('%%writefile '+f+'\n'+Path(f).read_text())
cell('## 6 · Prepare the live interface and optional offline example\nLive.html powers the interactive workspace. Simulation.html remains a separate fictional demonstration.',True)
for name in ['Live.html','Simulation.html']:
    payload=base64.b64encode(zlib.compress(Path(name).read_bytes(),9)).decode()
    cell("from pathlib import Path\nimport zlib,base64\nPath("+repr(name)+").write_bytes(zlib.decompress(base64.b64decode('''\n"+'\n'.join(textwrap.wrap(payload,100))+"\n''')))")
cell("""import subprocess
subprocess.run([sys.executable,'-m','unittest','-q'],check=True)
from google.colab import userdata
try:
    os.environ['GEMINI_API_KEY']=userdata.get('GEMINI_API_KEY').strip()
except Exception as exc:
    os.environ.pop('GEMINI_API_KEY',None)
    print('Colab secret unavailable.',type(exc).__name__,'Enable notebook access for GEMINI_API_KEY or select Tools only.')
Path('attendance.csv').write_text('week,attendance,quiz\\n1,80,6\\n2,70,5\\n3,95,8\\n4,90,\\n')
from google.colab import files
# Optional sample download
# files.download('attendance.csv')""")
cell("## 7 · Open the live V10.1 workspace\nSign in at the share link with the temporary credentials. Use **Try a dataset · no key** and check the sharing notice to test locally. For comparison, load the readmission example, choose Compare All Three and Standard, check providers and Gemini settings, then start. Playback controls affect the visualization only. Use PDFs in the top bar to read papers and reports without downloading. Open Research outputs for named reports and embedded figures. All three reviews require 5,000 narrative words each. Page counts adapt to the content. Check the increased Quick cost targets before starting. For a blind comparison, open Blind review before playback ends and vote before reading the named reports.",True)
cell("""import secrets,bridge
password=secrets.token_urlsafe(18)
print('Username: researcher   Temporary password:',password)
demo=bridge.launch(password)""")
cell('After use, run demo.close() and disconnect the runtime. Delete outputs before sharing.',True)
Path('Studio.ipynb').write_text(json.dumps(dict(nbformat=4,nbformat_minor=4,metadata={'kernelspec':dict(name='python3',language='python',display_name='Python 3')},cells=cells),indent=1)+'\n')
