"""Synthetic gate tests only. No customer, meter ID or actual billing record."""
from copy import deepcopy
import datetime as dt
import json
import unittest
from readiness import check,stamp,FLOWS,unique_json
def fixture():
    source={'boundary':'AC_NO_STORAGE_SINGLE_SITE','boundary_evidence':'TEST-AC',
        'meter_evidence':'TEST-meter','curtailment_evidence':'TEST-curtailment',
        'billing_evidence':'TEST-billing','source_owner':'TEST-source','reviewer':'TEST-review'}
    d=dict(scope='SYNTHETIC_TEST_ONLY',start='2026-01-31T17:00:00Z',end='2026-02-28T17:00:00Z',
        timezone='Asia/Ho_Chi_Minh',as_of='2026-03-01T00:00:00Z',interval_minutes=60,sites=[],intervals=[],monthly_bills=[],tariffs=[])
    for n in (1,2):
        sid,mid=f'TRAINING-SITE-{n}',f'TRAINING-METER-{n}'
        d['sites'].append(dict(source,site_id=sid,meter_id=mid))
        totals=dict.fromkeys(FLOWS,0)
        for i in range(672):
            t=(stamp(d['start'])+dt.timedelta(hours=i)).strftime('%Y-%m-%dT%H:%M:%SZ')
            # Test both surplus and import, all at one site/interval.
            g,l,maxloss=(1000,600,20) if i%2 else (100,300,0)
            row=dict(site_id=sid,meter_id=mid,start=t,quality='COMPLETE',
                     generation_wh=g,load_wh=l,import_wh=max(0,l-g),export_wh=max(0,g-l),curtailment_wh=maxloss)
            d['intervals'].append(row)
            for k in FLOWS:totals[k]+=row[k]
        d['monthly_bills'].append(dict(site_id=sid,meter_id=mid,start=d['start'],end=d['end'],locator='TEST-monthly-control',**totals))
        d['tariffs'].append(dict(site_id=sid,ppa_locator='TEST-ppa',excess_settlement_locator='TEST-no-payment',
            import_tariff_locator='TEST-retail',effective_start=d['start'],effective_end=d['end'],
            self_use_vnd_per_kwh=1000,export_vnd_per_kwh=0,import_vnd_per_kwh=2000,excess_mode='NO_PAYMENT_DOCUMENTED'))
    return d
class IntakeTests(unittest.TestCase):
    def setUp(self): self.d=fixture()
    def blocked(self):
        r=check(self.d);self.assertIn(r['data_checks'],('HOLD','INVALID'));self.assertEqual(r['approval'],'HOLD')
    def test_complete_synthetic_still_hold(self):
        r=check(self.d);self.assertEqual(r['data_checks'],'PASS');self.assertEqual(r['approval'],'HOLD')
        self.assertEqual(r['next_step'],'COLLECT_OR_CORRECT_EVIDENCE');self.assertEqual([x['valid_intervals'] for x in r['coverage']],[672,672])
        self.assertNotIn('revenue',r)
    def test_declared_not_authenticated(self):
        self.d['scope']='OWNER_DECLARED_EVIDENCE'
        r=check(self.d);self.assertEqual((r['data_checks'],r['approval'],r['next_step']),('HOLD','HOLD','COLLECT_OR_CORRECT_EVIDENCE'))
        # Removing explicit marker does not prove provenance. Still no approval.
        def unmark(o):
            if isinstance(o,dict):return {k:unmark(v) for k,v in o.items()}
            if isinstance(o,list):return [unmark(v) for v in o]
            return o.replace('TRAINING-','DEMO_').replace('TEST-','DEMO_') if isinstance(o,str) else o
        r=check(unmark(self.d));self.assertEqual((r['data_checks'],r['approval'],r['next_step']),('PASS','HOLD','DOCUMENTARY_REVIEW_ONLY'))
    def test_absent_interval(self):
        self.d['intervals'].pop();self.blocked()
    def test_duplicate_interval(self):
        self.d['intervals'].append(deepcopy(self.d['intervals'][0]));self.blocked()
    def test_cross_site_offset_not_net(self):
        # Balanced aggregate and unchanged monthly load per site, but per-site hourly mismatch.
        for idx,dx in ((0,5),(1,-5),(672,-5),(673,5)):
            self.d['intervals'][idx]['load_wh']+=dx
        self.blocked()
    def test_scope_meter_mismatch(self):
        self.d['intervals'][0]['meter_id']=self.d['sites'][1]['meter_id'];self.blocked()
    def test_reused_meter_invalid(self):
        self.d['sites'][1]['meter_id']=' '+self.d['sites'][0]['meter_id'].lower()+' ';self.blocked()
    def test_quality_missing(self):
        self.d['intervals'][0]['quality']='MISSING';self.blocked()
    def test_missing_curtailment_not_zero(self):
        del self.d['intervals'][0]['curtailment_wh'];self.blocked()
    def test_bad_cadence_timezone(self):
        self.d['timezone']='UTC';self.blocked()
    def test_local_month_edges(self):
        self.d['start']='2026-02-01T00:00:00Z';self.blocked()
    def test_asof_before_coverage(self):
        self.d['as_of']='2026-02-20T00:00:00Z';self.blocked()
    def test_missing_tariff_and_expired(self):
        del self.d['tariffs'][0]['export_vnd_per_kwh'];self.blocked()
        self.d=fixture();self.d['tariffs'][0]['effective_end']='2026-02-28T16:00:00Z';self.blocked()
    def test_missing_written_zero(self):
        self.d['tariffs'][0]['excess_settlement_locator']='';self.blocked()
    def test_bill_mismatch(self):
        self.d['monthly_bills'][0]['load_wh']+=1;self.blocked()
    def test_missing_proof_reviewer(self):
        self.d['sites'][0]['reviewer']=' '+self.d['sites'][0]['source_owner'].upper()+' ';self.blocked()
    def test_malformed_objects(self):
        for k in ('sites','intervals','monthly_bills','tariffs'):
            d=deepcopy(self.d);d[k]={};self.assertEqual(check(d)['data_checks'],'INVALID')
    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError):json.loads('{"scope":"A","scope":"B"}',object_pairs_hook=unique_json)
if __name__=='__main__': unittest.main()
