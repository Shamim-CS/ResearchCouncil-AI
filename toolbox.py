"""Shared, bounded actions. Inputs are source keys, search terms or column positions."""
import re, json
from collections import Counter
import numpy as np
import pandas as pd
from pydantic import BaseModel
from sklearn.feature_extraction.text import TfidfVectorizer

class Action(BaseModel):
    tool:str
    argument:str
    purpose:str

class Decision(BaseModel):
    requests:list[Action]

DESCRIPTIONS={
 'find':'Rank passages in available evidence by a topic phrase.',
 'numbers':'Find quantitative passages by topic phrase. Values are reported, not verified.',
 'terms':'Find repeated terms in one source ID.',
 'compare':'Rank sources against a topic using word and phrase similarity.',
 'quote':'Locate an exact short passage in the supplied sources.',
 'sources':'List available evidence IDs and excerpt coverage. Empty argument.',
 'search':'Search enabled public indexes with a generic English topic. No private terms.',
 'pages':'Find passages throughout uploaded PDFs by phrase.',
 'methods':'Find methodological passages in the supplied evidence. Optional keywords.',
 'limitations':'Find uncertainty and limitation passages. Optional keywords.',
 'years':'Count retained studies by publication year. Empty argument.',
 'overlap':'Compare two source IDs separated by a comma for shared content terms.',
 'themes':'Cluster retained study summaries by vocabulary. Empty argument.',
 'differences':'List distinct frequent terms of two comma-separated source IDs.',
 'concordance':'Show up to four contexts of a literal phrase.',
 'coverage':'Count sources matching each of up to five comma-separated phrases.',
 'columns':'List numbered dataset columns and types, no raw rows.',
 'describe':'Median, quartiles, range and valid count for a numbered numeric column.',
 'correlate':'Spearman coefficient for two comma-separated numeric column numbers.',
 'missing':'Missing counts and duplicate row count. Empty argument.',
 'outliers':'Count observations outside 1.5 IQR fences for a numeric column number.',
 'paired':'Paired mean difference and 95% t interval for two numeric column numbers. Requires independent pairs.',
 'distribution':'Histogram counts for a numeric column number.',
 'effect':'Paired standardized mean difference for two numeric column numbers.',
 'interval':'Mean and 95% t interval for independent observations. Numeric column number.',
}
DATA={'columns','describe','correlate','missing','outliers','paired','distribution','effect','interval'}
def catalog(depth,df,pages,search):
    keys=(['search'] if search else [])+(['pages'] if pages else [])
    keys+=['find','numbers','sources']
    if df is not None:keys+=['columns','describe','missing']
    keys+=['compare','quote','terms']
    if df is not None:keys+=['correlate','interval','distribution','paired','effect','outliers']
    keys+=['methods','limitations','overlap','coverage','years','themes','differences','concordance']
    return {k:DESCRIPTIONS[k] for k in keys[:{'Quick':6,'Standard':12,'Deep':18}[depth]]}

def chunks(pages):
    for key,raw in pages:
        for j in range(0,len(raw),1400):
            yield key,raw[max(0,j-160):j+1400]

def rank(q,items,n=4):
    items=[(k,t) for k,t in items if t.strip()]
    if not items or not re.search(r'\w\w',q):return []
    x=TfidfVectorizer(ngram_range=(1,2),max_features=24000,sublinear_tf=True).fit_transform([q]+[v for _,v in items])
    scores=(x[1:]@x[0].T).toarray().ravel()
    return [(items[i][0],items[i][1],float(scores[i])) for i in scores.argsort()[::-1][:n] if scores[i]>0]

def tokens(s):
    return Counter(re.findall(r'\b[^\W\d_]{4,}\b',s.casefold()))

