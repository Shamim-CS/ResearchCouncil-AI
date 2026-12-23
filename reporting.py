"""Local reports. No network access, model calls, or invented quality scores."""
import json, re
from pathlib import Path
from datetime import datetime, timezone
from html import escape

from reportlab.lib import colors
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

def priority(row):
    a,b=row['General'],row['Chair']
    return (-bool(a['quote'] and b['quote']),-abs((a['depth'] or 0)-(b['depth'] or 0)),-bool(a['quote'] or b['quote']))


def digest(r):
    """Only use dimensions scored for both, ordered by their weighted effect."""
    scores=r.get('scores',{})
    weights=r.get('weights',{})
    totals=r.get('totals')
    denom=sum(weights.get(k,1) for k in scores) or 1
    order=[]
    for k,(a,b) in scores.items():
        effect=round(20*(b-a)*weights.get(k,1)/denom,2)
        order.append(dict(key=k,single=a,council=b,effect=effect))
    order.sort(key=lambda d:-abs(d['effect']))
    title='No paired rating'
    if totals:
        delta=round(totals[1]-totals[0],1)
        title=('Equal scores' if delta==0 else
               ('Council' if delta>0 else 'Single agent')+f' leads by {abs(delta):g} points')
    elif r['mode']!='Compare Both':
        title=r['mode']+' review'
    facts=[]
    for role,label in [('General','Single agent'),('Chair','Council')]:
        other='Chair' if role=='General' else 'General'
        unique=next((x for x in r.get('contrasts',[]) if (x[role]['depth'] or 0)>0 and x[other]['depth']==0),None)
        better=next((d for d in order if d['effect']*(1 if role=='Chair' else -1)>0),None)
        if unique: facts.append([label+' only',unique['topic']])
        elif better: facts.append([label+' advantage',better['key']])
        elif totals: facts.append([label,'No higher rating on a scored criterion.'])
    missed=next((x['topic'] for x in r.get('contrasts',[]) if x['General']['depth']==x['Chair']['depth']==0),None)
    if missed:facts.append(['Both missed',missed])
    elif scores:
        low=min(scores,key=lambda k:sum(scores[k]))
        facts.append(['Lowest combined score',low+'  ('+str(scores[low][0])+' and '+str(scores[low][1])+' out of 5)'])
    return dict(title=title,order=order,facts=facts)


