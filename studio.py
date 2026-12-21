"""ResearchCouncil Studio. Stateless generator, one isolated run per submission."""
import json, os, tempfile, time
from pathlib import Path
from html import escape
from evidence import PROVIDERS, Library, collect, extract, audit
from council import Gemini, context, report, ROLES

NAMES=dict(Literature='Literature Researcher',Novelty='Novelty Investigator',
           Methods='Methodology Expert',Statistics='Statistical Analyst',
           Challenge='Adversarial Reviewer',Chair='Meta-Reviewer',General='Single Agent')
MODES=['Multi-Agent','Single Agent','Compare Both','Tools only']
def investigate(text, pdfs, dataset, query, providers, mode, model, follow, factory=Gemini, fetch=collect):
    text,query=text.strip(),query.strip()
    if not (text or pdfs or dataset) or len(text)>8000:
        raise ValueError('Provide a question (up to 8,000 characters), PDF or dataset.')
    if providers and (not query or len(query)>180):
        raise ValueError('Enter up to 180 public search characters or clear the providers.')
    if mode not in MODES or set(providers)-set(PROVIDERS):
        raise ValueError('Unsupported review settings.')
    if mode!='Tools only' and not model.strip():
        raise ValueError('Choose a Gemini model.')
    if mode=='Tools only' and not (pdfs or dataset or providers):
        raise ValueError('Tools only needs a file or public search. Choose a model mode to review text alone.')
    start=time.monotonic()
    routes=[k for k,v in zip(['Idea','Documents','Data'],[text,pdfs,dataset]) if v]
    roles=(['Literature','Novelty','Methods'] if text or pdfs or providers else ['Methods'])
    if dataset: roles.append('Statistics')
    roles+=['Challenge','Chair']
    if mode=='Single Agent': roles=[]
    if mode in ('Single Agent','Compare Both'): roles.append('General')
    if mode=='Tools only': roles=[]
    r=dict(routes=routes,roles=roles,mode=mode,model=model if roles else 'Tools only',proposal=text,
           reviews={},audit={},events=[],calls=0,tokens=0,papers=[],evidence={},usage={},active='',done=False)
    def event(msg,active=''):
        r['active']=active
        r['events'].append(f'{time.monotonic()-start:.1f}s  '+msg)
        return json.loads(json.dumps(r,default=str))
    yield event('Controller → '+' + '.join(routes))
    pages=extract(pdfs) if pdfs else []
    if pdfs:
        if not any(t for _,t in pages): raise ValueError('No PDF text. Use a searchable PDF.')
        yield event(f'Documents • {len(pages)} pages indexed')
    if dataset:
        r['audit']=audit(dataset)
        yield event(f"Data • {r['audit']['rows']} rows checked")
    topic=text or ('Review the supplied papers and identify testable extensions.' if pdfs else
                   'Audit dataset suitability and suggest research questions. Do not assume a target.')
    if not text and dataset and pdfs: topic+=' Assess whether the supplied data support the described studies.'
    r['task']=topic
    lib=Library()
    def lookup(q):
        for provider,items,error in (fetch(providers,q) if providers else []):
            for item in items: lib.add(provider,item)
            yield event(provider+' • '+('unavailable' if error else str(len(items))+' records'))
        ranking=text or q or topic
        r['papers']=lib.ranked(ranking)
        r['evidence']=context(ranking,pages,r['audit'],r['papers'])
        yield event(f"Shared evidence • {len(r['evidence'])} entries • "+(q if providers else 'external search off'))
    yield from lookup(query)
    if not r['papers']: yield event('No external records. Novelty remains unverified.')
    def run_group(group,label):
        client=factory(model)
        started=time.monotonic()
        for role in group:
            yield event('Running • '+NAMES[role],role)
            prior={} if role in ('General','Methods','Statistics','Literature') else r['reviews'].copy()
            result=client(role,dict(proposal=topic,evidence=r['evidence'],committee=prior))
            checked=[]
            for item in result.findings:
                if set(item.sources)<=set(r['evidence']): checked.append(item.model_dump())
                else: yield event(role+' • omitted finding with invalid source ID')
            r['reviews'][role]=dict(summary=result.summary,findings=checked)
            r['usage'][label]=dict(seconds=round(time.monotonic()-started,2),calls=client.calls,tokens=client.tokens or None)
            r['calls']=sum(v['calls'] for v in r['usage'].values())
            r['tokens']=sum(v['tokens'] or 0 for v in r['usage'].values())
            yield event('Completed • '+NAMES[role])
            if role=='Challenge' and follow and providers and result.query.strip() and result.query.strip()!=query:
                r['reviews']['First challenge']=r['reviews'].pop('Challenge')
                yield event('Reviewer requested one additional search')
                yield from lookup(result.query.strip()[:120])
                for again in ['Novelty','Challenge']:
                    yield event('Reassessing • '+again,again)
                    answer=client(again,dict(proposal=topic,evidence=r['evidence'],committee=r['reviews'].copy()))
                    r['reviews'][again]=dict(summary=answer.summary,findings=[f.model_dump() for f in answer.findings if set(f.sources)<=set(r['evidence'])])
    if 'Chair' in roles: yield from run_group([x for x in roles if x!='General'],'Council')
    if 'General' in roles: yield from run_group(['General'],'Single')
    r['done']=True
    yield event('Complete • verify every claim against its original source')

