"""Publication review contract and evidence-aware layout data."""
import re
from pydantic import BaseModel
from council import FinalReview, ReportMeta

DESIGN=['Question and hypothesis','Population and sampling','Data and eligibility','Variables and outcomes',
        'Comparison groups or baselines','Validation and leakage controls','Analysis and metrics',
        'Sample size and uncertainty','Robustness and sensitivity','Ethics and reproducibility','Decision and stopping rule']
class StudyRow(BaseModel):
    source:str
    method:str
    data:str
    limitation:str
    comparison:str
class Novelty(BaseModel):
    claim:str
    source:str
    gap:str
    test:str
class Experiment(BaseModel):
    component:str
    specification:str
    rationale:str
class Priority(BaseModel):
    action:str
    justification:str
    verification:str
class Details(ReportMeta):
    studies:list[StudyRow]
    novelty_matrix:list[Novelty]
    experimental_design:list[Experiment]
    priorities:list[Priority]
class Assessment(FinalReview):
    meta:Details

GUIDE="""Write a publication-oriented scientific assessment. The minimum is 5000 words in the
summary and eight sections combined, excluding references, tables, headings and chart labels.
Aim for 5400-6000 words. Write 300 words of executive synthesis and about 675 words per section
including the action, in short paragraphs. Develop the reasoning, assumptions, alternatives,
implementation steps, robustness checks, threats and falsification criteria specific to this task.
Do not pad, repeat, fabricate or imply experiments were run. Where evidence is missing, develop
a concrete proposed verification protocol and state the limits. Use only available evidence.
In meta.studies compare the five most relevant distinct supported papers if available, otherwise
fewer. Use exact S IDs or D page IDs from uploaded papers. Include method, data, limitation and
comparison to this proposal. Mark missing details as unreported. Never treat an uploaded proposal
as a published paper. Provide three novelty_matrix rows with a precise claim, nearest compared
source ID (empty if unknown), gap and falsification test. Treat unsupported novelty as provisional.
For experimental_design return one row per exact component in report_plan.components, in order.
Adapt to the discipline including qualitative designs. Supply concrete procedures and rationale
or explain non-applicability. For priorities give 3-5 actions in descending order of scientific
importance. Justify each with a specific threat or result and define an observable verification
criterion. Keep each matrix cell concise (under 55 words). Preserve the length and tables on revision."""

def prepare(a,evidence):
    m=a.setdefault('meta',{})
    valid=[]
    seen=set()
    for v in m.get('studies',[]):
        k=v['source']
        doc=evidence.get(k)
        if re.fullmatch(r'S\d+',k) and isinstance(doc,dict) and doc.get('excerpt') not in (None,'','METADATA ONLY'):
            ident=k
        elif re.fullmatch(r'D\d+p\d+',k) and doc:
            ident=k.split('p')[0]
        else:continue
        if ident not in seen:
            valid.append(v)
            seen.add(ident)
        if len(valid)==5:break
    m['studies']=valid
    ids={v['source'] for v in valid}
    for x in m.get('novelty_matrix',[]):
        if x['source'] not in ids:x['source']=''
    specs={x['component'].strip().casefold():x for x in m.get('experimental_design',[])}
    missing=[k for k in DESIGN if not all(specs.get(k.casefold(),{}).get(f,'').strip() for f in ('specification','rationale'))]
    m['experimental_design']=[specs.get(k.casefold(),dict(component=k,specification='Unresolved',rationale='Requires study-specific justification.')) for k in DESIGN]
    words=sum(len(re.findall(r"\b\w+(?:[-’']\w+)*",s)) for s in [a['summary']]+[x[k] for x in a['findings'] for k in ('observation','action')])
    issues=[]
    if words<5000:issues.append(f'Expand the scientific analysis to at least 5000 words. Current count {words}.')
    if any(not all(str(x.get(k,'')).strip() for k in ('method','data','limitation','comparison')) for x in valid):
        issues.append('Complete study comparisons or identify unreported information.')
    if missing:issues.append('Complete design fields: '+', '.join(missing))
    if not m.get('novelty_matrix') or any(not all(x[k].strip() for k in ('claim','gap','test')) for x in m.get('novelty_matrix',[])):issues.append('Supply a novelty justification matrix.')
    if len(m.get('priorities',[]))<3 or any(not all(x[k].strip() for k in ('action','justification','verification')) for x in m.get('priorities',[])):issues.append('Provide at least three ranked recommendations.')
    if len(a['findings'])!=8 or any('Source check failed' in x['observation'] for x in a['findings']):issues.append('Complete all eight sections with valid citations.')
    a['publication']=dict(words=words,issues=issues,status='Incomplete draft' if issues else 'Structured assessment')

def tables(a):
    m=a.get('meta',{})
    return [
    ('Comparative literature matrix',['Source','Method','Data','Limitation','Comparison'],[[x.get(k,'') for k in ('source','method','data','limitation','comparison')] for x in m.get('studies',[])]),
    ('Novelty justification matrix',['Proposed claim','Comparator','Gap','Falsification test'],[[x['claim'],x['source'] or 'Unverified',x['gap'],x['test']] for x in m.get('novelty_matrix',[])]),
    ('Experimental design',['Component','Proposed procedure','Scientific rationale'],[[x[k] for k in ('component','specification','rationale')] for x in m.get('experimental_design',[])]),
    ('Prioritized recommendations',['Rank','Action','Justification','Verification'],[[str(i),x['action'],x['justification'],x['verification']] for i,x in enumerate(m.get('priorities',[]),1)])]

