"""Fetch new federal contract awards, rank likely Lexpat fits, export static dashboard data."""
import concurrent.futures as cf
import csv, datetime as dt, json, os, re, sys, time, urllib.request, urllib.error
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
URL = 'https://api.usaspending.gov/api/v2/search/spending_by_award/'
TODAY = dt.datetime.now(dt.timezone.utc).date()
DAYS = int(os.getenv('LOOKBACK_DAYS', '180'))
START = TODAY - dt.timedelta(days=DAYS)
MIN = int(os.getenv('MIN_AWARD', '1000000'))
LIMIT = 100
MAX_PAGES = int(os.getenv('MAX_PAGES', '10'))
FIELDS = ['Award ID','Recipient Name','Recipient UEI','Award Amount','Description','Awarding Agency','Awarding Sub Agency','Base Obligation Date','Start Date','End Date','NAICS','PSC','generated_internal_id','Primary Place of Performance']
# Query phrases are narrow enough for relevance; classify based on award description, not keyword alone.
AREAS = {
 'Digital evidence & forensics': (['digital forensics','digital forensic','forensic examination','digital evidence','cyber investigation','forensic analysis'], 'Evidentiary review, authentication, chain of custody, examination reporting and expert witness preparation.'),
 'Financial crime & sanctions': (['illicit finance','money laundering','terrorist financing','financial investigation','sanctions compliance','asset recovery','financial crimes','financial forensic'], 'AML/CFT legal frameworks, financial investigations, sanctions analysis and prosecutorial case development.'),
 'International security & defense': (['security cooperation','security assistance','foreign military training','international security','defense institution building','security sector','security force assistance'], 'Security-sector legal advisory, international law, policy and operational legal training.'),
 'Justice & law enforcement': (['rule of law','law enforcement training','criminal investigation','justice sector','judicial training','prosecution','counterterrorism training','investigative support','investigative services','law enforcement support'], 'Prosecutor and investigator training, legal research, case clinics and evidence development.'),
 'Maritime law & security': (['maritime security','maritime domain awareness','illegal fishing','maritime interdiction','maritime law'], 'Maritime legal frameworks, interagency procedures, UNCLOS and enforcement case development.'),
 'Trade & supply chain compliance': (['export control','arms diversion','counterproliferation','supply chain security','export compliance','dual use','nonproliferation'], 'Export-control law, diversion risk, trade compliance and legal due diligence.'),
 'Federal legal & consular': (['legal support','litigation support','legal research','paralegal','consular','immigration law','visa processing','legal services','legal advisory','legal assistance','legal staffing','international law'], 'Attorneys, legal policy specialists, litigation support, consular and immigration law expertise.'),
 'Intelligence & investigations': (['open source intelligence','OSINT','intelligence analysis','investigative analysis','attribution analysis','intelligence support'], 'Legal analysis of investigative findings, evidence assessment and defensible reporting.'),
 'Program delivery & advisory': (['program management support','program support services','project management support','technical assistance','capacity building','institutional strengthening','organizational development','management consulting','program evaluation','monitoring and evaluation','performance monitoring','strategic planning','change management','policy analysis','policy support'], 'Provide program managers, senior advisors, local experts, training and M&E support; ask which work packages require surge personnel or specialist partners.'),
 'Training & exercise delivery': (['training support','training services','training development','curriculum development','exercise support','exercise planning','professional development','instructional design','training and education'], 'Provide subject-matter experts, curriculum, facilitation, exercises, assessments and train-the-trainer support.'),
 'Strategic communications & engagement': (['strategic communications','public diplomacy','communications support','stakeholder engagement','public affairs support','information environment','media monitoring','community engagement','outreach services'], 'Support communications strategy, stakeholder engagement, research, risk assessment and international outreach.'),
 'International operations & field support': (['international operations','overseas support','overseas operations','foreign assistance','international development','international program','regional expertise','country expertise','language services','translation and interpretation','embassy support','stabilization operations'], 'Provide regional advisors, international program coordination, cross-cultural expertise, monitoring and specialist field support.'),
 'Defense mission & operational support': (['mission support','operational support services','staff augmentation','operational planning','joint planning','command and control','C5ISR','C4ISR','C6ISR','defense analysis','military advisory','security support services','force protection','irregular warfare','counterterrorism'], 'Explore non-operational advisory, program coordination, policy, regulatory expertise, partner engagement, training and specialist staffing.'),
 'Technology, data & due diligence': (['data analytics services','data analysis support','artificial intelligence support','risk assessment','risk management support','supply chain risk','technology integration','cybersecurity support','cybersecurity services','digital transformation','information assurance','due diligence','threat analysis','identity verification'], 'Support requirements analysis, compliance, quality assurance, data governance, risk assessment, investigative interpretation and SME training.'),
 'Civilian protection & stabilization': (['civilian protection','international humanitarian law','stabilization assistance','human rights documentation','war crimes'], 'International humanitarian law, documentation standards and accountability support.'),
}
WEAK = re.compile(r'\b(license renewals?|software licenses?|hardware|storage systems|laptops|furniture|subscriptions?|janitorial|construction|renovation|purchase of|equipment purchase|maintenance only|roof replacements?|fire alarm|lodging service|vehicle upfit|boots|equipment and accessories)\b',re.I)
STRONG = re.compile(r'\b(legal|evidence|evidentiary|investigat\w*|prosecut\w*|compliance|training|advisory|forensic\w*|litigation|judicial|law enforcement|analys\w*)\b',re.I)
def query(term):
    records=[]
    for page in range(1,MAX_PAGES+1):
        body={'filters':{'award_type_codes':['A','B','C','D'],'time_period':[{'start_date':str(START),'end_date':str(TODAY),'date_type':'new_awards_only'}],'award_amounts':[{'lower_bound':MIN}],'keywords':[term]},'fields':FIELDS,'page':page,'limit':LIMIT,'sort':'Base Obligation Date','order':'desc'}
        for attempt in range(3):
            try:
                req=urllib.request.Request(URL,json.dumps(body).encode(),{'Content-Type':'application/json','User-Agent':'Lexpat-Award-Research/1.0'})
                with urllib.request.urlopen(req,timeout=50) as res: result=json.load(res)
                break
            except (OSError,ValueError) as e:
                if attempt==2: raise RuntimeError(f'{term}, page {page}: {e}') from e
                time.sleep(2**attempt)
        records.extend(result.get('results',[]))
        if not result.get('page_metadata',{}).get('hasNext'): return records,False
    return records,True
