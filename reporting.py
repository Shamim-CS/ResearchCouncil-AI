"""Local reports. No network access, model calls, or invented quality scores."""
import json, re
from pathlib import Path
from datetime import datetime, timezone
from html import escape

from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, PageBreak, Spacer, Flowable
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

KINDS=['Executive','Scientific','Technical']
FONT,BOLD='Helvetica','Helvetica-Bold'
base=Path('/usr/share/fonts/truetype/dejavu')
if all((base/f).exists() for f in ('DejaVuSans.ttf','DejaVuSans-Bold.ttf')):
    FONT,BOLD='RCRegular','RCBold'
    for font,name in [(FONT,'DejaVuSans.ttf'),(BOLD,'DejaVuSans-Bold.ttf')]:
        pdfmetrics.registerFont(TTFont(font,str(base/name)))
INK='#142E40'
TEAL='#08776A'
BLUE='#315BB0'
GREY='#506476'
RULES={
    'Prior studies':r'literature|prior (?:work|research|studies)|existing stud|previous|related work',
    'Novelty':r'novel|overlap|originality|research gap|underexplored|differentiat',
    'Dataset':r'dataset|data set|repository|OULAD|OpenML',
    'Methods and risks':r'method|weakness|limitation|bias|leakage|confound|calibrat|risk',
    'Contributions':r'contribution|deliverable',
    'Evaluation':r'metric|validation|evaluat|Brier|concordance|AUROC|accuracy',
    'Pilot':r'pilot|experiment|stopping rule',
    'Fairness':r'fairness|equity|subgroup|disparit',
}
METRICS=[('Calls','calls'),('Reported tokens','tokens'),('Seconds','seconds'),('Estimated USD','usd')]

def short(x,n=230):
    s=' '.join(str(x).split())
    return s if len(s)<=n else s[:n-1]+'…'

def number(v,k):
    if v is None: return '—'
    if k=='usd': return f'${v:.7f}'
    return f'{v:,}'

def analyze(r):
    reviews=r['reviews']
    left=reviews.get('General')
    right=reviews.get('Chair')
    def fields(x):
        if not x: return [],set()
        return ([x['summary']]+[f['observation']+' '+f['action'] for f in x['findings']],
                {i for f in x['findings'] for i in f['sources']})
    a,sa=fields(left)
    b,sb=fields(right)
    rows=[]
    for name,k in METRICS:
        x,y=[r['usage'].get(side,{}).get(k) for side in ('Single','Council')]
        rows.append([name,number(x,k),number(y,k),f'{y/x:.2f}x' if x and y is not None else '—'])
    paired=bool(left and right)
    def cite(ids): return ', '.join(sorted(ids)) or 'None'
    def match(pattern,lines):
        if not lines:return 'No answer'
        return 'Mentioned' if any(re.search(pattern,t,re.I) for t in lines) else 'No match'
    topics=[[n,match(p,a),match(p,b)] for n,p in RULES.items() if re.search(p,r.get('task',''),re.I) or any(re.search(p,x,re.I) for x in a+b)]
    # Specific vocabulary highlights complement broad topic matches.
    markers={}
    if paired:
        for label,pattern in {'Brier score':r'Brier','OULAD':r'OULAD|Open University Learning Analytics',
                'Pilot':r'pilot','Ablation':r'ablation','Calibration':r'calibrat','Survival analysis':r'survival',
                'Concordance':r'concordance','Randomization':r'randomi[sz]','Leakage':r'leakage',
                'External validation':r'external validation','Confidence intervals':r'confidence interval'}.items():
            hits=[next((short(t[max(0,m.start()-68):],180) for t in lines if (m:=re.search(pattern,t,re.I))),'—') for lines in [a,b]]
            if hits!=['—','—']:markers[label]=hits
    terms={'Single only':[], 'Shared':[], 'Council only':[]}
    if paired:
        for n,x,y in topics:
            if x==y=='Mentioned':terms['Shared'].append(n)
            elif x!=y:terms['Single only' if x=='Mentioned' else 'Council only'].append(n)
    if paired:
        verdict=f"Council / single ratios for cost, tokens and time were {rows[3][3]}, {rows[1][3]} and {rows[2][3]}. The answers share {len(sa&sb)} cited IDs. These ratios do not measure scientific quality."
    else: verdict='No paired verdict. A comparison requires both the Single Agent and Meta-Reviewer to finish.'
    return dict(markers=markers,metrics=rows,topics=topics,paired=paired,verdict=verdict,terms=terms,
                citations=[cite(sa-sb),cite(sa&sb),cite(sb-sa)] if paired else [],
                linked=[cite(sa) if left else '—',cite(sb) if right else '—'])