def dashboard(r):
    def card(role):
        status='Running' if role==r['active'] else 'Complete' if role in r['reviews'] else 'Waiting'
        return f'<details class="rcnode {status}"><summary><small>{status}</small><br><b>{NAMES[role]}</b></summary><p>'+escape(ROLES[role])+'</p><p>'+escape(r['reviews'].get(role,{}).get('summary',''))+'</p></details>'
    return '<div class="rc"><small>MASTER CONTROLLER</small><h2>'+escape(' + '.join(r['routes']))+'</h2><p>'+str(len(r['papers']))+' records · '+str(len(r['evidence']))+' evidence entries · '+str(r['calls'])+' model calls</p><div class="rcgrid">'+''.join(map(card,r['roles']))+'</div><p>'+escape(r['events'][-1])+'</p></div>'

def review_html(r,keys):
    out=''
    for key in keys:
        if key not in r['reviews']: continue
        x=r['reviews'][key]
        out+='<article class="rc"><small>'+NAMES.get(key,key)+'</small><p>'+escape(x['summary'])+'</p>'
        for f in x['findings']:
            out+='<hr><b>'+escape(f['observation'])+'</b><p>'+escape(f['action'])+'</p><small>'+escape(', '.join(f['sources']) or 'No linked evidence')+'</small>'
        out+='</article>'
    return out or '<p>Awaiting review</p>'

def display(r):
    compare=''
    if r['mode']=='Compare Both':
        for label,key in [('Single','General'),('Council','Chair')]:
            u=r['usage'].get(label,{})
            compare+=f'<div><b>{label}</b><p>{u.get("calls","—")} calls · {u.get("tokens") or "—"} tokens · {u.get("seconds","—")} s</p>'+review_html(r,[key])+'</div>'
        compare='<div class="rcgrid">'+compare+'</div>'
    files=[]
    if r['done']:
        folder=Path(tempfile.mkdtemp(prefix='research-'))
        for filename,body in [('Review.txt',r['task']+'\n'+report(r)+'\n'+json.dumps(r['usage'])),('Evidence.json',json.dumps(r,indent=2,ensure_ascii=False))]:
            path=folder/filename
            path.write_text(body,encoding='utf8')
            files.append(str(path))
    return dashboard(r),review_html(r,r['reviews']) if r['roles'] else 'Tools only · Open Evidence to inspect available records.',dict(packet=r['evidence'],records=r['papers']),'\n'.join(r['events']),compare,files or None

def launch_review(text,pdfs,dataset,query,providers,mode,model,follow,consent):
    import gradio as gr
    if not consent: raise gr.Error('Review the sharing notice before starting.')
    try:
        for frame in investigate(text,pdfs,dataset,query,providers,mode,model,follow):
            yield display(frame)
    except Exception as exc:
        message=str(exc) if type(exc)==ValueError else 'Check files, Gemini model, credentials and quota.'
        yield '<b>Review stopped</b>','',{},message,'',None
        raise gr.Error(message) from None