def parse_date(s):
    try: return dt.date.fromisoformat(s[:10])
    except (TypeError,ValueError): return None
def norm(s): return re.sub(r'[^a-z0-9]+',' ',str(s or '').lower()).strip()
def match(text, term): return bool(re.search(r'(?<![a-z0-9])'+re.escape(norm(term))+r'(?![a-z0-9])',text))
def field_code(row,key):
    v=row.get(key) or {}
    return v.get('code','') if isinstance(v,dict) else str(v)
def score(row, found):
    description=row.get('Description') or ''
    psc=row.get('PSC') or {}
    desc=norm(description); full=desc+' '+norm(psc.get('description') if isinstance(psc,dict) else psc)
    categories=[]; matched=[]
    for area,(terms,pitch) in AREAS.items():
        confirmed=[t for t in terms if match(desc,t)]
        if confirmed:
            categories.append(area); matched.extend(confirmed)
    if not categories: return None
    broad = {'Program delivery & advisory','Training & exercise delivery','Strategic communications & engagement','International operations & field support','Defense mission & operational support','Technology, data & due diligence'}
    focused = set(categories) - broad
    priority_agency = row.get('Awarding Agency') in {'Department of Defense','Department of State','Department of Justice','Department of Homeland Security','Department of the Treasury','Department of Commerce','Department of Energy','Department of the Interior','General Services Administration','Agency for International Development'}
    if not focused and not priority_agency and not re.search(r'\b(international|foreign|overseas|security|defense|intelligence|investigat\w*|governance|policy|training|risk|emergency|humanitarian)\b',desc): return None
    if not focused and re.search(r'\b(construction|roofing|custodial|janitorial|food service|clinical care|dental care|medical supplies|roadway|HVAC|grounds maintenance|waste disposal)\b',desc,re.I): return None
    # Business intelligence and mere locations named after a target capability are not relevant.
    if re.search(r'\b(business intelligence|business process intelligence|fire alarm|roof replacements?|lodging service|weather boots|facility condition assessments|environmental operations)\b',desc) and not focused: return None
    value=float(row.get('Award Amount') or 0)
    base=parse_date(row.get('Base Obligation Date'))
    end=parse_date(row.get('End Date'))
    if not base or base<START or base>TODAY or (end and end<TODAY): return None
    if value<MIN: return None
    # Heuristic only. No inference of company size, staffing gaps or actual subcontract availability.
    evidence=min(45,(25 if focused else 21)+5*len(set(matched))+ (8 if STRONG.search(description) else 0))
    activity=15 if not WEAK.search(description) else 0
    value_score=15 if 5e6<=value<=100e6 else 10 if value<5e6 else 12
    age=(TODAY-base).days
    recency=15 if age<=45 else 12 if age<=90 else 8
    runway=10 if end and (end-TODAY).days>=365 else 7 if end and (end-TODAY).days>=90 else 3
    score=min(100,evidence+activity+value_score+recency+runway)
    if WEAK.search(description) and not re.search(r'\b(paralegal support|legal services|litigation support|legal research|legal advisory|training services|technical assistance|professional services|support services)\b',description,re.I): score=min(score,59)
    aid=row.get('generated_internal_id','')
    if not aid: return None
    place=row.get('Primary Place of Performance') or ''
    if isinstance(place,dict): place=', '.join(str(place.get(k)) for k in ['city_name','state_code','country_name'] if place.get(k))
    return {'id':aid,'award_id':row.get('Award ID'),'company':row.get('Recipient Name') or 'Unknown recipient', 'uei':row.get('Recipient UEI') or '', 'description':description,'agency':row.get('Awarding Agency') or '', 'subagency':row.get('Awarding Sub Agency') or '', 'amount':value,'award_date':str(base),'start_date':row.get('Start Date'),'end_date':row.get('End Date'),'naics':field_code(row,'NAICS'),'psc':field_code(row,'PSC'),'location':str(place),'categories':categories,'matched_terms':sorted(set(matched)), 'search_terms':sorted(found),'score':score,'score_breakdown':{'scope evidence':evidence,'service signal':activity,'value':value_score,'recency':recency,'remaining performance':runway},'pitch': ' '.join(AREAS[x][1] for x in categories[:3]),'caution':'Possible supply-only procurement; verify scope.' if score<60 and WEAK.search(description) else 'Potential fit only; verify statement of work and prime contractor staffing/subcontracting needs.','url':'https://www.usaspending.gov/award/'+aid+'/'}
