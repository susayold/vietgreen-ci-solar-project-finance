#!/usr/bin/env python3
"""Negative controls for VietGreen Power BI package inputs; no original file writes."""
import argparse, json
from pathlib import Path
from unittest.mock import patch
from build import build

ap=argparse.ArgumentParser()
ap.add_argument("--repo",type=Path,default=Path(__file__).resolve().parent.parent)
repo=ap.parse_args().repo.resolve()
read=Path.read_text
_,facts=build(repo)
assert (facts["screened"],facts["technical_blocks"],facts["stress"],facts["empty_frontiers"])==(19,1,171,19)
def reject(path,mutation,text):
    target=repo/"public/data"/(path+".json")
    def fake(self,*a,**k):
        s=read(self,*a,**k)
        if self.resolve()!=target: return s
        data=json.loads(s);mutation(data);return json.dumps(data)
    with patch.object(Path,"read_text",fake):
        try: build(repo)
        except ValueError as e:
            if text not in str(e): raise
        else: raise AssertionError("Invalid data was not rejected: "+text)
reject("economics",lambda x:x.__setitem__("sourceSha","bad"),"Mixed revision")
reject("summary",lambda x:x.__setitem__("lenderApproved",True),"must not represent")
reject("risk",lambda x:x["rows"].append(x["rows"][0]),"Duplicate, orphan or missing")
reject("risk",lambda x:x["rows"].pop(0),"Duplicate, orphan or missing")
reject("economics",lambda x:x["rows"][0].__setitem__("negotiationGapVndKwh",0),"inconsistent tariff frontier")
reject("risk",lambda x:next(z for z in x["rows"] if z["debtMode"]=="NO_NEW_DEBT").__setitem__("additionalDebtUsd",1),"New debt not allowed")
reject("risk",lambda x:next(z for z in x["rows"] if z["debtMode"]=="FIXED_CONTRACTUAL_SCHEDULE").__setitem__("principalPreserved",False),"Do not resize")
reject("projects",lambda x:next(z for z in x["projects"] if z["technicalDataBlocked"]).__setitem__("technicalDataBlocked",False),"Economic coverage not equal")
print("PASS: 1 exact positive and 8 negatives; no source files changed")