CSS="""
.gradio-container{max-width:1320px!important}
.rc{background:#fcfbf7;color:#202822;border:1px solid #dddcd4;border-radius:14px;padding:18px;margin:8px 0;overflow-wrap:anywhere}
.rc p,.rc b,.rc h2{color:#202822!important}.rc small{color:#19645b;font-weight:700;letter-spacing:.05em}
.rcgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
.rcnode{padding:12px;border:1px solid #dddcd4;border-radius:10px;background:white}
.rcnode.Complete{background:#def1ea}.rcnode.Running{border:2px solid #1d6b62;background:#fbf1dc}
"""
def build():
    import gradio as gr
    with gr.Blocks(css=CSS,title='ResearchCouncil AI • Studio',delete_cache=(3600,3600)) as demo:
        gr.HTML('<div class="rc"><small>RESEARCHCOUNCIL AI / STUDIO</small><h2>What would you like to investigate?</h2>Start with any combination of a question, papers and data.</div>')
        with gr.Tab('Research workspace'):
            mode=gr.Radio(MODES,value='Tools only',label='Review mode')
            with gr.Row():
                text=gr.Textbox(label='01   Research idea',lines=5,placeholder='Describe a question or proposed contribution.')
                pdfs=gr.File(label='02   Papers · up to four',file_count='multiple',file_types=['.pdf'])
                dataset=gr.File(label='03   Dataset',file_types=['.csv','.xlsx'])
            with gr.Row():
                query=gr.Textbox(label='Public search terms • required only for search')
                providers=gr.CheckboxGroup(PROVIDERS,value=[],label='Search indexes')
            with gr.Accordion('Model and review settings',open=False):
                model=gr.Textbox(label='Gemini model ID',value=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'))
                follow=gr.Checkbox(label='Allow one additional public query generated by the reviewer')
            consent=gr.Checkbox(label='I have permission to use these materials. Gemini reviews send text, excerpts, column names and aggregates to Google. Selected indexes receive search queries. Calls may incur fees.')
            with gr.Row():
                start=gr.Button('Start investigation',variant='primary')
                cancel=gr.Button('Stop')
            graph=gr.HTML()
            with gr.Tab('Reviews'):
                gr.Markdown('IDs identify supplied evidence. Verify support manually.')
                output=gr.HTML()
            with gr.Tab('Evidence'): refs=gr.JSON()
            with gr.Tab('Activity'): log=gr.Textbox(lines=12,interactive=False)
            with gr.Tab('Benchmark'):
                gr.Markdown('Select Compare Both. One independent prompt vs. sequential specialists using the same final evidence pool. Budgets differ. Times exclude initial retrieval. No quality scores are inferred.')
                bench=gr.HTML()
            with gr.Tab('Report'): files=gr.File(file_count='multiple',interactive=False)
            event=start.click(launch_review,[text,pdfs,dataset,query,providers,mode,model,follow,consent],[graph,output,refs,log,bench,files],api_name="investigate",show_api=False)
            cancel.click(None,cancels=[event])
        with gr.Tab('How it works'):
            gr.Markdown('The controller routes your materials. Open a role card during a review to read its assignment. These are the actual Python instructions and functions.')
            import inspect
            for title,source in [('Specialist prompts',json.dumps(ROLES,indent=2)),('Search and handoffs',inspect.getsource(investigate)),('Evidence selection',inspect.getsource(context)),('Dataset checks',inspect.getsource(audit))]:
                with gr.Accordion(title,open=False):
                    gr.Code(value=source,language='python',interactive=False)
        with gr.Tab('Offline simulation'):
            gr.Markdown('Download the standalone interactive simulation and open it in your browser. Use its built-in case only. Findings and benchmark figures are fictional.')
            gr.File(value=str(Path(__file__).with_name('Simulation.html')),interactive=False)
    return demo

if __name__=='__main__': build().queue().launch()
