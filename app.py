import os, tempfile, json
os.environ['GRADIO_ANALYTICS_ENABLED']='False'
from pathlib import Path
import gradio as gr
from evidence import extract,audit,PROVIDERS
from council import Gemini, pipeline, report

def panel(r,name):
    x=r['reviews'].get(name,{})
    lines=[x.get('summary','')]
    for f in x.get('findings',[]):
        lines.extend(['',f['observation'],'Evidence: '+(', '.join(f['sources']) or 'No reference attached'),
                      'Action: '+f['action']])
    return '\n'.join(lines)

def run(topic,query,pdfs,file,providers,mode,model,follow,agree):
    if not topic.strip() or len(topic)>8000:
        raise gr.Error('Enter a question or proposal up to 8,000 characters.')
    if providers and not query.strip():
        raise gr.Error('Enter public search terms or deselect the search providers.')
    if not agree:
        raise gr.Error('Review the data sharing notice before running.')
    try:
        ai=None if mode=='Tools only' else Gemini(model)
        pages=extract(pdfs)
        stats=audit(file)
        for r in pipeline(topic,query[:180],providers,pages,stats,mode,ai,follow):
            files=[]
            if r['events'][-1].startswith('Complete'):
                directory=Path(tempfile.mkdtemp(prefix='review-'))
                for name,body in [('review.txt',report(r)),('evidence.json',json.dumps(r,ensure_ascii=False,indent=2))]:
                    path=directory/name
                    path.write_text(body,encoding='utf8')
                    files.append(str(path))
            rows=[[p[k] for k in ['id','year','title','source','doi','url','relevance']] for p in r['papers']]
            yield (f"{len(rows)} papers   /   {r['calls']} Gemini calls   /   {r['tokens']} reported tokens",
                   '\n'.join(r['events']),rows,r['audit'],panel(r,'General'),panel(r,'Chair'),
                   *[panel(r,key) for key in ['Literature','Novelty','Methods','Statistics','Challenge']],
                   r['evidence'],files)
    except Exception as exc:
        code=getattr(exc,'code',None)
        hint={429:'Quota reached. Wait or check Gemini billing.',404:'Check your Gemini model ID.',
              403:'Check key permissions.',400:'Check model, API key and request format.'}
        message=hint.get(code,'Check the files, API key, network and selected model. Try Tools only.')
        if not os.getenv('GEMINI_API_KEY') and mode!='Tools only':
            message='Set GEMINI_API_KEY or choose Tools only.'
        raise gr.Error(f'{type(exc).__name__} • {message}') from None

def build():
    with gr.Blocks(title='ResearchCouncil AI',theme=gr.themes.Soft(primary_hue='indigo'),delete_cache=(3600,3600)) as ui:
        gr.Markdown('# ResearchCouncil AI\nSix reviewers · One shared evidence collection · Check citations before use')
        with gr.Row():
            with gr.Column(scale=4):
                topic=gr.Textbox(label='Research question or proposal',lines=6,placeholder='What do you want the committee to investigate?')
                query=gr.Textbox(label='Public search terms',placeholder='active learning student engagement')
                gr.Examples([['Does weekly peer feedback improve retention in graduate courses? Design a controlled study.','peer feedback student retention'],
                             ['Can remote sensing predict crop yields across regions? Examine generalization.','satellite crop yield transfer learning']],inputs=[topic,query])
                pdfs=gr.File(label='Up to four text PDFs',file_count='multiple',file_types=['.pdf'])
                data=gr.File(label='Optional dataset · first sheet only',file_types=['.csv','.xlsx'])
                providers=gr.CheckboxGroup(PROVIDERS,value=['Crossref','OpenAlex','PubMed'],label='Academic indexes')
                mode=gr.Radio(['Compare','Committee only','General only','Tools only'],value='Compare',label='Review mode')
                model=gr.Textbox(value=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'),label='Gemini model ID')
                follow=gr.Checkbox(label='Allow one Gemini-generated counterquery to public indexes',value=False)
                agree=gr.Checkbox(label='I authorize selected searches and, except in Tools only, sending the proposal, excerpts and data summaries to Gemini. No sensitive material.')
                with gr.Row():
                    go=gr.Button('Start review',variant='primary')
                    cancel=gr.Button('Stop')
            with gr.Column(scale=7):
                bar=gr.Textbox(label='Session',interactive=False)
                log=gr.Textbox(label='Activity',lines=6,max_lines=10,interactive=False)
                with gr.Tab('Compare'):
                    gr.Markdown('Same final evidence packet. Different call counts. This is a demonstration, not a controlled performance comparison.')
                    baseline=gr.Textbox(label='General Gemini',lines=8,interactive=False)
                    chair=gr.Textbox(label='Committee decision',lines=10,interactive=False)
                with gr.Tab('Reviewers'):
                    panels=[gr.Textbox(label=s,lines=6,interactive=False) for s in ['Literature','Novelty','Methods','Statistics','Adversarial review']]
                with gr.Tab('Papers'):
                    papers=gr.Dataframe(headers=['ID','Year','Title','Index','DOI','Source URL','Text similarity'],interactive=False)
                with gr.Tab('Evidence'):
                    refs=gr.JSON(label='Excerpts • D1p2 means document 1, page 2')
                with gr.Tab('Data audit'):
                    auditbox=gr.JSON(label='Local checks • correlations are exploratory')
                files=gr.File(label='Download review and evidence',file_count='multiple',interactive=False)
        event=go.click(run,[topic,query,pdfs,data,providers,mode,model,follow,agree],
                       [bar,log,papers,auditbox,baseline,chair,*panels,refs,files],api_name=False,concurrency_limit=1)
        cancel.click(fn=None,cancels=[event])
    return ui

if __name__=='__main__':
    build().queue().launch(share=False)
