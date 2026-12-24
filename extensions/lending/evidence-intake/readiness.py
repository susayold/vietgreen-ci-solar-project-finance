"""Conservative evidence-intake gate. Not underwriting, settlement or meter validation."""
import argparse
import datetime as dt
import json
import re
from collections import Counter
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
FLOWS = ('generation_wh','load_wh','import_wh','export_wh')
REQUIRED_SOURCE = ('meter_evidence','curtailment_evidence','billing_evidence')
def string(v):
    return isinstance(v,str) and bool(v.strip())
def normalized(v):
    return v.strip().casefold() if string(v) else ''
def nonnegative(v):
    return type(v) is int and v >= 0
def stamp(v):
    if not isinstance(v,str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',v):
        raise ValueError('UTC timestamp must have YYYY-MM-DDTHH:MM:SSZ form')
    return dt.datetime.strptime(v,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC)
def array(d,k):
    v=d.get(k)
    if not isinstance(v,list) or any(not isinstance(x,dict) for x in v):
        raise ValueError(k+' must be a list of objects')
    return v
def money_rate(e,k):
    # integer VND per kWh only; real fractional tariffs require a contract-specific extension.
    return nonnegative(e.get(k))
def unique_map(rows,key):
    result={}
    for r in rows:
        k=key(r)
        if k in result: raise ValueError('duplicate key '+str(k))
        result[k]=r
    return result
def _check(d):
    if not isinstance(d,dict): raise ValueError('input must be an object')
    if d.get('scope') not in ('SYNTHETIC_TEST_ONLY','OWNER_DECLARED_EVIDENCE'):
        raise ValueError('scope is required')
    start,end=stamp(d.get('start')),stamp(d.get('end'))
    as_of=stamp(d.get('as_of'))
    if not end<=as_of<=dt.datetime.now(UTC): raise ValueError('as_of must be after coverage and not future')
    if d.get('timezone')!='Asia/Ho_Chi_Minh': raise ValueError('only Vietnam local billing time supported')
    zone=ZoneInfo(d['timezone'])
    cadence=d.get('interval_minutes')
    if type(cadence) is not int or cadence not in (15,30,60):
        raise ValueError('15/30/60 minute cadence required')
    step=dt.timedelta(minutes=cadence)
    if not start<end or end-start>dt.timedelta(days=31) or (end-start)%step:
        raise ValueError('select one local billing month (at most 31 elapsed days)')
    # This extension supports one billing month for all selected sites in a common timezone.
    a,b=start.astimezone(zone),end.astimezone(zone)
    if any((p.day!=1 or p.hour or p.minute or p.second) for p in (a,b)) or (b.year*12+b.month)-(a.year*12+a.month)!=1:
        raise ValueError('start/end must cover exactly one local calendar month')
    expected={start+i*step for i in range((end-start)//step)}
    sites=unique_map(array(d,'sites'),lambda s:s.get('site_id'))
    if not sites: raise ValueError('at least one site required')
    if len(sites)*len(expected)>200000: raise ValueError('split larger intake into smaller explicitly scoped batches')
    ids=set(); normalized_sites=set()
    problems=[]
    def fail(msg): problems.append(msg)
    for sid,s in sites.items():
        if not string(sid) or not string(s.get('meter_id')): raise ValueError('invalid site/meter identifier')
        mid=s['meter_id']
        if normalized(mid) in ids or normalized(sid) in normalized_sites: raise ValueError('duplicate site or meter identifier after normalization')
        ids.add(normalized(mid)); normalized_sites.add(normalized(sid))
        if s.get('boundary')!='AC_NO_STORAGE_SINGLE_SITE' or not string(s.get('boundary_evidence')):
            fail(sid+': verify boundary, no storage and metering scope')
        if not all(string(s.get(k)) for k in REQUIRED_SOURCE): fail(sid+': missing source locators')
        if not all(string(s.get(k)) for k in ('source_owner','reviewer')) or normalized(s.get('source_owner'))==normalized(s.get('reviewer')):
            fail(sid+': source owner and distinct reviewer required')
    rows=unique_map(array(d,'intervals'),lambda x:(x.get('site_id'),x.get('meter_id'),stamp(x.get('start'))))
    observed=Counter(); totals={sid:{k:0 for k in FLOWS} for sid in sites}
    valid_series=set()
    for (sid,mid,t),r in rows.items():
        if sid not in sites or sites[sid]['meter_id']!=mid or t not in expected:
            fail('unexpected site/meter/timestamp: '+str((sid,mid,t)));continue
        observed[sid]+=1
        if r.get('quality')!='COMPLETE' or not all(nonnegative(r.get(k)) for k in FLOWS+('curtailment_wh',)):
            fail(sid+' '+t.isoformat()+': missing/incomplete/nonintegral energy; no zero imputation');continue
        # Generation is recorded AC energy AFTER curtailment. Lost-possible generation is
        # provided separately, under a stated evidence basis, never netted twice.
        g,l,i,e=(r[k] for k in FLOWS)
        if g+i!=l+e or e>g or i>l:
            fail(sid+' '+t.isoformat()+': energy identity/boundary failure');continue
        valid_series.add((sid,t))
        for k in FLOWS: totals[sid][k]+=r[k]
    bills=unique_map(array(d,'monthly_bills'),lambda r:r.get('site_id'))
    terms=unique_map(array(d,'tariffs'),lambda r:r.get('site_id'))
    if set(bills)!=set(sites): fail('monthly bill scope does not match sites')
    if set(terms)!=set(sites): fail('tariff scope does not match sites')
    coverage=[]
    for sid,s in sites.items():
        good=sum((sid,t) in valid_series for t in expected)
        coverage.append(dict(site_id=sid,expected_intervals=len(expected),supplied_intervals=observed[sid],valid_intervals=good))
        if good!=len(expected): fail(sid+': incomplete valid interval coverage')
        bill=bills.get(sid,{})
        if bill.get('meter_id')!=s['meter_id'] or bill.get('start')!=d['start'] or bill.get('end')!=d['end'] or not string(bill.get('locator')):
            fail(sid+': missing same-boundary monthly billing evidence')
        for k in FLOWS:
            if not nonnegative(bill.get(k)) or bill[k]!=totals[sid][k]:
                fail(sid+': '+k+' does not tie to monthly control total')
        term=terms.get(sid,{})
        if not all(string(term.get(k)) for k in ('ppa_locator','excess_settlement_locator','import_tariff_locator')):
            fail(sid+': missing contractual/zero-excess evidence')
        try:
            if not stamp(term.get('effective_start'))<=start or not stamp(term.get('effective_end'))>=end:
                raise ValueError('term outside billing interval')
        except (ValueError,TypeError): fail(sid+': tariff not effective for entire month')
        if not all(money_rate(term,k) for k in ('self_use_vnd_per_kwh','export_vnd_per_kwh','import_vnd_per_kwh')):
            fail(sid+': missing or unsupported tariff; zero must be explicit')
        if term.get('excess_mode') not in ('PAID','NO_PAYMENT_DOCUMENTED') or (term.get('excess_mode')=='PAID' and not (money_rate(term,'export_vnd_per_kwh') and term['export_vnd_per_kwh']>0)) or (term.get('excess_mode')=='NO_PAYMENT_DOCUMENTED' and term.get('export_vnd_per_kwh')!=0):
            fail(sid+': inconsistent surplus settlement terms')
    synthetic=d['scope']=='SYNTHETIC_TEST_ONLY'
    # Catch explicit test markers. This is not origin authentication or tamper protection.
    if not synthetic and any(normalized(v).startswith(('test-','training-','synthetic-'))
        for scope in (sites.values(),bills.values(),terms.values()) for r in scope for v in r.values() if string(v)):
        fail('explicit synthetic/test marker in owner-declared evidence')
    return dict(data_checks='PASS' if not problems else 'HOLD',approval='HOLD',
        next_step=('DOCUMENTARY_REVIEW_ONLY' if not synthetic and not problems else 'COLLECT_OR_CORRECT_EVIDENCE'),
        scope=d['scope'],coverage=coverage,issue_count=len(problems),issues=problems[:100],
        note='Never investment approval: submitted references/ownership are not independently authenticated; no debt sizing, P90, revenue, or settlement calculated.')
def check(d):
    try:return _check(d)
    except (ValueError,TypeError,KeyError,OverflowError) as e:
        return dict(data_checks='INVALID',approval='HOLD',next_step='COLLECT_OR_CORRECT_EVIDENCE',issue_count=1,issues=[str(e)],coverage=[])
def unique_json(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError('duplicate JSON property: '+k)
        d[k]=v
    return d
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('intake',help='local intake JSON; no network calls')
    args=p.parse_args()
    try:
        with open(args.intake,encoding='utf8') as f:
            obj=json.load(f,object_pairs_hook=unique_json)
        result=check(obj)
    except (ValueError,OSError) as e: result=check(None);result['issues']=[str(e)]
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0 if result['data_checks']=='PASS' else 2
if __name__=='__main__': raise SystemExit(main())
