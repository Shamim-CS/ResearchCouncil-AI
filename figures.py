"""Bounded local chart tools. No generated code, identifiers or raw rows."""
from datetime import date
import pandas as pd

SECTIONS=['Literature review','Novelty assessment','Dataset analysis','Methodology',
          'Statistical analysis','Critical weaknesses','Research contributions','Improved proposal']

def available(frame,papers):
    names=[]
    if frame is not None:
        names.append('missingness')
        if 'actual' in frame:names.append('balance')
        if 'actual' in frame and 'predicted' in frame:
            names.append('confusion')
            if 'group' in frame:names.append('recall')
        if 'hours_from_cutoff' in frame:names.append('timing')
    if papers:names.append('years')
    return names

def draw(name,frame,papers):
    if name not in available(frame,papers):return None
    def data(title,labels,values,note,section):
        return dict(name=name,title=title,labels=labels,values=values,note=note,section=section)
    if name=='years':
        years=[int(str(p['year'])) for p in papers if str(p.get('year','')).isdigit() and len(str(p['year']))==4 and 1500<=int(p['year'])<=date.today().year+1]
        labels=sorted(set(years))[-6:]
        if len(labels)<2:return None
        return data('Retrieved records by year',list(map(str,labels)),[years.count(k) for k in labels],
                    f'Latest dated years in {len(papers)} retained records. Sample only.',0)
    if name=='missingness':
        missing=frame.isna().sum().sort_values(ascending=False)
        top=missing[missing>0].head(5)
        if top.empty:return None
        return data('Missing cells by column',[f'Column {frame.columns.get_loc(k)+1}' for k in top.index],
                    list(map(int,top)),f'Top columns by missing count across {len(frame)} rows. Column positions start at 1.',2)
    if name=='timing':
        h=pd.to_numeric(frame.hours_from_cutoff,errors='coerce').replace([float('inf'),-float('inf')],float('nan')).dropna()
        if h.empty:return None
        return data('Feature availability',['By cutoff','After cutoff'],[int((h<=0).sum()),int((h>0).sum())],
                    f'All splits, {len(h)} valid rows. Positive hours mean later availability.',5)
    d=frame
    if 'split' in d:d=d[d.split.astype(str).str.strip().str.lower()=='test']
    which='Test split' if 'split' in frame else 'All rows (split unavailable)'
    y=pd.to_numeric(d.actual,errors='coerce')
    if name=='balance':
        counts=[int(y.eq(v).sum()) for v in [0,1]]
        return data('Class counts',['Actual 0','Actual 1'],counts,f'{which}. {sum(counts)} valid binary labels of {len(d)}.',2) if sum(counts) else None
    p=pd.to_numeric(d.predicted,errors='coerce')
    valid=y.isin([0,1])&p.isin([0,1])
    if not valid.any():return None
    if name=='confusion':
        nums=[int(((y==a)&(p==b)).sum()) for a,b in [(0,0),(0,1),(1,0),(1,1)]]
        tn,fp,fn,tp=nums
        recall=f'{100*tp/(tp+fn):.1f}%' if tp+fn else 'undefined'
        return data('Confusion matrix',['True negatives','False positives','False negatives','True positives'],nums,
                    f'{which}, {sum(nums)}/{len(d)} valid. Positive = 1. Accuracy {100*(tn+tp)/sum(nums):.1f}%, recall {recall}.',4)
    pos=valid & y.eq(1)
    groups=p[pos].groupby(d.loc[pos,'group'],observed=True,sort=False).agg(['size','mean'])
    if not 2<=len(groups)<=6:return None
    return data('Recall by group (%)',[f'Group {i+1} (n={int(n)})' for i,n in enumerate(groups['size'])],
                [round(float(v)*100,1) for v in groups['mean']],which+'. Groups in first positive appearance order. n counts valid positives.',4)
