"""Local evidence tools. Never infer a comparison direction from an unlabeled pair."""
from decimal import Decimal
import re, json

VALUE=r'(?:0?\.\d{1,6}|1\.0+)'
PAIR=re.compile(r'(?P<label>[A-Za-z][A-Za-z0-9 -]{1,64}?)\s+from\s+(?P<a>'+VALUE+r')\s+to\s+(?P<b>'+VALUE+r')(?![\d%])',re.I)
REVERSE=re.compile(r'(?P<label>[A-Za-z][A-Za-z0-9 -]{1,55}?)\s*,?\s*(?:the )?(?:paper.s prompt|baseline|original method) (?:is |was )?(?:still )?(?:ahead|better)\s*\((?P<a>'+VALUE+r') vs\.? (?P<b>'+VALUE+r')\)',re.I)

def pairs(text,pages):
    rows=[]
    for src,raw in [('Proposal',text),*pages]:
        raw=' '.join(raw.split())
        if not re.search(r'\b(?:macro[- ]?)?F1\b',raw,re.I):continue
        for sentence in re.split(r'(?<=[.!?])\s+|\s+(?:but|while|whereas)\s+',raw):
            if re.search(r'\b(?:threshold|duration|rate|price|cost|temperature|prevalence|time|weight|parameter|learning rate)\b',sentence,re.I):continue
            if re.search(r'\b(?:range|ranges|between|target|expected|hypothetical|could|would|aim|hope|accuracy|precision|recall|AUC)\b',sentence,re.I):continue
            for pattern in (PAIR,REVERSE):
                for m in pattern.finditer(sentence):
                    label=re.split(r'\b(?:raised|increased|improved|reduced|lowered|decreased|and|on|for)\s+',m['label'],flags=re.I)[-1].strip()
                    if label.lower() in ('fell','rose','decreased','increased') and rows and rows[-1]['source']==src:label=rows[-1]['label']+' (second comparison)'
                    if not label or len(label)>45 or label.lower() in ('scored','varied','was','of','is','scores','the score'):continue
                    if pattern==PAIR and not re.search(r'\b(?:raised|increased|improved|reduced|lowered|decreased|baseline|rose|fell|changed)\b',sentence,re.I):continue
                    a,b=map(Decimal,m.group('a','b'))
                    if pattern==REVERSE and a<=b:continue
                    if pattern==PAIR and ((b<a and re.search(r'raised|increased|improved|rose',sentence,re.I)) or (b>a and re.search(r'fell|reduced|decreased|lowered',sentence,re.I))):continue
                    row=dict(label=label,source=src,before=float(a),after=float(b),delta=float(b-a),passage=m.group())
                    if row not in rows:rows.append(row)
                    if len(rows)==6:return rows
    return rows

def comparison(rows):
    return dict(name='reported',title='Reported F1 changes',section=4,
                labels=[v['label'] for v in rows],values=[v['delta'] for v in rows],
                note='Reported, unverified. '+ ' · '.join(f"{v['before']:g} → {v['after']:g} ({v['source']})" for v in rows))

def public(q):
    q=' '.join(q.split())
    return q if re.fullmatch(r'[A-Za-z][A-Za-z0-9 -]{2,100}',q) and not re.search(r'\d{5}|https?|www\b',q,re.I) else ''

def studies(e):
    return {k for k,v in e.items() if re.fullmatch('S[0-9]+',k) and v.get('excerpt') not in ('METADATA ONLY',None,'')}

def flags(a,e):
    issues=[]
    if not studies(e):issues.append('No linked study excerpts. Originality remains unverified.')
    if studies(e) and not a.get('meta',{}).get('studies'):issues.append('Compare the closest relevant study or explain why none applies.')
    parts=[('Summary',a['summary'],list(e))]+[(f.get('section','Finding'),f['observation'],f['sources']) for f in a['findings']]
    for section,s,ids in parts:
        if re.search(r'\b(?:first ever|first study|proves causality|statistically significant|guarantees privacy)\b',s,re.I):
            issues.append('Check strong claims in '+section+' against direct evidence.')
        if any(k.startswith('S') and k[1:].isdigit() and k not in studies(e) for k in ids):
            issues.append('Metadata cannot substantiate '+section+'.')
        support=json.dumps([e[i] for i in ids if i in e],ensure_ascii=False)
        nums={Decimal(x) for x in re.findall(r'(?<![\w.])-?\d+(?:\.\d+)?',support)}
        for x in re.findall(r'(?<![\w.])[-−+]?\d+\.\d+',s):
            value=Decimal(x.replace('−','-'))
            magnitude=abs(value) in {abs(Decimal(str(v['delta']))) for v in e.get('PILOT',[])} and 'PILOT' in ids and re.search('declin|drop|fell|loss|decreas',s,re.I)
            if value not in nums and not magnitude:
                issues.append('Verify '+x+' in '+section+' against its cited source.')
    if 'PILOT' in e:
        for row in e['PILOT']:
            label=re.escape(row['label'])
            for section,s,ids in parts:
                for m in re.finditer(label+r'\s+(?:reached|was|ended at|rose to|fell to|improved to)\s+(\d+\.\d+)',s,re.I):
                    if Decimal(m.group(1))!=Decimal(str(row['after'])):issues.append('Check '+row['label']+' final value in '+section+'.')
        findings=[x for x in a['findings'] if 'PILOT' in x['sources']]
        if not findings:issues.append('Interpret reported comparisons and cite PILOT.')
        if any(v['delta']<0 for v in e['PILOT']) and not re.search('declin|drop|decreas|regress|worse|lower|fell|trade.off|loss|underperform',' '.join(x['observation'] for x in findings),re.I):
            issues.append('Address the decline as well as the gains.')
    return list(dict.fromkeys(issues))[:10]

def track(reviews):
    final=reviews.get('Chair',{}).get('findings',[])
    def terms(s):return set(re.findall(r'\b[a-z]{5,}\b',s.lower()))
    result={}
    for role,review in reviews.items():
        if role in ('General','Chair','Evaluator'):continue
        for i,item in enumerate(review['findings']):
            words=terms(item['observation'])
            result[f'{role}-{i+1}']=dict(sources=item['sources'],observation=item['observation'],
                possible_matches=[x.get('section') for x in final if len(words & terms(x['observation']))>=max(2,len(words)*.45)])
    return result

def relevant(item,query):
    """Cheap lexical screen for multi-term searches. Does not certify relevance."""
    def terms(t):
        return {w[:6] for w in re.findall('[a-z]{3,}',t.lower()) if w not in ('and','the','for','with','from','using','study','research','machine','learning')}
    target=terms(query)
    return len(target)<2 or len(target & terms(item['title']+' '+item['excerpt']))>=2

def specialist(flags):
    text=' '.join(flags).lower()
    if any(w in text for w in ('decline','pilot','statistic','stat1','percent')):return 'Statistics'
    if 'closest relevant' in text:return 'Novelty'
    if 'strong claims' in text:return 'Challenge'
    return None
