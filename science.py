"""Local evidence, report quality checks and bounded visualization backends."""
import re, math, io, base64
from collections import Counter
import pandas as pd
import numpy as np

def pct(x,n):
    return round(100*x/n,2) if n else None

def metrics(df):
    if df is None:return {}
    data={}
    splits=df.split.astype(str).str.strip().str.lower() if 'split' in df else None
    test=df[splits=='test'] if splits is not None else df
    if splits is not None:
        train=df[splits=='train']
        if len(train) and len(test):
            data['rows']={'train':len(train),'test':len(test)}
            if 'actual' in df:
                for label,part in [('train',train),('test',test)]:
                    y=pd.to_numeric(part.actual,errors='coerce')
                    data[label+' positive %']=pct(int(y.eq(1).sum()),int(y.isin([0,1]).sum()))
                a,b=data['train positive %'],data['test positive %']
                if None not in (a,b):data['test minus train pp']=round(b-a,2)
    if not {'actual','predicted'}<=set(df):return data
    y=pd.to_numeric(test.actual,errors='coerce')
    p=pd.to_numeric(test.predicted,errors='coerce')
    valid=y.isin([0,1])&p.isin([0,1])
    if not valid.any():return data
    tn,fp,fn,tp=[int((y.eq(a)&p.eq(b)).sum()) for a,b in [(0,0),(0,1),(1,0),(1,1)]]
    n=tn+fp+fn+tp
    pos=tp+fn
    neg=tn+fp
    scores={'Accuracy':pct(tp+tn,n),'Majority baseline':pct(max(pos,neg),n),
            'Precision':pct(tp,tp+fp),'Recall':pct(tp,pos),'Specificity':pct(tn,neg),
            'F1':pct(2*tp,2*tp+fp+fn),'Balanced accuracy':round(50*(tp/pos+tn/neg),2) if pos and neg else None}
    data.update(scope='Test split' if splits is not None else 'All rows',method='Binary actual vs predicted, positive = 1. Majority is a descriptive benchmark on these rows.',
                n=n,excluded=len(test)-n,tn=tn,fp=fp,fn=fn,tp=tp,percent=scores,advantage_pp=pct(tn+tp-max(pos,neg),n))
    if pos:
        from scipy.stats import binomtest
        ci=binomtest(tp,pos).proportion_ci(.95,method='wilson')
        data['recall Wilson 95% (assumes independent rows)']=[round(v*100,2) for v in ci]
    if 'group' in test:
        mask=valid & y.eq(1)
        groups=p[mask].groupby(test.loc[mask,'group'],sort=False,observed=True).agg(['sum','size'])
        if 1<len(groups)<=6:
            data['recall by group in first positive order']=[dict(group=i+1,n=int(row['size']),recall_pct=pct(row['sum'],row['size'])) for i,(_,row) in enumerate(groups.iterrows())]
    return data

def options(df,stats):
    out={}
    if stats.get('percent'):
        vals={k:v for k,v in stats['percent'].items() if v is not None}
        out['performance']=dict(name='performance',title='Performance and baseline (%)',labels=list(vals),values=list(vals.values()),note=f"{stats['scope']}, n={stats['n']}. Positive = 1. Majority uses the observed class mix.",section=4)
    if stats.get('train positive %')!=None and stats.get('test positive %')!=None:
        out['shift']=dict(name='shift',title='Positive prevalence (%)',labels=['Training','Testing'],values=[stats['train positive %'],stats['test positive %']],note='Valid binary actual labels by split. Descriptive comparison.',section=2)
    if df is not None:
        x=df.select_dtypes(include='number').drop(columns=['actual','predicted','subject_id','group'],errors='ignore').iloc[:,:5]
        x=x.replace([np.inf,-np.inf],np.nan).dropna()
        x=x.loc[:,x.nunique()>1]
        if len(x)>=5 and x.shape[1]>1:
            labels=['C'+str(df.columns.get_loc(k)+1) for k in x]
            out['correlation']=dict(name='correlation',title='Spearman correlation',labels=labels,values=x.corr(method='spearman').round(2).values.tolist(),note=f'{len(x)} complete rows across splits. C indicates original column position.',section=2)
    return out

