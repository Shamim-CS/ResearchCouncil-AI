"""ResearchCouncil Studio. Stateless generator, one isolated run per submission."""
import json, os, tempfile, time
from pathlib import Path
from html import escape
import publication, toolbox, research, science, reporting, secrets, live, figures
from evidence import PROVIDERS, Library, collect, extract, audit
from council import RUBRIC, Gemini, context, report, ROLES

NAMES=dict(Auditor='Report quality auditor',Evaluator='Optional AI evaluation',Literature='Literature Researcher',Novelty='Novelty Investigator',
           Methods='Methodology Expert',Statistics='Statistical Analyst',
           Challenge='Adversarial Reviewer',Chair='Meta-Reviewer',General='Single Agent')
MODES=['Multi-Agent','Single Agent','Compare Both','Tools only']
DEPTHS={
    'Quick': dict(papers=5,calls=7,rounds=0,budget=0.03),
    'Standard': dict(papers=20,calls=25,rounds=2,budget=0.20),
    'Deep': dict(papers=40,calls=45,rounds=3,budget=0.40),
}

def estimate(prompt,output,rates):
    return round((prompt*rates[0]+output*rates[1])/1_000_000,9)

def investigate(text, pdfs, dataset, query, providers, mode, model, follow, factory=Gemini, fetch=collect,
                depth='Standard', input_price=None, output_price=None,advanced=False,scope="Council only",allocation=None,direct=False):
    import math
    if depth not in DEPTHS: raise ValueError('Unknown research depth.')
    limits=dict(DEPTHS[depth],**(allocation or {}))
    if model.strip().removeprefix('models/')=='gemini-3.5-flash-lite':
        rates=(0.30,2.50)
    elif mode=='Tools only':
        rates=(0,0)
    else:
        rates=(input_price,output_price)
        if not all(isinstance(v,(int,float)) and math.isfinite(v) and v>0 for v in rates):
            raise ValueError('Provide both paid rates per million tokens for this custom model.')
    text,query=text.strip(),query.strip()
    if not (text or pdfs or dataset) or len(text)>8000:
        raise ValueError('Provide a question (up to 8,000 characters), PDF or dataset.')
    generate=bool(providers and not query and follow and mode!='Tools only')
    if providers and not generate and (not query or len(query)>180):
        raise ValueError('Enter up to 180 public search characters or clear the providers.')
    if mode not in MODES or set(providers)-set(PROVIDERS):
        raise ValueError('Unsupported review settings.')
    if mode!='Tools only' and not model.strip():
        raise ValueError('Choose a Gemini model.')
    if mode=='Tools only' and not (pdfs or dataset or providers):
        raise ValueError('Tools only needs a file or public search. Choose a model mode to review text alone.')
    if scope not in live.SCOPE: raise ValueError('Unknown tool access.')
    start=time.monotonic()
    routes=[k for k,v in zip(['Idea','Documents','Data'],[text,pdfs,dataset]) if v]
    roles=(['Literature','Novelty','Methods'] if text or pdfs or providers else ['Methods'])
    if dataset or text or pdfs: roles.append('Statistics')
    roles+=['Challenge','Chair']
    if depth=='Quick':
        lead='Statistics' if dataset else 'Literature'
        roles=[lead]+([] if mode=='Compare Both' else ['Methods'])+['Challenge','Chair']
    if mode=='Single Agent': roles=[]
    if mode in ('Single Agent','Compare Both'): roles.append('General')
    if mode=='Tools only': roles=[]
    reserve_judge = int(advanced and mode == 'Compare Both')
    deferred = None
    if len(roles) + reserve_judge > limits['calls']:
        deferred = 'Challenge' if depth == 'Quick' else 'Novelty'
        roles.remove(deferred)
    r=dict(direct=direct,routes=routes,roles=roles,mode=mode,model=model if roles else 'Tools only',proposal=text,
           reviews={},audit={},events=[],calls=0,tokens=0,papers=[],evidence={},usage={},active='',done=False)
    r.update(depth=depth,limits=limits,rates_per_million=rates,rounds=0,ledger=[],
             estimated_usd=0.0,remaining_usd=limits['budget'],partial=False)
    r.update(tools={},judge_requested=advanced and mode=='Compare Both',checks={},access='No custom checks applied')
    def event(msg,active=''):
        r['active']=active
        if not msg.startswith(('Chart result','Chart selected')): r.pop('current_chart',None)
        r['events'].append(f'{time.monotonic()-start:.1f}s  '+msg)
        return json.loads(json.dumps(r,default=str))
    yield event('Controller → '+' + '.join(routes))
    if pdfs:
        r['tools']['PDF reader']='Running'
        yield event('Document orchestrator → PDF reader')
    pages=extract(pdfs) if pdfs else []
    if pdfs:
        if not any(t for _,t in pages): raise ValueError('No PDF text. Use a searchable PDF.')
        r['tools']['PDF reader']=str(len(pages))+' pages'
        yield event(f'Documents • {len(pages)} pages indexed')
    rows=[] if direct else research.pairs(text,pages)
    if rows:
        yield event(f'Python • {len(rows)} reported F1 comparisons • PILOT • unverified')
    if not providers and roles and not direct:
        yield event('Public indexes disabled • external novelty cannot be verified')
    if 'Chair' in roles and 'Statistics' not in roles:
        yield event('Quick review • separate statistical review omitted by depth')
    frame=None
    r["figures"]={}
    if dataset:
        r['tools']['Dataset profiler']='Running'
        yield event('Data orchestrator → inspect uploaded table')
        r['audit'],frame=audit(dataset,include_frame=True)
        r['tools']['Dataset profiler']=str(len(frame))+' rows'
        if scope!='Off' and (mode!='Single Agent' or scope=='Both systems'):
            yield event('Data orchestrator → check compatible columns')
            for tool,detail in live.checks(frame):
                r['access']='Local checks only' if mode=='Tools only' else 'Custom checks · '+scope
                r['tools'][tool]='Complete'
                r['checks'][tool]=detail
                yield event(tool+' → '+detail)
            if not r['checks']: yield event('No compatible custom checks. See the required column names.')

        yield event(f"Data • {r['audit']['rows']} rows checked")
    topic=text or ('Review the supplied papers and identify testable extensions.' if pdfs else
                   'Audit dataset suitability and suggest research questions. Do not assume a target.')
    if not text and dataset and pdfs: topic+=' Assess whether the supplied data support the described studies.'
    r['task']=topic
    lib=Library()
    actions,cycles={'Quick':(2,1),'Standard':(5,2),'Deep':(10,3)}[depth]
    observed={'General':{},'Council':{}}
    r.update(activity=[],contributions={},action_limits=dict(executions=actions,cycles=cycles))
    attempted=set()
    retry=set()
    used={}
    turns={}
    finished_tools=set()
    searched=set()
    previous_ids=set()
    def lookup(q,actor='Search controller',release=False):
        if providers and q:
            searched.add(q.casefold())
            r['tools'].update(dict.fromkeys(providers,'Running'))
            yield event(actor+' → '+', '.join(providers)+' • '+q)
        for provider,items,error in (fetch(providers,q) if providers and q else []):
            r['tools'][provider]='Unavailable' if error else str(len(items))+' records'
            kept=[item for item in items if research.relevant(item,q)]
            for item in kept:lib.add(provider,item)
            if len(items)>len(kept):yield event(f'{provider} • {len(items)-len(kept)} records excluded by topic screen')
            yield event(provider+' • '+('unavailable' if error else str(len(items))+' records'))
        ranking=text or q or topic
        # Keep earlier IDs stable and leave room for new counterevidence.
        reserve=0
        if follow and 'Challenge' in roles and providers and not release:
            reserve=(limits['rounds']-r['rounds'])*(2 if depth=='Standard' else 4)
        by_id={p['id']:p for p in lib.ranked(ranking)}
        keep=[p['id'] for p in r['papers']]
        order=keep+[i for i in by_id if i not in previous_ids]+[i for i in by_id if i in previous_ids and i not in keep]
        previous_ids.update(by_id)
        r['papers']=[by_id[i] for i in order[:limits['papers']-reserve]]
        r['evidence']=context(ranking,pages,r['audit'],r['papers'],limits['papers'])
        if text:r['evidence']['PROPOSAL']=text
        if rows:r['evidence']['PILOT']=rows
        if r['checks']: r['evidence']['CHECKS']=r['checks']
        yield event(f"Shared evidence • {len(r['evidence'])} entries • "+((q or 'selected indexes') if providers else 'external search off'))
    if reserve_judge:
        yield event('One call reserved for the blind judge' + (f' • {deferred} omitted at {depth} depth' if deferred else ''))
    yield from lookup(query)

    stats=science.metrics(frame) if scope!='Off' and (mode!='Single Agent' or scope=='Both systems') else {}
    if stats:
        r['tools']['Statistical analysis']='Complete'
        yield event('Python statistics • '+str(stats.get('n','split'))+' observations • STAT1')
    extra=science.options(frame,stats) if stats or r['checks'] else {}
    if rows:extra['reported']=research.comparison(rows)
    chart_results={}
    drafts={}
    r['audits']={}
    r['shared_tools']=scope=='Both systems'
    plan=('5400-6000',{'Quick':2,'Standard':4,'Deep':5}[depth])
    def local_check(k):
        a,e=r['reviews'][k],drafts[k]['evidence']
        return science.check(a,e)+research.flags(a,e)+a.get('publication',{}).get('issues',[])
    def run_group(group,label,target=None,revision=False,planning=False,consult=False):
        client=factory(model)
        started=time.monotonic()
        queue=list(group)
        seen={query.casefold()}
        while queue:
            role=queue.pop(0)
            if role=='Chair' and not target and follow and providers and len(r['papers'])<limits['papers'] and len(lib.ranked(topic))>len(r['papers']):
                yield from lookup('',release=True)
            prior={} if role in ('General','Methods','Statistics','Literature') else r['reviews'].copy()
            evidence=r['evidence'].copy()
            side='General' if role=='General' else 'Council'
            evidence.update(observed[side])
            if role=='Evaluator':evidence.update(observed['General'])
            if role=='General' and scope=='Council only':
                evidence.pop('CHECKS',None)
                evidence.pop('STAT1',None)
            if stats and (role!='General' or scope=='Both systems'):evidence['STAT1']=stats
            packet=dict(proposal=topic,evidence=evidence,committee=prior)
            if direct:packet["direct"]=True
            if r.get('plan') and role not in ('Evaluator','Auditor'):packet['objectives']=r['plan']['objectives']
            if role=='Chair':packet['priorities']='Retain critical objections and explain any disagreement with evidence.'
            eligible=scope!='Off' and (role!='General' or scope=='Both systems')
            options=figures.available(frame,r['papers'])+list(extra) if eligible else []
            if role in ('Literature','Novelty','Statistics','Methods','Challenge') and options and used.get(role,0)<actions:
                packet['chart_tools']=[k for k in options if k not in chart_results]
            if role in ('Chair','General'):
                packet['final_report']=True
                available={k:v for k in options if (v:=extra.get(k) or figures.draw(k,frame,r['papers']))}
                packet['chart_results']=available
                if role=='Chair':
                    packet['specialist_selections']=list(chart_results)
                packet['report_plan']=dict(minimum_words=5000,target_words=plan[0],components=publication.DESIGN,max_figures=plan[1])
                if revision:
                    packet=dict(drafts[role],draft=r['reviews'][role],corrections=r['audits'][role]['corrections'])
                    available=packet['chart_results']
                else:drafts[role]=packet
            if role=='Auditor':
                packet=dict(proposal=topic,evidence=drafts[target]['evidence'],draft=r['reviews'][target],local_flags=local_check(target))
            if role=='Evaluator':
                pair=['General','Chair']
                secrets.SystemRandom().shuffle(pair)
                r['judge_map']=f'A = {pair[0]}, B = {pair[1]}'
                packet['committee']={k:r['reviews'][v] for k,v in zip('AB',pair)}
            if consult:
                packet=dict(proposal=topic,evidence=drafts[target]['evidence'],committee={},issues=r['audits'][target]['corrections'])
            if planning:
                packet=dict(proposal=topic,avoid_queries=[query],plan_search=True,committee={},evidence={k:v for k,v in evidence.items() if k.startswith('D')})
            if not planning and not target and role!='Evaluator':
                history=[x for x in r['activity'] if x['role']==role]
                if history:packet['tool_history']=history
            if role in retry:
                packet['repair']='Previous findings were empty or rejected. Check source IDs. Return supported conclusions or state the evidence gap.'
            deciding=False
            if (eligible and getattr(client,'supports_actions',False) and not target and not planning
                    and role not in finished_tools and role!='Evaluator' and turns.get(role,0)<cycles and used.get(role,0)<actions):
                left=len(queue)+1+int(label=='Council' and 'General' in roles)
                authors=sum(k in roles for k in ('Chair','General'))
                reserve=left+reserve_judge+(authors*3 if r['depth']!='Quick' else 0)
                if label=='Council' and scope=='Both systems' and 'General' in roles:
                    reserve+=1
                can_search=bool(follow and providers and r['rounds']<limits['rounds'] and (role!='General' or mode=='Single Agent'))
                catalog=toolbox.catalog(r['depth'],frame,pages,can_search)
                context_packet=dict(deciding=True,proposal=topic,catalog=catalog,allowance=min(4,actions-used.get(role,0)),
                    evidence={k:str(v)[:480] for k,v in evidence.items()},observations=[x for x in r['activity'] if x['role']==role],
                    prior_findings={k:v['summary'][:200] for k,v in prior.items()})
                expected=estimate(500+len(json.dumps(context_packet))//3,1400,rates)
                if len(r['ledger'])+reserve<limits['calls'] and expected+estimate(1500*left,1800*left+3000*reserve_judge,rates)<r['remaining_usd']:
                    deciding=True
                    packet=context_packet
                    turns[role]=turns.get(role,0)+1
                else:
                    finished_tools.add(role)
                    yield event(role+' • reserving remaining allowance for reports and evaluation')
            # Local forecast avoids a separate paid or metered token-count request.
            prompt_guess=600+len(json.dumps(packet,ensure_ascii=False).encode())//3
            forecast=estimate(prompt_guess,3000 if role=='Evaluator' else 1500,rates)
            if not deciding and role in ('Chair','General') and r['depth']!='Quick':
                forecast=estimate(prompt_guess,2400 if r['depth']=='Standard' else 3500,rates)
            if packet.get('final_report') and allocation:
                forecast=estimate(prompt_guess,12000,rates)
            if target:
                hold=reserve_judge
                if hold:
                    size=len(json.dumps([r['reviews'].get(k) for k in ('General','Chair')]).encode())+len(json.dumps(r['evidence']).encode())
                    judge_cost=estimate(1200+size//3,3200,rates)
                else:judge_cost=0
                forecast=estimate(prompt_guess,(12000 if allocation else 3500) if revision else 900,rates)
                if r['calls']+hold>=limits['calls'] or forecast+judge_cost>r['remaining_usd']:
                    yield event('Optional '+('revision' if revision else 'audit')+' skipped for '+target+' • preserving judge budget')
                    return
            if r['calls']>=limits['calls'] or forecast>r['remaining_usd']:
                if role=='Evaluator':
                    r.pop('judge_map',None)
                    yield event('Optional evaluation skipped • exceeds remaining budget')
                    return
                r['partial']=True
                yield event(f'Stopped before {role} • call limit or projected ${forecast:.5f} exceeds remaining target')
                return
            yield event(f'Running • {NAMES[role]} • projected ${forecast:.5f}',role)
            previous=client.tokens
            try:
                result=client(role,packet)
            except Exception as exc:
                if deciding:
                    yield event(role+' • optional tool decision unavailable • '+type(exc).__name__)
                elif role=='Evaluator':
                    r.pop('judge_map',None)
                    yield event('Optional evaluation skipped • '+type(exc).__name__+' • both reports preserved')
                elif target:
                    r['audits'][target]['status']='Optional call failed • draft preserved'
                    yield event('Optional quality check failed • '+type(exc).__name__+' • draft preserved')
                else:raise
                result=None
            if role=='Evaluator' and hasattr(result,'A'):
                by_role={key:getattr(result,letter).model_dump() for key,letter in zip(pair,'AB')}
                scores={k.capitalize():[by_role[key][k] for key in ('General','Chair')] for k in by_role['General']}
                valid={k:v for k,v in scores.items() if k in RUBRIC and all(0<=x<=5 for x in v)}
                if valid:
                    r['scores']=valid
                    r['weights']={k:RUBRIC[k] for k in valid}
                    if len(valid)<6 or not {'Correctness','Grounding'}<=set(valid):
                        r['inconclusive']='Insufficient paired coverage. Six criteria including correctness and grounding are required.'
                    else:r['totals']=[round(20*sum(v[i]*RUBRIC[k] for k,v in valid.items())/sum(r['weights'].values()),1) for i in range(2)]
                    r['reasons']=dict(zip(RUBRIC,getattr(result,'reasons',[])))
                    r['contrasts']=[]
                    for row in getattr(result,'contrasts',[])[:12]:
                        if row.kind not in ('requirement','finding','weakness'):continue
                        record=dict(kind=row.kind,topic=row.topic,explanation=row.explanation)
                        for key,letter in zip(pair,'ab'):
                            answer=r['reviews'][key]
                            original=' '.join([answer['summary']]+[f['observation']+' '+f['action'] for f in answer['findings']])
                            quote=getattr(row,letter+'_excerpt').strip()
                            depth=getattr(row,letter+'_depth')
                            record[key]=dict(depth=depth if 0<=depth<=3 else None,
                                quote=quote if quote and ' '.join(quote.split()) in ' '.join(original.split()) else '')
                        for key in pair:
                            if record[key]['depth'] and not record[key]['quote']:record[key]['depth']=None
                        r['contrasts'].append(record)
                else: yield event('Invalid rubric scores omitted')
            total=client.tokens-previous
            prompt=getattr(client,'last_input',None)
            output=getattr(client,'last_output',None)
            thinking=getattr(client,'last_thinking',None)
            if prompt is not None and total>=prompt:
                billable=total-prompt
            elif output is not None:
                billable=output+(thinking or 0)
            else:
                billable=total or 1500
            cost=estimate(prompt if prompt is not None else prompt_guess,billable,rates)
            r['ledger'].append(dict(group=label,role=role,input=prompt,output=output,thinking=thinking,
                                    total=total or None,estimated_usd=cost,approximate_tokens=prompt is None or not total))
            r['estimated_usd']=round(r['estimated_usd']+cost,9)
            r['remaining_usd']=max(0,round(limits['budget']-r['estimated_usd'],9))
            if deciding:
                r['calls']=len(r['ledger'])
                r['tokens']=sum(x['total'] or 0 for x in r['ledger'])
                r['ledger'][-1]['phase']='Tool decision'
                requests=getattr(result,'requests',[])[:packet['allowance']]
                if not requests:
                    finished_tools.add(role)
                    yield event(role+' • '+('ready to write' if result is not None else 'continuing with existing evidence'),role)
                for act in requests:
                    name=act.tool.strip()[:40]
                    arg=act.argument.strip()[:140]
                    used[role]=used.get(role,0)+1
                    ident=(role,name,arg.casefold())
                    row=dict(role=role,tool=name,purpose=act.purpose[:140],status='Unavailable',source='',argument=arg if name in catalog and name!='search' else '')
                    r['activity'].append(row)
                    yield event('Tool request • '+role+' → '+name+' • '+row['purpose'],role)
                    result_data=None
                    if name not in catalog or ident in attempted:
                        row['status']='Rejected or duplicate'
                    elif name=='search':
                        q=research.public(arg)
                        if q and q.casefold() not in searched and r['rounds']<limits['rounds']:
                            r['rounds']+=1
                            before=research.studies(r['evidence'])
                            yield event('Countersearch '+str(r['rounds'])+' • '+q)
                            yield from lookup(q,NAMES[role],role=='Chair')
                            new=sorted(research.studies(r['evidence'])-before)
                            row['status']='Returned '+str(len(new))+' new study excerpts'
                            row['ids']=new
                        else:row['status']='Search blocked or duplicate'
                    else:
                        try:
                            result_data=toolbox.execute(name,arg,evidence,pages,frame)
                            json.dumps(result_data,allow_nan=False)
                        except Exception:
                            result_data=None
                        if result_data:
                            row['preview']=json.dumps(result_data,ensure_ascii=False)[:180]
                            key='T'+str(len(r['activity']))
                            observed[side][key]=dict(tool=name,argument=arg,output=result_data)
                            row.update(source=key,status='Returned evidence')
                        else:row['status']='Insufficient data or invalid argument'
                    attempted.add(ident)
                    yield event('Tool result • '+role+' → '+name+' • '+row['status']+' '+row['source']+' '+row.get('preview',''),role)
                queue.insert(0,role)
                continue
            if result is None and role=='Evaluator':
                r['usage'][label]=dict(seconds=round(time.monotonic()-started,2),calls=1,tokens=total or None,usd=cost)
                r['calls']=len(r['ledger'])
                r['tokens']+=total or 0
                return
            if planning:
                r['plan']=dict(objectives=result.summary,query=research.public(result.query))
                r['usage'][label]=dict(seconds=round(time.monotonic()-started,2),calls=1,tokens=client.tokens,usd=cost)
                r['calls']=len(r['ledger'])
                r['tokens']=sum(u['tokens'] or 0 for u in r['usage'].values())
                yield event('Search plan • '+result.summary)
                return
            if target:
                elapsed=time.monotonic()-started
                r['usage'][label]=dict(seconds=round(elapsed,2),calls=client.calls,tokens=client.tokens or None,usd=cost)
                r['calls']=len(r['ledger'])
                r['tokens']=sum(u['tokens'] or 0 for u in r['usage'].values())
                if result is None:return
                if consult:
                    note=[f.model_dump() for f in result.findings if set(f.sources)<=set(packet['evidence'])][:3]
                    drafts[target].setdefault('followups',[]).append(dict(role=role,findings=note))
                    r['audits'][target].setdefault('consultations',[]).append(dict(role=role,findings=note))
                    yield event(NAMES[role]+' • rechecked audit issues • '+str(len(note))+' follow-up findings')
                    return
                if role=='Auditor':
                    audit=r['audits'][target]
                    audit['owners']=[k for k in dict.fromkeys(getattr(result,'reviewers',[])) if k in ('Literature','Methods','Statistics','Novelty','Challenge')]
                    audit['flags']=local_check(target)
                    audit['corrections']=list(dict.fromkeys(audit['flags']+list(getattr(result,'corrections',[])[:5])))
                    audit['status']='Revision requested' if getattr(result,'revise',False) or any(not x.startswith('No linked') for x in audit['flags']) and hasattr(result,'revise') else 'Checked'
                    if audit['history'] and not getattr(result,'revise',False):
                        old=audit['history'][-1]['draft'].get('publication',{})
                        current=r['reviews'][target].get('publication',{})
                        if current.get('issues') and len(current['issues'])>=len(old.get('issues',[])) and current['words']<old['words']+max(50,old['words']*0.02) and audit['status']=='Revision requested':
                            audit['status']='Unresolved draft • repeated corrections paused'
                    yield event('Quality auditor • '+target+' • '+audit['status'])
                    return
            for name in dict.fromkeys(getattr(result,'charts',[])[:2]):
                if name not in packet.get('chart_tools',[]) or used.get(role,0)>=actions:continue
                used[role]=used.get(role,0)+1
                yield event('Chart request • '+NAMES[role]+' → '+name,role)
                fig=extra.get(name) or figures.draw(name,frame,r['papers'])
                if fig:
                    chart_results[name]=fig
                    r['figures'][name]=dict(fig,requested_by=role)
                    r['current_chart']=fig
                yield event('Chart result • '+(fig['title']+' • '+fig['note'] if fig else name+' unavailable for these values'),role)
            checked=[]
            rejected=0
            selected=[]
            for index,item in enumerate(result.findings):
                canonical={k.casefold():k for k in evidence}
                item.sources=[canonical.get(v.strip(' []').casefold(),v) for v in item.sources]
                if not set(item.sources)<=set(evidence):
                    rejected+=1
                    if packet.get('final_report') and hasattr(item,'chart'):
                        checked.append(dict(section=figures.SECTIONS[index],observation='Source check failed. This finding was withheld.',action='Review the original evidence.',sources=[]))
                    yield event(role+' • omitted finding with invalid source ID',role)
                    continue
                finding=item.model_dump()
                name=finding.pop('chart','')
                if packet.get('final_report'):
                    finding['section']=figures.SECTIONS[index] if index<len(figures.SECTIONS) else 'Additional finding'
                    if (name!='reported' or index==4) and name in available and name not in selected and len(selected)<plan[1]:
                        finding['figure']=available[name]
                        selected.append(name)
                        r['current_chart']=available[name]
                        yield event('Chart selected • '+NAMES[role]+' → '+available[name]['title'],role)
                checked.append(finding)
            if rows and packet.get('final_report') and 'reported' in available and len(checked)>=5 and 'reported' not in selected and not checked[4].get('figure') and len(selected)<plan[1]:
                checked[4]['figure']=available['reported']
                selected.append('reported')
                r['current_chart']=available['reported']
                yield event('Chart selected • local fallback • reported comparisons',role)
            review=dict(summary=result.summary,findings=checked)
            if role!='Evaluator':
                rec=r['contributions'].setdefault(role,dict(rejected=0,attempts=0))
                rec.update(accepted=sum('withheld' not in x['observation'] for x in checked),rejected=rec['rejected']+rejected,attempts=rec['attempts']+1)
                if not checked and role not in ('Chair','General'):
                    review['summary']='No validated findings.'
                    if role not in retry and getattr(client,'supports_actions',False) and len(r['ledger'])+len(queue)+reserve_judge+4<limits['calls'] and r['remaining_usd']>.04:
                        retry.add(role)
                        queue.insert(0,role)
                        r['calls']=len(r['ledger'])
                        yield event(role+' • retrying with valid evidence IDs',role)
                        continue
            if hasattr(result,'meta'):
                meta=result.meta.model_dump()
                if stats and eligible and stats.get('percent'):
                    review['metrics']=stats['percent']
                workflow=[v.strip()[:30] for v in meta.pop('workflow')[:5] if v.strip()]
                if len(workflow)>=3 and len(selected)<plan[1] and eligible:
                    meta['diagram']=dict(name='workflow',title='Proposed workflow',labels=workflow,values=[],note='Proposed design, not an executed experiment.')
                review['meta']=meta
            if packet.get('final_report'):
                publication.prepare(review,evidence)
                if review['publication']['issues']:
                    yield event(role+' • Incomplete draft • '+str(review['publication']['words'])+' narrative words')
            if revision and (len(checked)<len(r['reviews'][role]['findings']) or
                    review['publication']['words']<5000<=r['reviews'][role]['publication']['words']):
                yield event('Incomplete revision • draft retained')
                return
            r['reviews'][role]=review
            if revision:
                r['audits'][role]['revisions']+=1
                r['audits'][role]['status']='Revised'
            r['usage'][label]=dict(seconds=round(time.monotonic()-started,2),calls=client.calls,tokens=client.tokens or None,
                                   usd=sum(x['estimated_usd'] for x in r['ledger'] if x['group']==label))
            r['calls']=len(r['ledger'])
            r['tokens']=sum(v['tokens'] or 0 for v in r['usage'].values())
            yield event(('Completed • ' if checked or role=='Evaluator' else 'Insufficient evidence • ')+NAMES[role])
            if role not in ('General','Evaluator','Chair'):
                yield event(NAMES[role]+' → Council memory • '+str(len(checked))+' findings')
            q=result.query.strip()[:120]
            if (role=='Challenge' and used.get(role,0)<actions and research.public(q) and follow and providers and q and q.casefold() not in seen|searched
                    and r['rounds']<limits['rounds'] and r['remaining_usd']>0):
                seen.add(q.casefold())
                used[role]=used.get(role,0)+1
                r['rounds']+=1
                yield event('Countersearch '+str(r['rounds'])+' • '+q)
                yield from lookup(q,NAMES[role])
                # Reserve Chair and, in Compare Both, the independent baseline.
                spare=limits['calls']-r['calls']-len(queue)-int('General' in roles)-reserve_judge
                if r['depth']!='Quick':spare-=2*sum(k in roles for k in ('General','Chair'))
                if spare > 0:
                    r['reviews'][{1:'First challenge',2:'Second challenge',3:'Third challenge'}[r['rounds']]]=r['reviews'].pop('Challenge')
                    queue[:0]=(['Novelty'] if spare>=2 else [])+['Challenge']
                else:
                    yield event('Chair will assess new evidence directly within the call limit')
    if generate:
        if depth=='Quick' and len(roles)+reserve_judge+1>limits['calls']:
            roles.remove('Challenge')
            yield event('Quick review • search planning replaces separate challenge')
        yield from run_group(['Literature'],'Planning',planning=True)
        query=r.get('plan',{}).get('query','')
        if query:yield from lookup(query)
        else:yield event('No usable generated query • public search skipped')
    if 'Chair' not in roles and 'General' in roles and providers and follow and limits['rounds'] and not research.studies(r['evidence']):
        seen={query.casefold()}
        while r['rounds']<limits['rounds'] and not research.studies(r['evidence']) and not r['partial']:
            r['rounds']+=1
            r.pop('plan',None)
            yield from run_group(['Literature'],'Search retry '+str(r['rounds']),planning=True)
            alt=r.get('plan',{}).get('query','')
            if not alt or alt.casefold() in seen:break
            seen.add(alt.casefold())
            yield from lookup(alt)
    if not research.studies(r['evidence']):yield event('No study excerpts. Novelty remains unverified.')
    if 'Chair' in roles: yield from run_group([x for x in roles if x!='General'],'Council')
    if 'General' in roles and not r['partial']: yield from run_group(['General'],'Single')
    if stats:r['evidence']['STAT1']=stats
    for group in observed.values():r['evidence'].update(group)
    for k in drafts:
        if k not in r['reviews']:continue
        if direct:continue
        r['audits'][k]=dict(status='Local checks only',flags=local_check(k),corrections=[],revisions=0,history=[])
        if depth!='Quick' and not r['partial']:
            yield from run_group(['Auditor'],'Audit '+k,target=k)
    for cycle in range(limits['rounds']):
        for k,checks in r['audits'].items():
            if checks['status']!='Revision requested':continue
            owners=checks.get('owners',[])
            specialist=owners[cycle%len(owners)] if owners else research.specialist(checks['corrections'])
            if k=='Chair' and specialist and limits['calls']-r['calls']>reserve_judge+2*len(r['audits']):
                yield from run_group([specialist],f'Follow-up {cycle+1} {specialist}',target=k,consult=True)
            checks['history'].append(dict(round=cycle+1,corrections=checks['corrections'],draft=r['reviews'][k]))
            yield from run_group([k],f'Revision {cycle+1} {k}',target=k,revision=True)
            if checks['status']=='Revised':
                yield from run_group(['Auditor'],f'Recheck {cycle+1} {k}',target=k)
    for k,checks in r['audits'].items():
        checks['remaining']=local_check(k)
        checks['last_review']=checks['status']
        if checks['status']!='Checked':checks['remaining'].append('Independent clearance pending. '+checks['status'])
        checks['status']='Incomplete' if len(r['reviews'][k]['findings'])!=8 or r['partial'] else 'Provisional' if checks['remaining'] else 'Checks passed'
        if checks['status']!='Checks passed' and r['reviews'][k].get('meta',{}).get('recommendation','').strip().lower().startswith('proceed'):
            r['reviews'][k]['meta']['recommendation']='Further verification required'
        yield event(k+' • '+checks['status']+' • '+str(len(checks['remaining']))+' outstanding checks')
    if direct:r['audits']['General']=dict(status='One pass · unaudited',remaining=[],revisions=0,flags=[],history=[])
    r['memory']=research.track(r['reviews'])
    if r['memory']:
        yield event('Council memory • '+str(sum(not m['possible_matches'] for m in r['memory'].values()))+' findings without a clear wording match in the final report')
    if advanced and mode=='Compare Both' and {'General','Chair'}<=r['reviews'].keys():
        if r['calls']<limits['calls']:
            yield from run_group(['Evaluator'],'Evaluation')
        else:
            yield event('Optional evaluation skipped • no remaining call allowance')
    r['full_usage']=toolbox.costs(r)
    for item in r['activity']:
        key='General' if item['role']=='General' else 'Chair'
        ids={item['source'],*item.get('ids',[])}-{''}
        item['cited']=any(ids.intersection(x['sources']) for x in r['reviews'].get(key,{}).get('findings',[]))
    r['plots']={}
    for k in ('General','Chair'):
        a=r['reviews'].get(k,{})
        for fig in [x.get('figure') for x in a.get('findings',[])]+[a.get('meta',{}).get('diagram')]:
            if not fig:continue
            name=fig['name']
            plot_id=k+'-'+name
            lib='Graphviz' if name=='workflow' else 'Seaborn' if name in ('confusion','correlation') else 'Matplotlib'
            yield event(k+' • '+lib+' • '+fig['title'])
            fig['plot_id']=plot_id
            r['plots'][plot_id]=science.render(fig)
            if not r['plots'][plot_id]:yield event('Plot renderer unavailable • use chart values')
    r['done']=True
    incomplete=any(x.get('publication',{}).get('issues') for x in r['reviews'].values())
    yield event('Partial • budget stop. See Activity.' if r['partial'] else 'Incomplete draft • see publication checks' if incomplete else 'Complete • verify every claim against its original source')

def dashboard(r):
    def card(role):
        status='Running' if role==r['active'] else 'Complete' if role in r['reviews'] else 'Skipped' if r['partial'] else 'Waiting'
        return f'<details class="rcnode {status}"><summary><small>{status}</small><br><b>{NAMES[role]}</b></summary><p>'+escape(ROLES[role])+'</p><p>'+escape(r['reviews'].get(role,{}).get('summary',''))+'</p></details>'
    meter=f'''<div class="rc"><b>{r["depth"]} · ${r["estimated_usd"]:.5f} estimated / ${r["limits"]["budget"]:.2f} target</b>
    <p>${r["remaining_usd"]:.5f} remaining · {r["calls"]}/{r["limits"]["calls"]} calls · {r["rounds"]}/{r["limits"]["rounds"]} feedback rounds · {r["tokens"]} reported tokens</p></div>'''
    if r['ledger']:
        meter+='<details class="rc"><summary>Usage by agent · estimated USD</summary>'
        for row in r['ledger']:
            meter+=f'''<p><b>{NAMES[row["role"]]}</b> · input {row["input"] if row["input"] is not None else "—"} · response {row["output"] if row["output"] is not None else "—"} · thinking {row["thinking"] if row["thinking"] is not None else "—"} · ${row["estimated_usd"]:.5f}</p>'''
        meter+='</details>'
    return live.trace(r)+meter+'<div class="rc"><small>MASTER CONTROLLER</small><h2>'+escape(' + '.join(r['routes']))+'</h2><p>'+str(len(r['papers']))+' records · '+str(len(r['evidence']))+' evidence entries · '+str(r['calls'])+' model calls</p><div class="rcgrid">'+''.join(map(card,r['roles']))+'</div><p>'+escape(r['events'][-1])+'</p></div>'

def review_html(r,keys):
    out=''
    for key in keys:
        if key not in r['reviews']: continue
        x=r['reviews'][key]
        out+='<article class="rc"><small>'+NAMES.get(key,key)+'</small><p>'+escape(x['summary'])+'</p>'
        for f in x['findings']:
            out+='<hr><b>'+escape(f['observation'])+'</b><p>'+escape(f['action'])+'</p><small>'+escape(', '.join(f['sources']) or 'No linked evidence')+'</small>'
        out+='</article>'
    return out or '<p>Awaiting review</p>'

def display(r):
    compare=''
    if r['mode']=='Compare Both':
        for label,key in [('Single','General'),('Council','Chair')]:
            u=r['usage'].get(label,{})
            compare+=f'<div><b>{label}</b><p>{u.get("calls","—")} calls · {u.get("tokens") or "—"} tokens · ${u.get("usd",0):.5f} estimated · {u.get("seconds","—")} s</p>'+review_html(r,[key])+'</div>'
        compare='<div class="rcgrid">'+compare+'</div>'
    files=[]
    if r['done']:
        folder=Path(tempfile.mkdtemp(prefix='research-'))
        r['generated']=reporting.datetime.now(reporting.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        r['comparison']=reporting.analyze(r)
        r['digest']=reporting.digest(r)
        if r['mode']=='Compare Both':
            compare=live.quality(r)+compare+reporting.benchmark(r)
            if 'Evaluator' in r['reviews']: compare+=review_html(r,['Evaluator'])
        for kind in reporting.KINDS:
            path=folder/(kind+'.pdf')
            try:
                reporting.pdf(r,kind,path)
                files.append(str(path))
            except Exception as exc:
                r['events'].append(kind+' PDF unavailable • '+type(exc).__name__)
        for key,filename in [('General','Single Agent.pdf'),('Chair','Council.pdf')]:
            if key in r['reviews']:
                path=folder/filename
                try:
                    reporting.final_pdf(r,key,path)
                    files.append(str(path))
                except Exception as exc:
                    r['events'].append(filename+' unavailable • '+type(exc).__name__)
        for filename,body in [('Review.txt',r['depth']+' | Estimated USD '+str(r['estimated_usd'])+' | '+r['events'][-1]+'\n'+r['task']+'\n'+r.get('judge_map','')+'\n'+report(r)+'\n'+'\n'.join(publication.supplement(a) for a in r['reviews'].values() if 'publication' in a)+'\n'+json.dumps(r['usage'])),('Evidence.json',json.dumps(r,indent=2,ensure_ascii=False))]:
            path=folder/filename
            path.write_text(body,encoding='utf8')
            files.append(str(path))
    return dashboard(r),review_html(r,r['reviews']) if r['roles'] else 'Tools only · Open Evidence to inspect available records.',dict(packet=r['evidence'],records=r['papers']),'\n'.join(r['events']),compare,files or None

def diagnostic(exc):
    # Never echo API response bodies, request URLs, secrets or file contents.
    from pydantic import ValidationError
    code=getattr(exc,'code',None)
    body=str(exc).upper()
    if 'API_KEY_INVALID' in body or 'API KEY NOT VALID' in body or 'API_KEY_EXPIRED' in body:
        return 'Gemini rejected the key. Update GEMINI_API_KEY in Secrets and restart the notebook.'
    if 'USER LOCATION IS NOT SUPPORTED' in body:
        return 'Gemini is unavailable in the runtime location. Try Tools only.'
    if isinstance(code,int):
        tips={
            400:'Request rejected. Check the model and structured-output support.',
            401:'Authentication failed. Check the API key and reload Colab Secrets.',
            403:'Access denied. Check the project, API restrictions and model permissions.',
            404:'Model unavailable for this key. Check the model ID and project access.',
            429:'Quota or rate limit reached. Check AI Studio limits before retrying a single review.',
            500:'Service error. Try again later.',
            503:'Service unavailable. Try again later.',
            504:'Service timeout. Try a smaller input later.'}
        return f'Gemini HTTP {code} · '+tips.get(code,'Check the model and service status.')
    if isinstance(exc,ValidationError):
        return 'Response validation failed. Check structured output support and try a shorter request.'
    if isinstance(exc,ImportError) or 'HTTPRETRYOPTIONS' in body:
        return 'Dependency error. Restart with a fresh runtime and run all notebook cells.'
    if 'TIMEOUT' in type(exc).__name__.upper():
        return 'Network timeout. Try a shorter request or check service availability.'
    if type(exc)==ValueError and str(exc).startswith((
        'Set GEMINI_API_KEY','Gemini reached','Gemini returned','Choose up to','PDF exceeds',
        'Use unlocked','Dataset exceeds','Workbook too','Limit the first','No PDF text',
        'Provide both','Provide a question','Enter up to','Choose a Gemini','Tools only needs',
        'Unknown research depth','Unsupported review')):
        return str(exc)
    return type(exc).__name__+' · Check the last completed step in Activity. No raw error details are shown.'

def check_connection(model):
    try:
        from google.genai import types
        client=Gemini(model)
        response=client.client.models.generate_content(model=client.model,contents='Return a JSON object with ok set to true.',
            config=types.GenerateContentConfig(response_mime_type='application/json',
                    response_schema={'type':'OBJECT','properties':{'ok':{'type':'BOOLEAN'}},'required':['ok']},
                    max_output_tokens=256))
        if json.loads(response.text or '{}').get('ok') is True:
            return 'Connected. Gemini returned valid JSON. This does not guarantee quota for the full council.'
        return 'Connected but no valid test response. Check structured output support.'
    except Exception as exc:
        return diagnostic(exc)

def launch_review(text,pdfs,dataset,query,providers,mode,model,follow,consent,depth,input_price,output_price,advanced=False,scope='Council only'):
    import gradio as gr
    if not consent: raise gr.Error('Review the sharing notice before starting.')
    frame=None
    try:
        for frame in investigate(text,pdfs,dataset,query,providers,mode,model,follow,depth=depth,input_price=input_price,output_price=output_price,advanced=advanced,scope=scope):
            yield display(frame)
    except Exception as exc:
        stage='Input checks'
        if frame:
            stage=NAMES.get(frame['active'],'After '+frame['events'][-1].split('  ',1)[-1].split(' • ')[0])
        message=stage+' — '+diagnostic(exc)
        alert='<div class="rc"><b>Review stopped</b><p>'+escape(message)+'</p></div>'
        if frame and not frame['done']:
            frame['events'].append(message)
            frame['active']=''
            frame['partial']=True
            frame['done']=True
            frame.setdefault('task',text or 'Incomplete investigation')
            parts=list(display(frame))
            parts[0]=alert+parts[0]
            yield tuple(parts)
        else:
            yield alert,'',{},message,'',None

def submit(*args):
    for parts in launch_review(*args):
        ballot,key='',''
        if parts[-1]:
            saved=Path(parts[-1][-1])
            if saved.name=='Evidence.json':
                ballot,key=live.blind(json.loads(saved.read_text(encoding='utf8')))
        yield (*parts,parts[-1],[],ballot,key,None,'')

CSS="""
.gradio-container{max-width:1320px!important}
.rc{background:#f5f7ff;color:#202822;border:1px solid #dddcd4;border-radius:14px;padding:18px;margin:8px 0;overflow-wrap:anywhere}
.rc p,.rc b,.rc h2{color:#202822!important}.rc small{color:#19645b;font-weight:700;letter-spacing:.05em}
.rcgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
.rcnode{padding:12px;border:1px solid #dddcd4;border-radius:10px;background:white}
.rcnode.Running{box-shadow:0 0 0 3px #dcd7ff}.rcnode.Complete{background:#def1ea}.rcnode.Running{border:2px solid #1d6b62;background:#fbf1dc}
"""
def build():
    import gradio as gr
    with gr.Blocks(css=CSS,title='ResearchCouncil AI • Studio',delete_cache=(3600,3600)) as demo:
        gr.HTML('<div class="rc"><small>RESEARCHCOUNCIL AI / STUDIO</small><h2>What would you like to investigate?</h2>Live Studio 4 · Start with any combination of a question, papers and data.</div>')
        with gr.Tab('Research workspace'):
            depth=gr.Radio(list(DEPTHS),value='Standard',label='Research depth',
                info='Papers / Gemini calls / feedback rounds / USD target · Quick 5/7/0/$0.03 · Standard 20/25/2/$0.20 · Deep 40/45/3/$0.40')
            gr.Markdown('Targets use estimated paid rates, not billing caps. Compare Both shares one budget. Follow-up searches require opt-in.')
            mode=gr.Radio(MODES,value='Tools only',label='Review mode')
            with gr.Row():
                text=gr.Textbox(label='01   Research idea',lines=5,placeholder='Describe a question or proposed contribution.')
                pdfs=gr.File(label='02   Papers · up to four',file_count='multiple',file_types=['.pdf'])
                dataset=gr.File(label='03   Dataset',file_types=['.csv','.xlsx'])
            with gr.Row():
                query=gr.Textbox(label='Public search terms • required only for search')
                providers=gr.CheckboxGroup(PROVIDERS,value=[],label='Search indexes')
            with gr.Accordion('Custom tools · timing, split overlap and recall',open=True):
                scope=gr.Radio(live.SCOPE,value=live.SCOPE[0],label='Who receives the additional results?')
                gr.Markdown('Use **Both systems** to compare collaboration with matched tools. Council only changes both the workflow and the information available. Required column names are case-sensitive. Use hours_from_cutoff for timing, subject_id and split (train/test) for overlap, and split, group, actual and predicted (0/1) for test recall. Only aggregates go to Gemini.')
                sample=gr.Button('Load fictional dataset and audit question')
                sample.click(live.example,None,[text,dataset],api_name=False)
            with gr.Accordion('Model and review settings',open=False):
                model=gr.Textbox(label='Gemini model ID',value=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'))
                gr.Markdown('Flash-Lite 3.5 uses $0.30 input and $2.50 output per million tokens. For other models enter their rates below.')
                input_price=gr.Number(label='Custom model input USD / million',value=0)
                output_price=gr.Number(label='Custom model output USD / million including thinking',value=0)
                follow=gr.Checkbox(label='Allow reviewer-generated public searches up to the depth limit')
            with gr.Accordion('Connection check · optional',open=False):
                gr.Markdown('Sends one small test prompt to Gemini without your files or proposal. May incur a charge outside the investigation budget.')
                check=gr.Button('Test Gemini connection')
                status=gr.Textbox(label='Connection result',interactive=False)
                check.click(check_connection,model,status,api_name=False)
            advanced=gr.Checkbox(label='Blind quality judge · one more Gemini call reserved in Compare Both, subject to the cost target. PDFs always use local processing.')
            consent=gr.Checkbox(label='I have permission to use these materials. Gemini reviews send text, excerpts, column names and aggregates to Google. Selected indexes receive search queries. Calls may incur fees.')
            with gr.Row():
                start=gr.Button('Start investigation',variant='primary')
                cancel=gr.Button('Stop')
            graph=gr.HTML('<div class="rc"><b>Live investigation</b> · Start to see tool requests, evidence and agent handoffs.</div>')
            with gr.Tab('Blind review'):
                gr.Markdown('Compare Both · Read the final answers before opening Reviews or Benchmark. This local ballot is independent of the AI judge.')
                ballot=gr.HTML()
                key=gr.State('')
                vote=gr.Radio(['A','B','Tie','Insufficient evidence'],label='Which answer gives a more useful review?')
                reveal=gr.Button('Reveal identities')
                answer=gr.Textbox(label='Audience decision',interactive=False)
                reveal.click(live.reveal,[vote,key],answer,api_name=False)
            with gr.Tab('Reviews'):
                gr.Markdown('IDs identify supplied evidence. Verify support manually.')
                output=gr.HTML()
            with gr.Tab('Evidence'): refs=gr.JSON()
            with gr.Tab('Activity'): log=gr.Textbox(lines=12,interactive=False)
            with gr.Tab('Benchmark'):
                gr.Markdown('Select Compare Both. One independent prompt vs. sequential specialists using the final literature pool and selected custom tool access. Budgets differ. Times exclude initial retrieval. No quality scores are inferred.')
                bench=gr.HTML()
            with gr.Tab('Report'):
                gr.Markdown('Download all reports or inspect a PDF below. Preview shows up to 12 pages. No extra Gemini calls.')
                files=gr.File(file_count='multiple',interactive=False)
                paths=gr.State(None)
                kind=gr.Radio(reporting.KINDS,value='Executive',label='PDF preview')
                show=gr.Button('Preview PDF')
                gallery=gr.Gallery(label='Pages',columns=2,object_fit='contain',height=650,interactive=False)
                show.click(reporting.preview,[paths,kind],gallery,api_name=False)
                kind.change(lambda: [],None,gallery,api_name=False)
            event=start.click(submit,[text,pdfs,dataset,query,providers,mode,model,follow,consent,depth,input_price,output_price,advanced,scope],[graph,output,refs,log,bench,files,paths,gallery,ballot,key,vote,answer],api_name="investigate",show_api=False)
            cancel.click(None,cancels=[event])
        with gr.Tab('How it works'):
            gr.Markdown('The controller routes your materials. Open a role card during a review to read its assignment. These are the actual Python instructions and functions.')
            import inspect
            for title,source in [('Specialist prompts',json.dumps(ROLES,indent=2)),('Search and handoffs',inspect.getsource(investigate)),('Evidence selection',inspect.getsource(context)),('Dataset checks',inspect.getsource(audit)),('Custom tools',inspect.getsource(live.checks))]:
                with gr.Accordion(title,open=False):
                    gr.Code(value=source,language='python',interactive=False)
        with gr.Tab('Offline simulation'):
            gr.Markdown('Download the standalone interactive simulation and open it in your browser. Use its built-in case only. Findings and benchmark figures are fictional.')
            gr.File(value=str(Path(__file__).with_name('Simulation.html')),interactive=False)
    return demo

if __name__=='__main__': build().queue().launch()