def compute(name,arg,df):
    if df is None:raise ValueError()
    if name=='columns':return [(i+1,str(k)[:60],str(v)) for i,(k,v) in enumerate(df.dtypes.items())][:60]
    if name=='missing':return dict(duplicates=int(df.duplicated().sum()),missing=df.isna().sum().to_dict())
    ids=[int(i.strip()) for i in arg.split(',')]
    if len(set(ids))!=len(ids) or len(ids)!=(2 if name in ('paired','effect','correlate') else 1):raise ValueError()
    if not all(1<=i<=len(df.columns) and pd.api.types.is_numeric_dtype(df.iloc[:,i-1]) for i in ids):raise ValueError()
    z=df.iloc[:,[i-1 for i in ids]].astype(float).replace([np.inf,-np.inf],np.nan).dropna()
    n=len(z)
    if n<3:raise ValueError()
    out=dict(columns=ids,n=n,excluded=len(df)-n,scope='All rows, complete cases')
    x=z.iloc[:,0]
    if len(ids)==2:
        y=z.iloc[:,1]
        if name=='correlate':
            if min(x.nunique(),y.nunique())<2:raise ValueError()
            return dict(out,spearman=round(float(x.corr(y,method='spearman')),6))
        x=x-y
    q=x.quantile([0,.25,.5,.75,1]).tolist()
    if name=='describe':return dict(out,min_q1_median_q3_max=q)
    if name=='distribution':
        counts,edges=np.histogram(x,bins=6)
        return dict(out,counts=counts.tolist(),edges=edges.tolist())
    if name=='outliers':
        w=1.5*(q[3]-q[1])
        return dict(out,outside_fences=int(((x<q[1]-w)|(x>q[3]+w)).sum()))
    if not x.std()>0:raise ValueError()
    if name=='effect':return dict(out,paired_dz=float(x.mean()/x.std()))
    from scipy.stats import t
    delta=float(t.ppf(.975,n-1)*x.std()/np.sqrt(n))
    return dict(out,mean=float(x.mean()),interval95=[float(x.mean()-delta),float(x.mean()+delta)],
                assumption='Independent observations or independent matched pairs, approximately normal means. First minus second for paired data.')

def execute(name,arg,e,pages,df):
    if name in DATA:return compute(name,arg,df)
    docs={k:(v.get('excerpt','') if isinstance(v,dict) and 'excerpt' in v else v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)) for k,v in e.items() if not re.fullmatch('T[0-9]+',k)}
    if name=='sources':return {k:len(t) if t!='METADATA ONLY' else 0 for k,t in docs.items()}
    if name=='terms':return tokens(docs[arg]).most_common(10)
    if name in ('overlap','differences'):
        a,b=[set(dict(tokens(docs[k.strip()]).most_common(35))) for k in arg.split(',')]
        if name=='overlap':return sorted(a&b)[:15]
        return [sorted(a-b)[:10],sorted(b-a)[:10]]
    studies={k:v for k,v in e.items() if re.fullmatch('S[0-9]+',k)}
    if name=='years':return dict(Counter(v['year'] for v in studies.values()))
    if name=='themes':
        ids=[k for k in studies if docs[k]!='METADATA ONLY']
        if len(ids)<3:raise ValueError()
        from sklearn.cluster import KMeans
        x=TfidfVectorizer(stop_words='english').fit_transform([docs[k] for k in ids])
        labels=KMeans(n_clusters=min(4,len(ids)-1),n_init=3,random_state=0).fit_predict(x)
        return {k:int(v) for k,v in zip(ids,labels)}
    if name=='coverage':return {w.strip():sum(w.strip().lower() in v.lower() for v in docs.values()) for w in arg.split(',')[:5] if w.strip()}
    if name in ('quote','concordance'):
        if not arg:return []
        return [(k,t[max(0,i-70):i+len(arg)+70]) for k,t in docs.items() if (i:=t.lower().find(arg.lower()))>=0][:4]
    if name=='methods':arg+=' methods sample study design analysis participants protocol'
    if name=='limitations':arg+=' limitations uncertainty bias limitations confounding missing'
    if name=='numbers':
        return [(k,s[:260]) for k,t in docs.items() for s in re.split(r'(?<=[.!?])\s+',t) if re.search(r'\d',s) and arg.lower() in s.lower()][:5]
    if name not in ('pages','find','compare','methods','limitations'):raise ValueError()
    out=[]
    for k,t,score in rank(arg,chunks(pages) if name=='pages' else docs.items()):
        if name=='compare':out.append((k,round(score,4)));continue
        i=max(0,t.lower().find(arg.lower())-80)
        out.append((k,t[i:i+370]))
    return out

def costs(r):
    out={}
    for side,key in [('Single','General'),('Council','Chair')]:
        if side not in r['usage']:continue
        groups=[v for k,v in r['usage'].items() if k==side or k.endswith(' '+key) or (side=='Council' and k.startswith('Follow-up '))]
        out[side]={k:round(sum(v[k] or 0 for v in groups),8) for k in ('calls','seconds','tokens','usd')}
    return out