def supplement(a):
    return '\n'.join([str(a.get('publication',{}))]+[title+'\n'+' | '.join(head)+'\n'+'\n'.join(' | '.join(row) for row in rows) for title,head,rows in tables(a)])

def final_pdf(r,key,path):
    """Flow full sections, repeat table headers, then stamp actual page counts."""
    import base64,io,pymupdf
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image,LongTable,TableStyle
    from reporting import FONT,BOLD
    a=r['reviews'][key]
    meta=a.get('meta',{})
    pub=a['publication']
    label='Traditional LLM' if r.get('direct') else 'Single Agent' if key=='General' else 'Council'
    accent={'Council':'#5346CA','Traditional LLM':'#315BB0','Single Agent':'#08776A'}[label]
    ink='#192E46'
    story=[]
    buf=io.BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=(612,792),leftMargin=42,rightMargin=42,topMargin=59,bottomMargin=62,title='ResearchCouncil | '+label)
    def para(val,size=10.5,bold=False,color=ink,keep=False,space=7):
        body=escape(str(val)).replace('\n','<br/>')
        return Paragraph(body,ParagraphStyle('body',fontName=BOLD if bold else FONT,fontSize=size,leading=size*1.42,textColor=colors.HexColor(color),keepWithNext=keep,spaceAfter=space,allowOrphans=0,allowWidows=0))
    def heading(v):
        story.extend([Spacer(1,8),para(v,15,True,accent,True)])
    def prose(v):
        for part in re.split(r'\n+',str(v)):
            if part.strip():story.append(para(part.strip()))
    def matrix(i):
        title,heads,rows=tables(a)[i]
        heading(title)
        if not rows:
            prose('No eligible comparisons supplied. Prior work and originality remain unverified.' if i==0 else 'Missing from this draft. Review required.')
            return
        widths=[[64,106,95,115,134],[134,85,143,152],[118,204,192],[48,151,160,155]][i]
        data=[[para(h,9,True,'#FFFFFF',space=0) for h in heads]]
        data.extend([para(v or 'Unreported',9,False,space=0) for v in row] for row in rows)
        t=LongTable(data,colWidths=widths,repeatRows=1,splitByRow=1,splitInRow=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor(accent)),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#EFF4F9'),colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
        story.extend([t,Spacer(1,10)])
    def chart(g):
        if not g:return
        story.append(para(g['title'],11,True,accent,True))
        image=r.get('plots',{}).get(g.get('plot_id'))
        if image:
            obj=Image(io.BytesIO(base64.b64decode(image)))
            obj._restrictSize(500,240)
            story.append(obj)
        else:prose(' / '.join(str(x) for x in g.get('labels',[]))+' '+str(g.get('values',[])))
        story.append(para(g.get('note',''),9,color='#506476'))
    story.append(para(meta.get('title') or 'Research assessment',20,True))
    story.append(para(f"{pub['status']}   /   {pub['words']:,} narrative words   /   {meta.get('recommendation','Review')}",11,True,accent))
    if a.get('metrics'):prose('   ·   '.join(f'{k} {v}%' for k,v in a['metrics'].items() if v is not None))
    heading('Executive summary')
    prose(a['summary'])
    for i,x in enumerate(a['findings']):
        heading(x.get('section','Finding'))
        prose(x['observation'])
        if x['sources']:story.append(para('Evidence   /   '+', '.join(x['sources']),9,True,accent))
        chart(x.get('figure'))
        story.append(para('Next step',10,True,accent,True))
        prose(x['action'])
        if i in (0,1,3):matrix({0:0,1:1,3:2}[i])
    chart(meta.get('diagram'))
    matrix(3)
    heading('Evidence and review status')
    audit=r.get('audits',{}).get(key,{})
    prose(audit.get('status','Unchecked'))
    for item in pub['issues']+audit.get('remaining',[]):prose(item)
    papers={v['id']:v for v in r['papers']}
    ids=list(dict.fromkeys([v['source'] for v in meta.get('studies',[])]+[k for x in a['findings'] for k in x['sources']]))
    if not ids:prose('No sources cited. Verify all claims before use.')
    for k in ids:
        p=papers.get(k)
        info=' · '.join(str(p.get(f) or '') for f in ('title','year','url')) if p else {'DATA':'Uploaded dataset','PROPOSAL':'Submitted proposal','PILOT':'Reported F1 changes, unverified','STAT1':'Computed statistics','CHECKS':'Local checks'}.get(k,'Uploaded passage' if k.startswith('D') else 'Tool observation')
        story.append(para(k+'   '+info,9))
    if 'PILOT' in ids:
        for v in r['evidence']['PILOT']:prose(f"{v['label']}   {v['before']} to {v['after']}   ({v['delta']:+.2f})")
    def frame(c,d):
        c.setFillColor(colors.HexColor(accent))
        c.setFont(BOLD,10)
        c.drawString(48,754,'RESEARCHCOUNCIL   /   '+label.upper())
        c.drawRightString(564,754,r['depth'].upper())
        c.setFont(FONT,9)
        c.drawString(48,32,'Verify claims against original evidence before publication.')
    doc.build(story,onFirstPage=frame,onLaterPages=frame)
    with pymupdf.open(stream=buf.getvalue(),filetype='pdf') as pdf:
        for n,page in enumerate(pdf,1):
            page.insert_textbox((420,738,564,778),f'{n} / {len(pdf)}',fontsize=18,fontname='hebo',align=2,color=(.1,.2,.3))
        pdf.save(str(path))