def enrich(awards):
    """Award detail is optional: never fabricate designation or ceiling on HTTP failure."""
    seen=set(); selected=[]
    for a in awards:
        if a['score']<60: continue
        key=a['uei'] or norm(a['company'])
        if key in seen: continue
        seen.add(key); selected.append(a)
        if len(selected)>=100: break
    def get(a):
        u='https://api.usaspending.gov/api/v2/awards/'+a['id']+'/'
        try:
            req=urllib.request.Request(u,headers={'User-Agent':'Lexpat-Award-Research/1.0'})
            with urllib.request.urlopen(req,timeout=25) as r: d=json.load(r)
            categories=(d.get('recipient') or {}).get('business_categories') or []
            data=d.get('latest_transaction_contract_data') or {}
            designation=next((c for c in categories if c in ('Small Business','Not Designated a Small Business')),None)
            if not designation:
                designation=next((c for c in categories if 'small business' in c.lower() and 'not designated' not in c.lower()),None)
            a.update({'business_designation':designation or 'Unknown','business_categories':categories,'parent_company':(d.get('recipient') or {}).get('parent_recipient_name'),'potential_value':d.get('base_and_all_options'),'set_aside':data.get('type_set_aside_description'),'subcontracting_plan':data.get('subcontracting_plan_description'),'reported_subawards':d.get('subaward_count'),'detail_status':'Retrieved'})
        except Exception as e:
            a['detail_status']='Unavailable'
    with cf.ThreadPoolExecutor(max_workers=12) as pool: list(pool.map(get,selected))
    print(f"Retrieved {sum(a.get('detail_status')=='Retrieved' for a in selected)} of {len(selected)} award details",flush=True)
    return awards