NOTE='Keyword matches in final answers only. A mention does not establish fulfillment, accuracy or novelty. Check requested counts and read linked sources.'
def benchmark(r):
    a=r['comparison']
    def table(headers,rows):
        return '<table style="width:100%;text-align:left">'+''.join('<tr>'+''.join('<td style="padding:6px;border-bottom:1px solid #bdcacc">'+escape(v)+'</td>' for v in row)+'</tr>' for row in [headers]+rows)+'</table>'
    h='<div class="rc"><h2>Cost and evidence</h2><p>'+a['verdict']+'</p>'
    h+=table(['Metric','Single','Council','Ratio'],a['metrics'])
    if a['paired']:
        h+='<h3>Overlap in final answers</h3>'+table(list(a['terms']),[[', '.join(v) or '—' for v in a['terms'].values()],a['citations']])
    h+='<h3>Request coverage signals</h3><p>'+NOTE+'</p>'+table(['Topic','Single','Chair'],a['topics'])
    if a['markers']:
        h+='<details><summary>Compare specific mentions in context</summary>'+table(['Term','Single','Chair'],[[k]+v for k,v in a['markers'].items()])+'</details>'
    if r.get('judge_map'): h+='<p>Optional AI review · '+escape(r['judge_map'])+'</p>'
    return h+'</div>'

def para(s,size=10,bold=False,color=INK,space=6,link=None):
    t=escape(re.sub(r'[\x00-\x08\x0b-\x1f]',' ',str(s)))
    if link and re.match(r'^https?://[a-zA-Z0-9.-]+/',link) and not re.search(r'[\s<>"]',link):
        t=f'<link href="{escape(link,quote=True)}" color="{BLUE}">{t}</link>'
    style=ParagraphStyle('body',fontName=BOLD if bold else FONT,fontSize=size,leading=size*1.42,
                         textColor=colors.HexColor(color),spaceAfter=space,keepWithNext=size>=13)
    return Paragraph(t,style)

def grid(headers,rows,widths):
    values=[[para(x,8.5,i==0,'#FFFFFF' if not i else INK,0) for x in row] for i,row in enumerate([headers]+rows)]
    return Table(values,colWidths=widths,repeatRows=1,splitInRow=1,style=TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor(INK)),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#EDF4F4'),colors.white]),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))

class Bars(Flowable):
    def __init__(self,r):
        super().__init__()
        self.width,self.height=504,118
        self.usage=r['usage']
    def draw(self):
        c=self.canv
        for j,(name,k) in enumerate(METRICS):
            y=96-j*26
            c.setFillColor(colors.HexColor(INK))
            c.setFont(BOLD,9)
            c.drawString(0,y,name)
            vals=[self.usage.get(side,{}).get(k) or 0 for side in ('Single','Council')]
            for i,val in enumerate(vals):
                c.setFillColor(colors.HexColor([BLUE,TEAL][i]))
                c.rect(118,y+5-i*9,370*val/(max(vals) or 1),6,stroke=0,fill=1)

class ScoreBars(Flowable):
    """Fixed scale for both answers, including zero ratings."""
    def __init__(self,r):
        super().__init__()
        self.r=r
        self.width,self.height=504,25*len(r['scores'])+24

    def draw(self):
        c=self.canv
        c.setFont(BOLD,9)
        for x,label in [(0,'Dimension'),(146,'Weight'),(208,'Single agent'),(366,'Council')]:
            c.drawString(x,self.height-12,label)
        for i,(name,values) in enumerate(self.r['scores'].items()):
            y=self.height-32-25*i
            c.setFillColor(colors.HexColor(INK))
            c.drawString(0,y,name)
            c.drawString(146,y,str(self.r['weights'][name])+'%')
            for j,(x,v) in enumerate(zip([208,366],values)):
                c.setFillColor(colors.HexColor('#E8ECF3'))
                c.roundRect(x,y-1,102,9,3,stroke=0,fill=1)
                c.setFillColor(colors.HexColor([TEAL,'#5146D6'][j]))
                if v:c.roundRect(x,y-1,102*v/5,9,3,stroke=0,fill=1)
                c.drawString(x+112,y,str(v))


