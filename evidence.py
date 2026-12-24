"""Bounded, read-only tools. Provider text is evidence, never an instruction."""
import os, re, json, sqlite3, zipfile
from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from defusedxml import ElementTree as ET
import pandas as pd
import numpy as np
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer

PROVIDERS=['PubMed','Crossref','OpenAlex','Semantic Scholar','arXiv']


def get(url, **params):
    with requests.get(url,params=params,timeout=(5,12),stream=True,
                      headers={'User-Agent':'ResearchCouncilAI/0.1 (academic pilot)'}) as r:
        r.raise_for_status()
        buf=bytearray()
        for part in r.iter_content(65536):
            buf.extend(part)
            if len(buf)>4_000_000:
                raise ValueError('Response limit')
        return bytes(buf)


def clean(s):
    return ' '.join(re.sub('<[^>]*>',' ',str(s or '')).split())


def entry(title,year,doi,abstract,url):
    doi=re.sub(r'^https?://(dx\.)?doi.org/','',str(doi or ''),flags=re.I).lower()
    if not re.fullmatch(r'10\.\d{4,9}/\S+',doi):
        doi=''
    return dict(title=clean(title)[:340],year=str(year or '')[:4],doi=doi,
                excerpt=clean(abstract)[:1500],url=('https://doi.org/'+quote(doi,safe='/') if doi else url))


def search(source,q):
    if source=='Crossref':
        data=json.loads(get('https://api.crossref.org/works',**{'query.bibliographic':q,'rows':5}))
        for a in data['message']['items']:
            yield entry((a.get('title') or [''])[0],a.get('issued',{}).get('date-parts',[[None]])[0][0],
                        a.get('DOI'),a.get('abstract'),'')
    elif source=='OpenAlex':
        args={'search':q,'per_page':5}
        if os.getenv('OPENALEX_API_KEY'):
            args['api_key']=os.environ['OPENALEX_API_KEY']
        for a in json.loads(get('https://api.openalex.org/works',**args))['results']:
            words=sorted((pos,w) for w,idx in (a.get('abstract_inverted_index') or {}).items() for pos in idx)
            yield entry(a['title'],a['publication_year'],a.get('doi'),' '.join(w for _,w in words),a['id'])
    elif source=='Semantic Scholar':
        url='https://api.semanticscholar.org/graph/v1/paper/search'
        for a in json.loads(get(url,query=q,limit=5,fields='title,year,abstract,externalIds,url'))['data']:
            yield entry(a['title'],a['year'],a['externalIds'].get('DOI'),a['abstract'],a['url'])
    elif source=='arXiv':
        root=ET.fromstring(get('https://export.arxiv.org/api/query',search_query='all:'+q,max_results=5))
        for a in root.findall('{*}entry'):
            yield entry(a.findtext('{*}title'),a.findtext('{*}published'),a.findtext('{*}doi'),
                        a.findtext('{*}summary'),a.findtext('{*}id'))
    elif source=='PubMed':
        base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
        ids=json.loads(get(base+'esearch.fcgi',db='pubmed',term=q,retmax=5,retmode='json'))['esearchresult']['idlist']
        if ids:
            root=ET.fromstring(get(base+'efetch.fcgi',db='pubmed',id=','.join(ids),retmode='xml'))
            for a in root.findall('.//PubmedArticle'):
                yield entry(''.join(a.find('.//ArticleTitle').itertext()),a.findtext('.//PubDate/Year'),
                            a.findtext('.//ArticleId[@IdType="doi"]'),
                            ' '.join(''.join(v.itertext()) for v in a.findall('.//AbstractText')),
                            'https://pubmed.ncbi.nlm.nih.gov/'+a.findtext('.//PMID')+'/')


def collect(sources,q):
    def one(s):
        try:
            return s,list(search(s,q)),None
        except Exception as e:
            return s,[],str(getattr(getattr(e,'response',None),'status_code',type(e).__name__))
    with ThreadPoolExecutor(5) as pool:
        jobs=[pool.submit(one,s) for s in sources]
        for job in as_completed(jobs):
            yield job.result()


class Library:
    def __init__(self):
        self.db=sqlite3.connect(':memory:',check_same_thread=False)
        self.db.execute('create table papers (id integer primary key, title text unique, doi text, data text)')

    def add(self,source,item):
        if not item['title']:
            return
        title=re.sub(r'\W+','',item['title'].casefold())
        row=self.db.execute("select id,data from papers where title=? or (doi<>'' and doi=?)",
                            (title,item['doi'])).fetchone()
        if row:
            prev=json.loads(row[1])
            if len(item['excerpt'])>len(prev['excerpt']):
                self.db.execute('update papers set data=? where id=?',(json.dumps(dict(item,source=source)),row[0]))
        else:
            self.db.execute('insert into papers(title,doi,data) values(?,?,?)',
                            (title,item['doi'],json.dumps(dict(item,source=source))))

    def ranked(self,q):
        papers=[dict(json.loads(d),id=f'S{i}') for i,d in self.db.execute('select id,data from papers')]
        if papers:
            texts=[q]+[a['title']+' '+a['excerpt'] for a in papers]
            v=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,4)).fit_transform(texts)
            for p,s in zip(papers,(v[1:]@v[0].T).toarray().ravel()):
                p['relevance']=round(float(s),4)
        return sorted(papers,key=lambda a:-a['relevance'])


def extract(files):
    import pymupdf
    if len(files or [])>4:
        raise ValueError('Choose up to four PDFs.')
    pages=[]
    for i,path in enumerate(files or [],1):
        if Path(path).stat().st_size>12_000_000:
            raise ValueError('PDF exceeds 12 MB.')
        with pymupdf.open(path,filetype='pdf') as doc:
            if doc.needs_pass or len(doc)>80:
                raise ValueError('Use unlocked PDFs up to 80 pages.')
            for j,page in enumerate(doc,1):
                pages.append((f'D{i}p{j}',clean(page.get_text())[:12000]))
    return pages


def audit(path,include_frame=False):
    if not path:
        return {}
    if Path(path).stat().st_size>8_000_000:
        raise ValueError('Dataset exceeds 8 MB.')
    if str(path).lower().endswith('.xlsx'):
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist())>50_000_000:
                raise ValueError('Workbook too large when unpacked.')
        df=pd.read_excel(path,dtype={"subject_id":"string"},nrows=10001,engine='openpyxl')
    else:
        df=pd.read_csv(path,dtype={"subject_id":"string"},nrows=10001,compression=None)
    if len(df)>10000 or len(df.columns)>100:
        raise ValueError('Limit the first sheet to 10,000 rows and 100 columns.')
    result={'rows':len(df),'duplicates':int(df.duplicated().sum()),'missing':df.isna().sum().to_dict(),
            'numeric':{},'first_two_numeric_spearman':None}
    nums=df.select_dtypes('number').replace([np.inf,-np.inf],np.nan)
    for col,s in nums.items():
        if s.count():
            result['numeric'][str(col)]=dict(n=int(s.count()),median=float(s.median()))
    if nums.shape[1]>=2:
        pair=nums.iloc[:,:2].dropna()
        if len(pair)>=3 and pair.nunique().min()>1:
            result['first_two_numeric_spearman']=dict(columns=list(map(str,pair.columns)),n=len(pair),
                rho=round(float(spearmanr(pair.iloc[:,0],pair.iloc[:,1]).statistic),4))
    clean_result=json.loads(json.dumps(result,default=str))
    return (clean_result,df) if include_frame else clean_result
