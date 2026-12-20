import json,zipfile
from pathlib import Path
cells=[]
def cell(s,md=False):
    cells.append(dict(cell_type='markdown' if md else 'code',metadata={},source=s.splitlines(True),**({} if md else dict(outputs=[],execution_count=None))))
cell("""# ResearchCouncil AI
Add **GEMINI_API_KEY** in Colab Secrets. Grant this notebook access and run all in a fresh runtime. No GPU or GitHub token required. Without a key choose **Tools only**. Use public examples only. The password-protected share link uses a Gradio tunnel. Do not share credentials or save outputs. Gemini calls may incur charges.""",True)
cell('import tempfile,os,sys\nos.chdir(tempfile.mkdtemp(prefix="council_"))\nsys.path.insert(0,os.getcwd())')
files=['requirements.txt','evidence.py','council.py','app.py','test_council.py']
for f in files:
    cell('%%writefile '+f+'\n'+Path(f).read_text())
cell('%pip -q install -r requirements.txt')
cell('''import subprocess
subprocess.run([sys.executable,"-m","unittest","-v"],check=True)
from google.colab import userdata
try:
    os.environ['GEMINI_API_KEY']=userdata.get('GEMINI_API_KEY')
except Exception:
    print('Gemini secret unavailable. Choose Tools only or enable the secret and rerun this cell.')''')
cell('''import secrets,app
pwd=secrets.token_urlsafe(16)
print("Temporary login: researcher   Password:",pwd)
demo=app.build()
demo.queue().launch(share=True,inline=False,auth=("researcher",pwd),show_api=False,prevent_thread_lock=True)''')
cell('Choose an example, select Compare, check the consent box and start. Verify each finding against its linked excerpts. For a local-only file audit choose Tools only and deselect every search provider. Close with demo.close() and disconnect the runtime.',True)
name='ResearchCouncil_AI.ipynb'
Path(name).write_text(json.dumps(dict(nbformat=4,nbformat_minor=4,metadata={'kernelspec':dict(name='python3',language='python',display_name='Python 3')},cells=cells),indent=1)+'\n')
with zipfile.ZipFile('ResearchCouncil_AI.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in files+[name,'README.md','build.py','.gitignore']:
        z.write(f)