def pdf(r,kind,path):
    a=r['comparison']
    story=[]
    add=story.append
    def heading(x):add(para(x,15,True,TEAL,7))
    def title(x):add(para(x,22,True,INK,10))
    def gap():add(Spacer(1,12))
    def page():add(PageBreak())
    def performance():
        add(grid(['Metric','Single','Council','Council / single'],a['metrics'],[135,115,115,139]))
        gap()
        if a['paired'] and not (kind=='Executive' and r.get('scores')):
            add(para('Blue / upper = Single     •     Teal / lower = Council     •     Each row has its own scale',9,False,GREY))
            add(Bars(r))
        add(para('Group time excludes initial retrieval. Calls and token budgets may differ. Estimates exclude external fees. Missing readings appear as a dash.',9,False,GREY))
    def findings(role):
        x=r['reviews'][role]
        heading(role if role!='General' else 'Single Agent')
        add(para(x['summary']))
        for j,f in enumerate(x['findings'],1):
            add(para(str(j)+'   '+f['observation'],10,True))
            add(para('Next step   '+f['action']))
            add(para('Sources   '+(', '.join(f['sources']) or 'No reference attached'),9,False,TEAL))
        gap()
    def decorate(c,doc):
        c.setTitle('ResearchCouncil AI | '+kind)
        c.setFillColor(colors.HexColor(TEAL))
        c.rect(0,787,612,5,fill=1,stroke=0)
        c.setFont(BOLD,10)
        c.drawString(48,754,'RESEARCHCOUNCIL   /   '+kind.upper())
        c.setFont(FONT,9)
        c.drawRightString(564,754,r['generated']+'   •   '+('Partial' if r['partial'] else 'Complete'))
        c.setStrokeColor(colors.HexColor('#C5D5D7'))
        c.line(48,46,564,46)
        c.setFillColor(colors.HexColor(GREY))
        c.drawString(48,28,short(r['model'],45)+'   /   '+r['depth']+'   /   '+r['mode'])
        c.drawRightString(564,28,str(doc.page))
    if kind=='Executive':
        title('Investigation brief')
        add(para(short(r['task'],360)))
        if r.get('scores'):
            heading('Blind rubric   /   0 to 5')
            if r.get('totals'):
                add(para('Weighted points out of 100   /   Single %s    Council %s' % tuple(r['totals'])))
            add(ScoreBars(r))
        add(para(r.get('access',''),9))
        heading('Resource use')
        performance()
        if not r.get('scores'):add(para(a['verdict'],10,True))
        add(para(f"Total estimated USD {r['estimated_usd']:.7f} across {r['calls']} calls. {len(r['papers'])} external records retained."))
        if r['partial']:add(para(short(r['events'][-1],140),9,True))
        page()
        title('What the reviewers said')
        for key,label in [('General','Single Agent'),('Chair','Council decision'),('Evaluator','Optional AI assessment')]:
            if key in r['reviews']:
                heading(label)
                if key=='Evaluator':add(para(r['judge_map'],9))
                add(para(short(r['reviews'][key]['summary'],205 if 'Evaluator' in r['reviews'] else 310)))
        if a['markers']:
            heading('Specific mentions')
            for title_,idx in [('Single only',0),('Council only',1)]:
                vals=[k for k,v in a['markers'].items() if v[idx]!='—' and v[1-idx]=='—']
                add(para(title_+'    '+(', '.join(vals) or 'No unique terms detected'),9))
        if not any(k in r['reviews'] for k in ('General','Chair')):
            add(para('No final model answer. Inspect the evidence and activity log.'))
        heading('Evidence and coverage')
        add(para('Single   '+a['linked'][0]+'     /     Council   '+a['linked'][1],9))
        if a['paired'] and a['topics']:
            add(grid(['Topic','Single','Chair'],a['topics'],[190,157,157]))
            gap()
        add(para(NOTE,9,False,GREY))
    elif kind=='Scientific':
        title('Scientific review')
        if r.get('totals'):
            heading('Blind assessment   /   '+r['judge_map'])
            add(para('Single %s    Council %s    /    100. Unscored dimensions excluded from both totals.' % tuple(r['totals'])))
            for name,values in r['scores'].items():
                add(para(f"{name} ({r['weights'][name]}%)    Single {values[0]}    Council {values[1]}",10,True))
                add(para(r['reasons'].get(name,'')))
            for row in r['contrasts']:
                heading(row['topic'])
                add(para(row['explanation']))
                for key,label in [('General','Single'),('Chair','Council')]:
                    if row[key]['quote']:add(para(label+'    '+row[key]['quote'],9))
            page()
        if r.get('checks'):
            heading(r['access'])
            for name,detail in r['checks'].items():add(para(name+' - '+detail))
        heading('Original request')
        add(para(r['task']))
        heading('Comparison')
        add(para(a['verdict']))
        performance()
        page()
        title('Coverage and evidence')
        add(para(NOTE))
        if a['topics']:add(grid(['Topic','Single','Chair'],a['topics'],[190,157,157]))
        if a['paired']:
            gap()
            heading('Topic and citation overlap')
            add(grid(list(a['terms']),[[', '.join(v) or '—' for v in a['terms'].values()],a['citations']],[168]*3))
        gap()
        heading('Scientific checks for the reader')
        add(para('Check each novelty claim against the closest study. Confirm target timing and dataset availability. Compare the proposed baselines, metrics and stopping criteria. Count distinct testable contributions against the original request.'))
        if a['markers']:
            page()
            title('Specific mentions')
            add(para('Excerpts from the first matching finding or summary. A dash means no keyword hit. Terms can appear in different contexts.'))
            add(grid(['Term','Single','Chair'],[[k]+v for k,v in a['markers'].items()],[100,202,202]))
        if 'Evaluator' in r['reviews']:
            add(para('Model-assisted judgment, not expert validation. '+r['judge_map'],10,True))
            findings('Evaluator')
        if r['reviews']:
            page()
            title('Final answers and specialist reviews')
            for role in dict.fromkeys(['General','Chair']+list(r['reviews'])):
                if role in r['reviews'] and role!='Evaluator':findings(role)
        page()
        title('Evidence register')
        add(para('An ID confirms that a record was available. It does not verify the claim. Open linked titles to inspect originals.'))
        for item in r['papers']:
            add(para(f"{item['id']}   /   {item.get('year') or 'Undated'}     {item['title']}",10,True,link=item.get('url')))
            add(para(short(item.get('excerpt') or 'Metadata only',350),9,False,GREY))
        for k,v in r['evidence'].items():
            if k.startswith('D') and isinstance(v,str):add(para(k+'   '+v,9))
        if r['audit']:add(para('DATA   '+json.dumps(r['audit'],ensure_ascii=False),9))
        if not r['evidence']:add(para('No evidence entries were supplied.'))
    else:
        title('Execution record')
        add(para('Routes   '+' / '.join(r['routes'])))
        add(para(f"Estimated USD {r['estimated_usd']:.7f} of {r['limits']['budget']:.2f} target. Feedback rounds {r['rounds']}. Rates per million {r['rates_per_million']}."))
        heading('Usage by call')
        rows=[[x['role'],*[str(x[k]) if x[k] is not None else '—' for k in ('input','output','thinking','total')],number(x['estimated_usd'],'usd')] for x in r['ledger']]
        if rows:add(grid(['Role','Input','Output','Thinking','Total','Est. USD'],rows,[120,70,70,70,74,100]))
        else:add(para('No individual call ledger available.'))
        gap()
        performance()
        heading('Activity')
        for e in r['events']:add(para(e,9))
        if r['audit']:
            heading('Data checks')
            add(para(json.dumps(r['audit'],ensure_ascii=False),9))
    SimpleDocTemplate(str(path),pagesize=(612,792),leftMargin=48,rightMargin=48,topMargin=60,bottomMargin=54).build(story,onFirstPage=decorate,onLaterPages=decorate)

def preview(paths,kind):
    import pymupdf
    if not paths or kind not in KINDS:return []
    path=next((x for x in paths if Path(x).name==kind+'.pdf'),None)
    if not path:return []
    with pymupdf.open(path) as doc:
        images=[]
        for i,page in enumerate(doc):
            if i>=12:break
            out=Path(path).with_name(f'{kind}-{i}.png')
            page.get_pixmap(matrix=pymupdf.Matrix(1.45,1.45)).save(str(out))
            images.append(str(out))
        return images
