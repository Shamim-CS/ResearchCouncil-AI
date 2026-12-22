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
for f in ['requirements.txt','evidence.py','council.py','reporting.py','live.py','studio.py','test_council.py','test_studio.py','test_live.py']:
    if f=='evidence.py':
        cell('%pip -q install -r requirements.txt')
        cell('## 2 · Collect evidence\nRead extract and audit to see how Python computes facts without asking the model to guess.',True)
    if f=='council.py':cell('## 3 · Define the roles\nROLES separates the instructions. Gemini returns structured observations, evidence IDs and actions.',True)
    if f=='studio.py':cell('## 4 · Coordinate an investigation\nThe investigate generator emits progress after each action. The independent reviewer receives no council conclusions.',True)
    if f=='test_council.py':cell('## 5 · Offline checks\nThese tests use real document and table tools with a mock model.',True)
    cell('%%writefile '+f+'\n'+Path(f).read_text())
cell('## 6 · Package the optional offline simulation\nThe compressed HTML is written to disk for download only. The examples are fictional.',True)
payload=base64.b64encode(zlib.compress(Path('Simulation.html').read_bytes(),9)).decode()
cell("from pathlib import Path\nimport zlib,base64\nPath('Simulation.html').write_bytes(zlib.decompress(base64.b64decode('''\n"+'\n'.join(textwrap.wrap(payload,100))+"\n''')))")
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
cell('## 7 · Launch\nOpen the share link. For Gemini troubleshooting expand Connection check. Its optional test uses one small model call. Choose Quick (5 papers, 4 calls, no feedback, USD 0.03 target), Standard (10, 7, 1, USD 0.08) or Deep (25, 12, 2, USD 0.20). Targets are estimates per submission. For a local smoke test, load the fictional dataset in Tools only and leave search indexes empty. For a public literature search, choose Tools only, select Crossref and enter public search terms such as “formative feedback”. For comparison choose Compare Both. Open Report to preview or download three local PDFs. Optional AI comparison uses one spare call in Compare Both. Open How it works to inspect the code.',True)
cell("""import secrets,studio
password=secrets.token_urlsafe(18)
print('Username: researcher   Temporary password:', password)
demo=studio.build()
demo.queue().launch(share=True,inline=False,auth=('researcher',password),show_api=False,prevent_thread_lock=True)""")
cell('After use, run demo.close() and disconnect the runtime. Delete outputs before sharing.',True)
Path('Studio.ipynb').write_text(json.dumps(dict(nbformat=4,nbformat_minor=4,metadata={'kernelspec':dict(name='python3',language='python',display_name='Python 3')},cells=cells),indent=1)+'\n')