def pdf(r,kind,path):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    c=Canvas(str(path),pagesize=(720,540))
    c.setTitle('ResearchCouncil | '+kind)
    navy='#14243B'
    slate='#52647B'
    purple='#5445BD'
    d=r.get('digest') or digest(r)
    def box(x,y,w,h,color):
        c.setFillColor(colors.HexColor(color))
        c.roundRect(x,y,w,h,9,fill=1,stroke=0)
    def txt(x,y,value,size=13,color=navy,bold=False,width=648,lines=1):
        font=BOLD if bold else FONT
        text=' '.join(str(value).split())
        wrapped=simpleSplit(text,font,size,width)
        for i,line in enumerate(wrapped[:lines]):
            if len(wrapped)>lines and i==lines-1:
                line=line.rstrip()
                while line and pdfmetrics.stringWidth(line+'...',font,size)>width:line=line[:-1]
                line+='...'
            c.setFillColor(colors.HexColor(color))
            c.setFont(font,size)
            c.drawString(x,y-i*(size+4),line)
    totals=r.get('totals')
    def page(title):
        box(0,0,720,540,'#F3F6FA')
        txt(32,504,'RESEARCHCOUNCIL    /    '+kind.upper(),11,purple,True)
        txt(32,461,title,23,navy,True)
        txt(32,24,'Single agent in teal    /    Council in purple    /    '+r.get('judge_map','')+'    /    One run',10,slate)
    def usage():
        page('Investigation activity')
        groups=list(r.get('usage',{}).items())
        for j,(key,v) in enumerate(groups[:3]):
            x=32+j*222
            box(x,327,210,105,'#FFFFFF')
            txt(x+12,405,key,13,TEAL if key=='Single' else purple,True)
            txt(x+12,376,f"${v['usd']:.6f}",17,navy,True)
            txt(x+12,345,f"{v['calls']} calls  /  {v['seconds']} s",12,slate)
        txt(32,295,'LATEST EVENTS',11,slate,True)
        for j,event in enumerate(r.get('events',[])[-8:]):
            y=265-j*29
            box(32,y,9,9,purple)
            txt(55,y,event,11,navy,False,625)
        c.showPage()
    if kind=='Scientific' and totals:
        page(d['title'])
        txt(32,425,r['task'],13,slate,False,650,2)
        for j,(name,v,col) in enumerate(zip(['Single agent','Council'],totals,[TEAL,purple])):
            x=193+j*334
            box(x-161,166,320,207,'#FFFFFF')
            c.setLineWidth(12)
            c.setStrokeColor(colors.HexColor('#E8ECF4'))
            c.circle(x,285,65,stroke=1,fill=0)
            c.setStrokeColor(colors.HexColor(col))
            c.arc(x-65,220,x+65,350,90,-3.6*v)
            c.setFillColor(colors.HexColor(col))
            c.setFont(BOLD,26)
            c.drawCentredString(x,282,f'{v:g}')
            c.setFont(FONT,11)
            c.drawCentredString(x,262,'out of 100')
            c.setFont(BOLD,14)
            c.drawCentredString(x,185,name)
        for j,(name,val) in enumerate(d['facts'][:3]):
            x=32+222*j
            txt(x,133,name,11,slate,True,209)
            txt(x,108,val,13,navy,True,199,3)
        c.showPage()
        page('Judge ratings out of five')
        for j,(name,(a,b)) in enumerate(r.get('scores',{}).items()):
            y=407-j*46
            txt(32,y,name,13,navy,True,140)
            txt(175,y,str(r.get('weights',{}).get(name,'-'))+'%',11,slate)
            for offset,v,col in [(6,a,TEAL),(-8,b,purple)]:
                box(240,y+offset,400,9,'#E1E6EF')
                if v:box(240,y+offset,80*v,9,col)
                txt(650,y+offset,v,10,col,True)
        txt(32,48,'Only criteria rated for both answers contribute to the weighted scores.',11,slate)
        c.showPage()
        if r.get('contrasts'):
            page('Which topics did each answer cover?')
            txt(32,425,'Judge assessment',12,slate)
            txt(380,425,'Single agent',12,TEAL,True)
            txt(545,425,'Council',12,purple,True)
            for i,row in enumerate(r['contrasts'][:12]):
                y=396-i*30
                txt(32,y,row['topic'],11,navy,False,320)
                for j,key in enumerate(['General','Chair']):
                    n=row[key]['depth']
                    x=366+165*j
                    box(x,y-6,150,23,{0:'#FCE0E6',1:'#FFF0CC',2:'#DAF1EC',3:'#BEE8DE'}.get(n,'#E1E6EF'))
                    txt(x+12,y,{0:'Absent',1:'Mentioned',2:'Explained',3:'Detailed'}.get(n,'Unknown'),11,navy)
            c.showPage()
        usage()
        if not r.get('contrasts'):
            c.save()
            return
    if kind=='Technical' and r.get('usage'):
        usage()
    if kind=='Scientific' and r.get('contrasts'):
        pairs=sorted(r['contrasts'],key=priority)[:2]
        for page in range(0,len(pairs),2):
            box(0,0,720,540,'#F3F6FA')
            txt(32,504,'RESEARCHCOUNCIL    /    ANSWER COMPARISON',11,purple,True)
            txt(590,504,'Excerpts',11,slate)
            txt(32,464,d['title'],23,navy,True)
            txt(32,437,'Single agent',13,TEAL,True)
            txt(251,437,'Council',13,purple,True)
            txt(470,437,'AI judge',13,navy,True)
            for i,row in enumerate(pairs[page:page+2]):
                y=245-183*i
                box(32,y,656,170,'#FFFFFF')
                txt(46,y+144,row['topic'],14,navy,True,625)
                for j,key in enumerate(['General','Chair']):
                    v=row[key]
                    line='“'+v['quote']+'”' if v['quote'] else ('Marked absent by judge' if v['depth']==0 else 'No verified excerpt')
                    txt(46+j*218,y+117,line,12,navy,False,192,6)
                txt(482,y+117,row['explanation'],12,navy,False,190,6)
            txt(32,28,r.get('judge_map','')+'    /    Selected excerpts. Full answers in Report.    '+r.get('generated','')+'',10,slate)
            c.showPage()
        c.save()
        return
    box(0,0,720,540,'#F3F6FA')
    txt(32,505,'RESEARCHCOUNCIL    /    '+kind.upper(),11,purple,True)
    txt(504,505,r.get('generated',''),10,slate)
    txt(32,457,d['title'] if kind=='Executive' else ('Research findings' if kind=='Scientific' else 'Run summary'),26,navy,True)
    txt(32,426,r['task'],13,slate,False,650,2)
    totals=r.get('totals')
    if kind=='Executive' and totals:
        box(32,270,656,118,'#FFFFFF')
        txt(50,366,'WEIGHTED QUALITY    /    100',10,slate,True)
        for i,(name,v,col) in enumerate(zip(['Single agent','Council'],totals,[TEAL,purple])):
            y=329-36*i
            txt(50,y,name,14,col,True)
            box(187,y-3,406,16,'#E9EDF5')
            if v:box(187,y-3,406*v/100,16,col)
            txt(609,y-1,f'{v:g}',17,col,True)
        for i,(a,b) in enumerate(d['facts'][:3]):
            x=32+222*i
            box(x,142,212,110,'#FFFFFF')
            txt(x+13,228,a,11,[TEAL,purple,slate][i],True,187)
            txt(x+13,203,b,13,navy,True,185,3)
        top=next((v for v in d['order'] if v['effect']),None)
        msg=r.get('reasons',{}).get(top['key']) if top else None
        txt(32,114,'BIGGEST SCORE DIFFERENCE   /   '+top['key'].upper() if top else 'INTERPRETATION',11,purple,True)
        txt(32,91,(r.get('judge_map','')+'  |  '+msg) if msg else 'The scores alone cannot establish which approach will perform better on a new task.',13,navy,False,650,2)
    else:
        reviews=r['reviews']
        if kind=='Technical':
            items=[('Model usage',f"{r['calls']} calls   /   {r['tokens']} reported tokens   /   USD {r['estimated_usd']:.6f} estimated"),
                   ('Evidence',f"{len(r['papers'])} papers retained. {len(r['checks'])} custom checks. {r['rounds']} feedback rounds."),
                   ('Run status',r['events'][-1])]
        else:
            items=list(r.get('checks',{}).items())
            if reviews:
                items=[(label,reviews[k]['summary']) for k,label in [('General','Single agent'),('Chair','Council'),('Evaluator','Judge   /   '+r.get('judge_map',''))] if k in reviews]+items
            if not items:items=[('Evidence',f"{len(r['papers'])} papers retained. {len(r['evidence'])} evidence entries. See Report for details.")]
            if kind=='Executive' and r['mode']=='Compare Both':items.insert(0,('Scoring unavailable',next((v for v in r['events'] if 'evaluation skipped' in v),'Both final answers and a valid judge rating are required.')))
        for i,(name,body) in enumerate(items[:3]):
            y=283-113*i
            box(32,y,656,101,'#FFFFFF')
            txt(49,y+76,name,12,purple,True,620)
            txt(49,y+52,body,13,navy,False,617,3)
    txt(32,24,('Partial run   /   ' if r.get('partial') else '')+r.get('access','')+('   /   One AI assessment' if totals else '')+'   /   Full details in the app',10,slate)
    c.showPage()
    c.save()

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


