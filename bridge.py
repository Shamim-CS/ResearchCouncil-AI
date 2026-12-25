"""Authenticated live V3.3 interface on the same Gradio origin."""
import base64
import json
from pathlib import Path
import shutil
import tempfile
import threading
import time
from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
import studio

ROOT = Path(__file__).resolve().parent
MODES = {'compare':'Compare Both','single':'Single Agent','multi':'Multi-Agent','tools':'Tools only'}
BUSY = threading.Lock()


def line(**data):
    return json.dumps(data, ensure_ascii=False, default=str, allow_nan=False)+'\n'


def stream(settings, pdfs, dataset, **deps):
    start=time.monotonic()
    try:
        if settings['mode'] in ('all','plain'):
            import trio_review
            yield from trio_review.stream(settings,pdfs,dataset,**deps)
            return
        runs=studio.investigate(settings['text'],pdfs,dataset,settings['query'],settings['providers'],
             MODES[settings['mode']],settings['model'],settings['follow'],
             depth=settings['depth'].capitalize(),allocation=({'budget':.09} if settings['depth'].lower()=='quick' else {'budget':studio.DEPTHS[settings['depth'].capitalize()]['budget']}) if settings['mode'] in ('single','multi') else None,advanced=settings['judge'],scope=settings['scope'],
             input_price=settings.get('inputPrice'),output_price=settings.get('outputPrice'),**deps)
        for r in runs:
            yield line(t=round(time.monotonic()-start,2),msg=r['events'][-1].split('  ',1)[-1],
                       active=r['active'],figure=r.get('current_chart'),tools=r['tools'],checks=r['checks'],roles=r['roles'],
                       reviews={k:v['summary'] for k,v in r['reviews'].items()},calls=r['calls'],
                       tokens=r['tokens'],usd=r['estimated_usd'],rounds=r['rounds'],
                       records=[(v['id'],v['title']) for v in r['papers']])
        files=studio.display(r)[-1]
        try:
            downloads={Path(f).name:base64.b64encode(Path(f).read_bytes()).decode() for f in files}
            yield line(final=r,downloads=downloads)
        finally:
            shutil.rmtree(Path(files[-1]).parent,ignore_errors=True)
    except Exception as exc:
        yield line(error=studio.diagnostic(exc))


def render_page(data,page):
    """One bounded page, held in memory only."""
    import pymupdf
    from fastapi.responses import Response
    try:
        with pymupdf.open(stream=data,filetype='pdf') as doc:
            if doc.needs_pass or page<1 or page>len(doc):
                raise HTTPException(422)
            p=doc[page-1]
            scale=min(3,1600/max(1,p.rect.width),2300/max(1,p.rect.height))
            image=p.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
            return Response(image.tobytes('png'),media_type='image/png',
                headers={'X-Page-Count':str(len(doc)),'Cache-Control':'no-store'})
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422,'This PDF cannot be previewed.') from None


def install(app):
    def authorize(request):
        if app.auth is None:
            raise HTTPException(403,'Launch with authentication enabled')
        if not any(request.cookies.get('access-token-'+p+app.cookie_id) in app.tokens
                   for p in ('','unsecure-')):
            raise HTTPException(401,'Sign in through the Gradio home page')

    @app.get('/studio-charts.js')
    def plotly_bundle(request:Request):
        authorize(request)
        from plotly.offline import get_plotlyjs
        from fastapi.responses import Response
        return Response(get_plotlyjs(),media_type='application/javascript')

    @app.get('/studio-live')
    def page(request:Request):
        authorize(request)
        return HTMLResponse((ROOT/'Live.html').read_text(),headers={'Cache-Control':'no-store',
                            'X-Content-Type-Options':'nosniff'})

    @app.post('/studio-page')
    async def pdf_page(request:Request, page:int=1):
        authorize(request)
        if request.headers.get('x-council')!='live' or request.headers.get('sec-fetch-site','same-origin')!='same-origin':
            raise HTTPException(403)
        async with request.form(max_files=1) as form:
            file=form.get('pdf')
            if not file or not getattr(file,'size',0) or file.size>20000000:
                raise HTTPException(413)
            data=await file.read()
        return render_page(data,page)

    @app.post('/studio-run')
    async def run(request:Request):
        authorize(request)
        if request.headers.get('x-council')!='live' or request.headers.get('sec-fetch-site','same-origin')!='same-origin':
            raise HTTPException(403)
        if not BUSY.acquire(False):
            raise HTTPException(409)
        folder=tempfile.TemporaryDirectory()
        try:
            async with request.form(max_files=5,max_fields=2) as form:
                s=json.loads(form['settings'])
                if s.get('consent') is not True:
                    raise HTTPException(400)
                pdfs=[]
                dataset=None
                for key,f in form.multi_items():
                    if key=='settings':continue
                    ext=Path(f.filename).suffix.lower()
                    if key=='pdf' and ext=='.pdf' and len(pdfs)<4:
                        dst=Path(folder.name)/f'paper{len(pdfs)}.pdf'
                        pdfs.append(str(dst))
                    elif key=='dataset' and ext in ('.csv','.xlsx') and dataset is None:
                        dst=Path(folder.name)/('dataset'+ext)
                        dataset=str(dst)
                    else: raise HTTPException(400)
                    if f.size>(12000000 if key=='pdf' else 8000000):raise HTTPException(413)
                    dst.write_bytes(await f.read())
        except BaseException:
            folder.cleanup()
            BUSY.release()
            raise

        from starlette.background import BackgroundTask
        def cleanup():
            folder.cleanup()
            BUSY.release()
        return StreamingResponse(stream(s,pdfs,dataset),background=BackgroundTask(cleanup),
            media_type='application/x-ndjson',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})


def launch(password,share=True):
    import gradio as gr
    with gr.Blocks(title='ResearchCouncil AI',js="() => {location.replace(new URL('studio-live',location.href))}") as demo:
        gr.HTML('<a href="./studio-live">Open ResearchCouncil AI</a>')
    demo.launch(share=share,auth=('researcher',password),prevent_thread_lock=True,inline=False,show_api=False)
    install(demo.app)
    return demo


if __name__ == '__main__':
    import secrets
    key=secrets.token_urlsafe(18)
    print('Username researcher · temporary password',key)
    server=launch(key,share=False)
    server.block_thread()
