"""Local checks, streaming event view and anonymous rubric display."""
from html import escape
from pathlib import Path
from tempfile import mkdtemp
import pandas as pd

SCOPE = ['Council only', 'Both systems', 'Off']
FIELDS = 'hours_from_cutoff,subject_id,split,group,actual,predicted'


def example():
    path = Path(mkdtemp()) / 'fictional.csv'
    path.write_text(FIELDS+'\n'+'\n'.join([
        '-2,a,train,X,0,0','-3,b,train,Y,1,1','2,a,test,X,1,1',
        '-2,c,test,X,1,1','-4,d,test,Y,1,0','0,e,test,Y,1,1']))
    return ('Audit this fictional prediction study for leakage and differences in recall. '
            'Suggest an improved evaluation design.', str(path))


def checks(df):
    """No individual identifiers or group names leave this function."""
    if 'hours_from_cutoff' in df:
        h = pd.to_numeric(df.hours_from_cutoff,errors='coerce').replace([float('inf'),-float('inf')],float('nan'))
        yield 'Timing audit', f'{(h>0).sum()} of {h.count()} valid rows after cutoff. {h.isna().sum()} missing or invalid.'
    if 'split' not in df:
        return
    split = df.split.astype(str).str.strip().str.lower()
    train, test = split.eq('train'), split.eq('test')
    if 'subject_id' in df and train.any() and test.any():
        ids = df.subject_id.astype('string').str.strip().replace('',pd.NA)
        a,b = set(ids[train].dropna()),set(ids[test].dropna())
        yield 'Split audit', f'{len(a & b)} shared IDs across {len(a)} training and {len(b)} test IDs. Missing IDs excluded.'
    if {'group','actual','predicted'} <= set(df) and test.any():
        d = df.loc[test,['group','actual','predicted']].copy()
        for col in ('actual','predicted'):
            d[col] = pd.to_numeric(d[col],errors='coerce')
        valid = d.actual.isin([0,1]) & d.predicted.isin([0,1]) & d.group.notna()
        groups = d[valid & d.actual.eq(1)].groupby('group').predicted.agg(['mean','size'])
        n = len(groups)
        gap = (f'{100*(groups["mean"].max()-groups["mean"].min()):.1f} percentage points'
               if n >= 2 else 'undefined')
        yield 'Recall gap', (f'Test recall range across {n} groups with positives: {gap}. '
                             f'Smallest positive count {int(groups["size"].min()) if n else 0}. '
                             f'{(~valid).sum()} invalid rows excluded. Descriptive only.')


def trace(r):
    def col(title,body):
        return f'<div class="rcnode"><small>{title}</small><br>{escape(body)}</div>'
    latest=r['events'][-1].split('  ',1)[-1]
    state='Stopped early' if r['partial'] else 'Finished' if r['done'] else 'In progress'
    html='<section class="rc"><small>LIVE INVESTIGATION  /  '+state+'</small><h2>'+escape(latest)+'</h2>'
    html+='<div class="rcgrid">'+col('01   INPUTS',' + '.join(r['routes']))+col('02   EVIDENCE',f"{len(r['papers'])} retained papers · {len(r['checks'])} checks")+col('03   REVIEW',f"{len(r['reviews'])} responses · {r['calls']} calls")+'</div>'
    html+=network(r)
    for tool,summary in r['checks'].items():
        html+=f'<p><b>{escape(tool)}</b> · {escape(summary)}</p>'
    html+='<p>'+escape(r['access'])+'</p>'
    for rec in r['papers'][:3]:
        html+='<p><b>'+escape(rec['source']+' · '+rec['id'])+'</b> '+escape(rec['title'])+'</p>'
    return html+'<details><summary>Activity history</summary>'+''.join('<p>'+escape(x)+'</p>' for x in reversed(r['events']))+'</details></section>'


def quality(r):
    scores=r.get('scores')
    if not scores:
        return '<div class="rc">No rubric scores available. Coverage counts alone cannot identify a winner.</div>'
    out='<div class="rc"><small>BLIND AI REVIEW · ONE JUDGE · 0–5</small><h2>Answer quality</h2>'
    for k,values in scores.items():
        out+='<b>'+escape(k)+'</b>'
        for who,v,color in zip(('Single','Council'),values,('#08776c','#5746cd')):
            out+=f'<div style="display:grid;grid-template-columns:72px 1fr 25px;align-items:center;margin:6px 0">{who}<div style="background:#e7eaf2"><div style="height:13px;width:{20*v}%;background:{color}"></div></div>{v}</div>'
    return out+'<p>'+escape(r['access'])+' · '+escape(r['judge_map'])+'</p></div>'


def blind(run):
    """Separate the audience ballot from the model's randomized orientations."""
    from secrets import choice
    roles = ('General','Chair') if choice((True,False)) else ('Chair','General')
    labels = {'General':'Single agent','Chair':'Council'}
    if not all(role in run['reviews'] for role in roles):
        return '', ''
    blocks=[]
    for letter,role in zip('AB',roles):
        answer=run['reviews'][role]
        items=''.join('<li>'+escape(f['observation'])+' '+escape(f['action'])+' '+
                      escape(' '.join(f['sources']))+'</li>' for f in answer['findings'])
        blocks.append(f'<article class="rc"><h2>Answer {letter}</h2><p>'+
                      escape(answer['summary'])+'</p><ol>'+items+'</ol></article>')
    return '<div class="rcgrid">'+''.join(blocks)+'</div>', ' · '.join(
        k+' = '+labels[v] for k,v in zip('AB',roles))


def reveal(vote, key):
    if not key:
        return 'Finish a comparison first.'
    if vote not in ('A','B','Tie','Insufficient evidence'):
        return 'Choose an answer before revealing the labels.'
    return 'Your vote · '+vote+'   |   '+key


def network(r):
    """Render the actual run plan, with no fictitious elapsed times or actions."""
    def node(name, state, color):
        line = '3px solid '+color if state=='Running' else '1px solid #ccd5e6'
        fill = '#fff3d2' if state=='Running' else '#edf8f5' if state=='Complete' else 'white'
        return (f'<div style="padding:9px 13px;border:{line};border-radius:10px;background:{fill}">'
                f'<strong style="color:{color}">{escape(name)}</strong><br>{escape(state)}</div>')

    def lane(name, nodes, color):
        if not nodes:
            return ''
        arrow='<span aria-hidden="true" style="color:'+color+';font-size:21px">→</span>'
        return (f'<div style="border-left:4px solid {color};padding:8px 12px;margin:10px 0">'
                f'<strong style="color:{color}">{name}</strong>'
                '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:6px">'+
                arrow.join(nodes)+'</div></div>')

    def role_card(k,color):
        state=('Running' if r['active']==k else 'Complete' if k in r['reviews']
               else 'Skipped' if r['done'] else 'Waiting')
        return node(k,state,color)
    violet,teal,blue='#5036b4','#00675f','#175596'
    sources = ''.join(node(k,v,blue) for k,v in r['tools'].items())
    graph=('<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">'+sources+'</div>')
    graph+=lane('Single agent',[role_card('General',teal)] if 'General' in r['roles'] else [],teal)
    graph+=lane('Council · review order',[role_card(k,violet) for k in r['roles'] if k!='General'],violet)
    if r.get('judge_requested'):
        graph+=lane('Blind assessment',[role_card('Evaluator',blue)],blue)
    return graph