def check(answer,evidence):
    flags=[]
    findings=answer['findings']
    if len(findings)!=8:flags.append('Incomplete section coverage.')
    if len(set(x['observation'].lower().strip() for x in findings))<len(findings):flags.append('Repeated observations.')
    for x in findings:
        text=x['observation']+' '+x['action']
        if 'withheld' in text:flags.append('An invalid source was withheld.')
        if x.get('section')=='Literature review' and not any(k.startswith('S') and k[1:].isdigit() for k in x['sources']):
            flags.append('No linked external study. Keep the literature assessment provisional.')
        if 'STAT1' in evidence and x.get('section')=='Statistical analysis' and re.search(r'\d',text) and not set(x['sources'])&{'STAT1','CHECKS'}:
            flags.append('Verify statistical attribution. Cite STAT1 or CHECKS for local results.')
        if re.search(r'\d+(?:\.\d+)?\s*%',text) and not x['sources']:flags.append('Check unsourced percentages in '+x.get('section','report'))
    stats=evidence.get('STAT1',{})
    if stats.get('percent'):
        prose=' '.join([answer['summary']]+[x['observation'] for x in findings])
        for label,v in stats['percent'].items():
            if v is None:continue
            for s in re.findall(r'(?<!balanced )\b'+re.escape(label)+r'\s*(?:(?:of|is|was|=|:)\s*)?(\d+(?:\.\d+)?)\s*%',prose,re.I):
                if abs(float(s)-v)>.51:flags.append('Check '+label+' against STAT1 before relying on it.')
    return list(dict.fromkeys(flags))

def png(g):
    """Draw only registered data types. Model text never becomes executable plotting code."""
    if g['name']=='workflow':
        import graphviz
        graph=graphviz.Digraph(graph_attr={'rankdir':'LR','dpi':'120'},node_attr={'shape':'box','style':'rounded,filled','fillcolor':'#e5eff9','fontname':'Helvetica','fontsize':'11'})
        for j,label in enumerate(g['labels']):
            graph.node(str(j),graphviz.escape(label))
            if j:graph.edge(str(j-1),str(j))
        return graph.pipe(format='png')
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    figure=Figure(figsize=(7,2.8),layout='constrained')
    ax=figure.subplots()
    if g['name']=='reported':
        vals=g['values']
        bars=ax.barh(range(len(vals)),vals,color=['#08776A' if n>=0 else '#B74A34' for n in vals])
        ax.set_yticks(range(len(vals)),g['labels'])
        ax.invert_yaxis()
        ax.axvline(0,color='#738296',lw=1)
        ax.bar_label(bars,labels=[f'{v:+.4g}' for v in vals],padding=5)
        span=max(.05,max(map(abs,vals)))
        ax.set_xlim(min(0,min(vals))-.32*span,max(0,max(vals))+.32*span)
        ax.set_xlabel('Change in reported F1')
    elif g['name'] in ('confusion','correlation'):
        import seaborn as sns
        m=np.array(g['values'])
        if g['name']=='confusion':
            sns.heatmap(m.reshape(2,2),annot=True,fmt='d',ax=ax,cbar=False,cmap='BuGn',xticklabels=['Predicted 0','Predicted 1'],yticklabels=['Actual 0','Actual 1'])
        else:sns.heatmap(m,annot=True,fmt='.2f',ax=ax,cmap='vlag',vmin=-1,vmax=1,xticklabels=g['labels'],yticklabels=g['labels'])
        ax.tick_params(axis='y',rotation=0)
    else:
        vals=g['values']
        bars=ax.barh(g['labels'],vals,color=['#6651C5' if i%2 else '#08776A' for i in range(len(vals))])
        ax.invert_yaxis()
        ax.bar_label(bars,padding=4)
        ax.set_xlim(0,1.16*(100 if '(%)' in g['title'] else max(max(vals),1)))
        ax.spines[['top','right','left']].set_visible(False)
    buf=io.BytesIO()
    figure.savefig(buf,format='png',dpi=145)
    return buf.getvalue()

def render(g):
    try:return base64.b64encode(png(g)).decode()
    except Exception:return ''