def final_pdf(r,key,path):
    """Two sections per portrait page, plus a linked source register."""
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    c=Canvas(str(path),pagesize=(612,792))
    title='Single Agent' if key=='General' else 'Council'
    accent=TEAL if key=='General' else '#5346CA'
    ink='#182740'
    muted='#50627A'
    a=r['reviews'][key]
    c.setTitle('ResearchCouncil | '+title)
    def text(x,y,val,size=11,col=ink,bold=False,width=518,limit=1):
        font=BOLD if bold else FONT
        lines=simpleSplit(' '.join(str(val).split()),font,size,width)
        for j,line in enumerate(lines[:limit]):
            suffix='...' if j==limit-1 and len(lines)>limit else ''
            if pdfmetrics.stringWidth(line,font,size)>width:suffix='...'
            while line and pdfmetrics.stringWidth(line+suffix,font,size)>width:line=line[:-1]
            c.setFillColor(colors.HexColor(col))
            c.setFont(font,size)
            c.drawString(x,y-j*(size+4),line+suffix)
    def page(label):
        text(42,750,'RESEARCHCOUNCIL   /   '+title.upper(),11,accent,True)
        text(42,712,label,21,ink,True)
        text(42,25,'AI review  /  Verify claims against originals. Full text in Research Outputs.',9,muted)
        text(545,25,c.getPageNumber(),10,accent,True)
    def chart(fig,y):
        text(44,y,fig['title'],11,accent,True)
        values=fig['values']
        if fig['name']=='confusion':
            for j in range(2):
                text(224+j*174,y-17,'Predicted '+str(j),9,muted,True)
                text(54,y-45-j*35,'Actual '+str(j),10,ink,True)
                for i in range(2):
                    x=161+174*i
                    yy=y-55-j*35
                    c.setFillColor(colors.HexColor('#DDF4EE' if i==j else '#FDE6DC'))
                    c.roundRect(x,yy,169,31,4,fill=1,stroke=0)
                    text(x+7,yy+11,fig['labels'][2*j+i],9,ink)
                    text(x+121,yy+10,values[2*j+i],11,ink,True,45)
            text(44,y-106,fig['note'],9,muted,False,510,2)
            return
        m=100 if fig['name']=='recall' else max(1,max(values))
        for i,(name,v) in enumerate(zip(fig['labels'],values)):
            yy=y-18-15*i
            text(44,yy,name,9,muted,False,132)
            for width,color in [(325,'#E7EBF5'),(325*v/m,accent)]:
                c.setFillColor(colors.HexColor(color))
                c.rect(180,yy,width,8,stroke=0,fill=1)
            text(515,yy,v,9,ink,True,53)
        text(44,y-117,fig['note'],9,muted,False,510,2)
    items=a['findings']
    for start in range(0,max(1,len(items[:8])),2):
        page('Executive summary' if not start else ['','Study design','Results and risks','Research direction'][start//2])
        text(42,683,a['summary'] if not start else r['task'],11,muted,False,520,5)
        for j,item in enumerate(items[start:start+2]):
            y=590-273*j
            text(42,y,item.get('section','Finding'),15,accent,True)
            text(42,y-23,item['observation']+' '+item['action'],10,ink,False,520,6)
            text(42,y-111,'Sources  /  '+(', '.join(item['sources']) or 'No linked source'),9,muted)
            if item.get('figure'):chart(item['figure'],y-133)
        c.showPage()
    refs=list(dict.fromkeys(k for x in items for k in x['sources']))
    if refs:
        page('References')
        papers={p['id']:p for p in r['papers']}
        step=min(50,624/len(refs))
        for i,k in enumerate(refs):
            yy=673-step*i
            src=papers.get(k,{})
            label=src.get('title') or {'CHECKS':'Local audit checks','DATA':'Submitted dataset'}.get(k,'Uploaded PDF excerpt')
            text(42,yy,k,9,accent,True,70)
            text(116,yy,label,9,ink,False,450,2 if step>=30 else 1)
            url=src.get('url','')
            if re.match('^https?://',url or '',re.I):c.linkURL(url,(115,yy-step+11,567,yy+10),relative=0)
        c.showPage()
    c.save()