def atomic(path, contents):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(contents,encoding='utf-8');tmp.replace(path)
def export_leads(awards,metadata):
    # One highest-priority award per company, using UEI when provided, for weekly outreach.
    seen=set(); top=[]
    for a in awards:
        if a['score']<60: continue
        k=a['uei'] or norm(a['company'])
        if k not in seen: top.append(a);seen.add(k)
        if len(top)==100: break
    lines=[f'# Lexpat — top {len(top)} contract leads',f'Updated {TODAY} | {START} to {TODAY}', '', metadata['method'],'']
    for i,a in enumerate(top,1):
        lines.extend([f"## {i}. {a['company']} — {a['score']}/100",f"{a['agency']} | ${a['amount']:,.0f} obligated | Awarded {a['award_date']}",a['description'],f"**Business designation:** {a.get('business_designation','Unknown')} | **Potential value:** {a.get('potential_value') if a.get('potential_value') is not None else 'Unknown'}",f"**Lexpat angle:** {a['pitch']}",f"[Award {a['award_id']}]({a['url']}) — {a['caution']}",f"**Outreach:** Program manager, capture/BD manager or subcontracting lead; ask about specialist delivery, staffing or teaming needs.",''])
    atomic(DATA/'weekly.md','\n'.join(lines))
    import io
    out=io.StringIO(newline='')
    fields=['company','uei','business_designation','parent_company','award_id','agency','subagency','amount','potential_value','award_date','end_date','location','score','categories','description','pitch','set_aside','subcontracting_plan','reported_subawards','caution','url']
    writer=csv.DictWriter(out,fieldnames=fields,extrasaction='ignore')
    writer.writeheader()
    def cell(v):
        if isinstance(v,list): v='; '.join(v)
        if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')): v="'"+v
        return v
    for a in top: writer.writerow({k:cell(a.get(k)) for k in fields})
    atomic(DATA/'companies.csv',out.getvalue())

def main():
    DATA.mkdir(exist_ok=True)
    terms=sorted(set(t for terms,pitch in AREAS.values() for t in terms))
    rows={}; hits=defaultdict(set); errors=[]; capped=[]
    with cf.ThreadPoolExecutor(max_workers=12) as pool:
        jobs={pool.submit(query,t):t for t in terms}
        for future in cf.as_completed(jobs):
            term=jobs[future]
            try:
                results,truncated=future.result()
                if truncated: capped.append(term)
                for row in results:
                    aid=row.get('generated_internal_id')
                    if aid: rows[aid]=row;hits[aid].add(term)
                print(term,len(results),flush=True)
            except Exception as e: errors.append(str(e));print('ERROR',e,flush=True)
    if errors:
        # Never replace a valid snapshot with partial data. A failed scheduled run is visible in Actions.
        raise SystemExit('Refresh aborted; prior snapshot preserved. '+ '; '.join(errors))
    awards=sorted((a for aid,r in rows.items() if (a:=score(r,hits[aid]))),key=lambda a:(a['score'],a['award_date'],a['amount']),reverse=True)
    metadata={'updated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'start':str(START),'end':str(TODAY),'minimum':MIN,'queries':len(terms),'raw_awards':len(rows),'capped_queries':capped,'method':'Rule-based relevance screening; not evidence of vacancies or subcontract availability. Award Amount is reported obligated amount, not ceiling. Award-level business designation and potential value are included when detail retrieval succeeds; designation is not employee count. Contact details are not verified. Broad delivery opportunities are hypotheses, not confirmed needs. DoD data may lag 90 days.'}
    enrich(awards)
    atomic(DATA/'awards.json',json.dumps({'meta':metadata,'awards':awards},ensure_ascii=False,indent=2))
    export_leads(awards,metadata)
    print(f'Saved {len(awards)} screened awards from {len(rows)} unique records.')
if __name__=='__main__': main()

