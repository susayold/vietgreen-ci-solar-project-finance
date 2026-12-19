#!/usr/bin/env python3
"""Build and check portable VietGreen native Power BI source. Standard library only."""
import argparse, hashlib, json, math
from pathlib import Path

NAME="VietGreen_Project_Finance"
ROOT="https://developer.microsoft.com/json-schemas/fabric/"
REPORT=f"{NAME}.Report"
DEF=f"{REPORT}/definition"
MODEL=f"{NAME}.SemanticModel"
MD=f"{MODEL}/definition"
FG="#17364F"; BG="#F7FAFC"; MUTED="#486275"; EDGE="#DCE6EB"; WHITE="#FFFFFF"; HOLD="#9A3412"; OK="#117363"
INT="Int64.Type"; TXT="type text"; NUM="type number"
def schema(item, spec): return ROOT+f"item/{item}/{spec}/schema.json"
def q(x): return '"'+x.replace('"','""')+'"'
def literal(x):
    if x is None: return "null"
    if isinstance(x,str): return q(x)
    if type(x) is int: return str(x)
    if type(x) is float and math.isfinite(x): return repr(x)
    raise ValueError("Unsafe model literal")
def model_table(name,cols,rows,measures):
    s="table "+name+"\n"
    for key,t in cols:
        s+=f"\n\tcolumn '{key}'\n\t\tdataType: {'string' if t==TXT else 'int64' if t==INT else 'double'}\n\t\t"
        if t==INT: s+='formatString: #,0;(#,0);0\n\t\t'
        if t==NUM: s+='formatString: #,0.000\n\t\t'
        s+=f"summarizeBy: none\n\t\tsourceColumn: {key}\n"
    for key,(dax,number_format) in measures.items():
        s+=f"\n\tmeasure '{key}' = {dax}\n\t\tformatString: {number_format}\n"
    rowm=", ".join("{"+", ".join(map(literal,row))+"}" for row in rows)
    keys=", ".join(q(k) for k,_ in cols)
    casts=", ".join("{"+q(k)+", "+typ+"}" for k,typ in cols)
    s+=f"\n\tpartition {name} = m\n\t\tmode: import\n\t\tsource =\n\t\t\tlet\n\t\t\t    Raw = #table({{{keys}}}, {{{rowm}}}),\n\t\t\t    Typed = Table.TransformColumnTypes(Raw, {{{casts}}}, \"en-US\")\n\t\t\tin\n\t\t\t    Typed\n"
    return s

def build(repo):
    data_root=repo/"public/data"
    docs={n:json.loads((data_root/(n+".json")).read_text(encoding="utf-8")) for n in ("summary","projects","economics","debt","risk","gates")}
    s,p,e,b,r,g=(docs[n] for n in ("summary","projects","economics","debt","risk","gates"))
    rev=s["version"]; fingerprint=s["modelSha"]
    def gate(test,note):
        if not test: raise ValueError(note)
    gate(all(d["version"]==rev for d in docs.values()) and all(x["sourceSha"]==fingerprint for x in (p,e,b,r)),"Mixed revision")
    gate(s["ppaMode"]=="FRONTIER_ONLY" and not any(s[k] for k in ("bankableTransactionReady","lenderApproved","icApproved")),"Preview must not represent a bankable or approved transaction")
    gate({z["label"]:z["status"] for z in g["gates"]}.get("Investment approval")=="NOT_GRANTED","Approval status drift")
    def index(rows,k):
        d={x[k]:x for x in rows}
        gate(len(d)==len(rows) and all(d),f"Duplicate or absent {k}")
        return d
    ps=index(p["projects"],"project_id")
    index(p["projects"],"project_name")
    es=index(e["rows"],"projectId")
    bs=index(b["rows"],"projectId")
    defs=index(r["scenarioDefinitions"],"scenarioId")
    elig={k for k,x in ps.items() if x["economicsReady"] and not x["technicalDataBlocked"]}
    blocked=set(ps)-elig
    gate(ps and set(es)==set(bs)==elig and all(ps[k]["technicalDataBlocked"] for k in blocked),"Economic coverage not equal to technically screened population")
    gate(len(ps)==s["selectedRecords"] and len(elig)==s["economicsReadyProjects"] and len(blocked)==s["technicalBlockedProjects"],"Population mismatch")
    for k,expected in (("capacityMw","economicsReadyCapacityMw"),("observedGenerationGwh","readyObservedGenerationGwh")):
        gate(abs(sum(ps[i][k] for i in elig)-s[expected])<0.0009,"Ready capacity/generation reconciliation failed")
    gate(len({x["country"] for x in ps.values()})==s["countries"],"Country population mismatch")
    sensitivity={(x["projectId"],x["scenarioId"]):x for x in r["rows"]}
    gate(len(sensitivity)==len(r["rows"])==s["scenarios"] and set(sensitivity)=={(i,j) for i in elig for j in defs},"Duplicate, orphan or missing project × stress result")
    project_cols=[("Project ID",TXT),("Project",TXT),("Country",TXT),("Screen",TXT),("Capacity MW",NUM),("Observed generation GWh",NUM),("Frontier status",TXT),("Customer ceiling VND kWh",NUM),("Sponsor floor VND kWh",NUM),("Lender floor VND kWh",NUM),("Negotiation gap VND kWh",NUM),("Base min DSCR",NUM),("DSCR covenant",NUM),("Debt capacity USD m",NUM),("Next diligence actions",TXT),("Decision",TXT),("Source ID",TXT)]
    project_rows=[]
    for ident,x in sorted(ps.items()):
        if ident in es:
            f=es[ident];d=bs[ident]
            ceil=f["customerCeilingVndKwh"];sponsor=f["sponsorFloorVndKwh"];lender=f["lenderFloorVndKwh"]
            gap=max(sponsor,lender)-ceil
            gate(abs(max(sponsor,lender)-f["negotiationLowerVndKwh"])<1e-6 and abs(ceil-f["negotiationUpperVndKwh"])<1e-6 and abs(gap-f["negotiationGapVndKwh"])<1e-6,ident+": inconsistent tariff frontier")
            gate(f["ppaMode"]=="FRONTIER_ONLY" and not x["exact_ppa_price_disclosed"] and d["debtCapacityUsd"]>=0,ident+": invalid release assumption")
            status="EMPTY - floor exceeds ceiling" if gap>1e-6 else "ILLUSTRATIVE OVERLAP"
            gate((f["ppaStatus"]=="EMPTY_NEGOTIATION_ZONE")==status.startswith("EMPTY"),ident+": frontier status drift")
            amounts=(ceil,sponsor,lender,gap,d["minimumDscr"],d["dscrTarget"],d["debtCapacityUsd"]/1e6)
        else:
            status="NOT MODELED - technical block";amounts=(None,)*7
        actions=" · ".join(x["diligence"]["nextActions"])
        project_rows.append((ident,x["project_name"],x["country"],"ECONOMICS READY" if ident in elig else "TECHNICAL BLOCK",x["capacityMw"],x["observedGenerationGwh"],status,*amounts,actions,"NO LENDER / IC APPROVAL",x["source_id"]))
    stress_cols=[("Project ID",TXT),("Scenario",TXT),("Debt treatment",TXT),("Min DSCR x",NUM),("LLCR x",NUM),("PLCR x",NUM),("Source status",TXT)]
    stress_rows=[]
    for (i,j),x in sorted(sensitivity.items()):
        gate(x["debtMode"]==defs[j]["debtMode"] and x["sourceStatus"]=="MODEL_OUTPUT",f"Scenario mode mismatch: {j}")
        gate(x["debtMode"]!="NO_NEW_DEBT" or x["additionalDebtUsd"]==0,f"New debt not allowed: {j}")
        gate(not defs[j]["schedulePreservationRequired"] or x["principalPreserved"],f"Do not resize contractual principal: {j}")
        stress_rows.append((i,j,x["debtMode"],x["minimumDscr"],x["llcr"],x["plcr"],"MODELED - NOT A LENDER TERM"))
    f0="#,0";f3="#,0.000";f2="#,0.00"
    measures={
      "Ready projects":('COUNTROWS ( FILTER ( Projects, Projects[Screen] = "ECONOMICS READY" ) )',f0),
      "Technical blocks":('COUNTROWS ( FILTER ( Projects, Projects[Screen] = "TECHNICAL BLOCK" ) )',f0),
      "Ready capacity MW":('CALCULATE ( SUM ( Projects[Capacity MW] ), Projects[Screen] = "ECONOMICS READY" )',f3),
      "Ready generation GWh":('CALCULATE ( SUM ( Projects[Observed generation GWh] ), Projects[Screen] = "ECONOMICS READY" )',f3),
      "Frontier gap":('IF ( HASONEVALUE ( Projects[Project ID] ), SELECTEDVALUE ( Projects[Negotiation gap VND kWh] ) )',f2),
      "Screening floor":('IF ( HASONEVALUE ( Projects[Project ID] ) && SELECTEDVALUE ( Projects[Screen] ) = "ECONOMICS READY", MAX ( SELECTEDVALUE ( Projects[Sponsor floor VND kWh] ), SELECTEDVALUE ( Projects[Lender floor VND kWh] ) ) )',f2),
      "Customer ceiling":('IF ( HASONEVALUE ( Projects[Project ID] ), SELECTEDVALUE ( Projects[Customer ceiling VND kWh] ) )',f2),
      "Base minimum DSCR":('IF ( HASONEVALUE ( Projects[Project ID] ), SELECTEDVALUE ( Projects[Base min DSCR] ) )','0.00"x"'),
      "Modeled covenant":('IF ( HASONEVALUE ( Projects[Project ID] ), SELECTEDVALUE ( Projects[DSCR covenant] ) )','0.00"x"'),
    }
    out={}
    def js(k,v): out[k]=json.dumps(v,ensure_ascii=False,indent=2)+"\n"
    js(NAME+".pbip",{"$schema":ROOT+"pbip/pbipProperties/1.0.0/schema.json","version":"1.0","artifacts":[{"report":{"path":REPORT}}],"settings":{"enableAutoRecovery":True}})
    js(REPORT+"/definition.pbir",{"$schema":schema("report","definitionProperties/2.0.0"),"version":"4.0","datasetReference":{"byPath":{"path":"../"+MODEL}}})
    js(MODEL+"/definition.pbism",{"$schema":schema("semanticModel","definitionProperties/1.0.0"),"version":"4.2","settings":{"qnaEnabled":False}})
    out[MD+"/database.tmdl"]="database 58d383d2-d860-5418-9139-9c7a67cf9d56\n\tcompatibilityLevel: 1600\n\tcompatibilityMode: powerBI\n"
    out[MD+"/model.tmdl"]='model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\nannotation PBI_QueryOrder = ["Projects", "Stress"]\n\nref table Projects\nref table Stress\n'
    out[MD+"/tables/Projects.tmdl"]=model_table("Projects",project_cols,project_rows,measures)
    out[MD+"/tables/Stress.tmdl"]=model_table("Stress",stress_cols,stress_rows,{})
    out[MD+"/relationships.tmdl"]="relationship 0fa945dd-3810-57bc-86ef-cb0a30451d2e\n\tfromColumn: Stress.'Project ID'\n\ttoColumn: Projects.'Project ID'\n"
    out[".gitignore"]="**/.pbi/\n"
    js(DEF+"/report.json",{"$schema":schema("report","definition/report/1.2.0"),"layoutOptimization":"None","themeCollection":{"baseTheme":{"name":"CY24SU10","reportVersionAtImport":"5.61","type":"SharedResources"}},"resourcePackages":[{"name":"SharedResources","type":"SharedResources","items":[{"name":"CY24SU10","path":"BaseThemes/CY24SU10.json","type":"BaseTheme"}]}]})
    js(DEF+"/version.json",{"$schema":schema("report","definition/versionMetadata/1.0.0"),"version":"2.0.0"})
    pages=("6a60e1a4f1f3235341e2","09171b72d195b4488ee5")
    js(DEF+"/pages/pages.json",{"$schema":schema("report","definition/pagesMetadata/1.0.0"),"pageOrder":list(pages),"activePageName":pages[0]})
    def lit(v): return {"expr":{"Literal":{"Value":v}}}
    def col(h): return {"solid":{"color":lit("'"+h+"'")}}
    def obj(**p): return [{"properties":p}]
    def fld(t,key,role="Column"):
        return {"field":{role:{"Expression":{"SourceRef":{"Entity":t}},"Property":key}},"queryRef":f"{t}.{key}","nativeQueryRef":key,"active":True}
    def visual(page,key,kind,box,order,title=None,query=None,objects=None,white=True):
        name=hashlib.sha256(key.encode()).hexdigest()[:20]
        x,y,w,h=box
        if min(x,y)<0 or min(w,h)<=0 or x+w>1440 or y+h>900:
            raise ValueError(f"Outside canvas: {key}")
        vv={"visualType":kind}
        vc={}
        if query: vv["query"]={"queryState":query}
        if objects: vv["objects"]=objects
        if white:
            vc={"background":obj(show=lit("true"),color=col(WHITE),transparency=lit("0D")),
                "border":obj(show=lit("true"),color=col(EDGE),radius=lit("6D"),width=lit("1D"))}
        if title: vc["title"]=obj(show=lit("true"),text=lit("'"+title.replace("'","''")+"'"),fontSize=lit("13D"),fontColor=col(FG),fontFamily=lit("'Segoe UI Semibold'"))
        if vc: vv["visualContainerObjects"]=vc
        js(f"{DEF}/pages/{page}/visuals/{name}/visual.json",{"$schema":schema("report","definition/visualContainer/2.0.0"),"name":name,"position":dict(x=x,y=y,width=w,height=h,z=order,tabOrder=order),"visual":vv})
    def tx(page,key,value,box,order,font=16,ink=FG,italic=False,white=False):
        style={"fontFamily":"Segoe UI Semibold" if font>=20 else "Segoe UI","fontSize":str(font)+"px","color":ink}
        if italic: style["fontStyle"]="italic"
        visual(page,key,"textbox",box,order,objects={"general":obj(paragraphs=[{"textRuns":[{"value":value,"textStyle":style}],"horizontalTextAlignment":"left"}])},white=white)
    table_style={"columnHeaders":obj(fontSize=lit("12D"),fontColor=col(WHITE),backColor=col(FG),wordWrap=lit("true")),
                 "values":obj(fontSize=lit("12D"),fontColor=col(FG),backColorPrimary=col(WHITE),backColorSecondary=col(BG),wordWrap=lit("true")),
                 "grid":obj(rowPadding=lit("8D"),gridHorizontal=lit("true"),gridHorizontalColor=col("#E5EDF1")),
                 "total":obj(totals=lit("false"))}
    def table(page,key,t,cols,title,box,order):
        visual(page,key,"tableEx",box,order,title,{"Values":{"projections":[fld(t,k) for k in cols]}},table_style)
    for pid,title in zip(pages,("01  Screening and action","02  Project economics and stress")):
        js(f"{DEF}/pages/{pid}/page.json",{"$schema":schema("report","definition/page/1.3.0"),"name":pid,"displayName":title,"displayOption":"FitToPage","width":1440,"height":900,"objects":{"background":obj(color=col(BG),transparency=lit("0D"))}})
    def card(page,key,measure,title,box,order,color=FG):
        visual(page,key,"card",box,order,title,{"Values":{"projections":[fld("Projects",measure,"Measure")]}},{"labels":obj(color=col(color),fontSize=lit("27D"),labelDisplayUnits=lit("1D")),"categoryLabels":obj(show=lit("false"))})
    p1,p2=pages
    tx(p1,"kicker",f"PROJECT FINANCE / C&I SOLAR     •     {rev}     •     PUBLIC INPUTS + MODEL ASSUMPTIONS",(32,18,1376,31),100,15,MUTED)
    tx(p1,"title","VietGreen | Diligence, not capital allocation",(32,56,1376,54),200,35)
    tx(p1,"gate","TRANSACTION EVIDENCE OPEN   ·   No actual PPA price, lender approval or investment approval.",(32,122,1376,50),300,20,HOLD,white=True)
    for i,(m,title) in enumerate(zip(("Ready projects","Technical blocks","Ready capacity MW","Ready generation GWh"),("Screened for economics","Technical block","Screened capacity | MW","Observed generation | GWh"))):
        card(p1,f"overview{i}",m,title,(32+i*348,192,332,105),400+i,HOLD if i==1 else FG)
    visual(p1,"gap","clusteredBarChart",(32,319,755,335),500,"Gap by project | max floor less ceiling, VND/kWh",{"Category":{"projections":[fld("Projects","Project")]},"Y":{"projections":[fld("Projects","Frontier gap","Measure")]}},{"labels":obj(show=lit("true"),color=col(FG)),"dataPoint":obj(defaultColor=col(OK))})
    tx(p1,"why","A positive gap blocks negotiation",(811,322,597,51),510,24)
    tx(p1,"action","A public capacity tag is not a signed tariff. Compare the customer's modeled ceiling with the higher of the sponsor and lender floors. A technical block has no economics, not a zero gap. Before reworking terms, verify generation and obtain counterparty load, PPA tenor and term sheet.",(811,390,597,184),520,18,FG,white=True)
    tx(p1,"support","Next: select a project on page 02 to trace tariff and coverage.",(811,599,597,49),530,17,MUTED)
    table(p1,"exceptions","Projects",["Project","Country","Screen","Frontier status","Decision","Source ID"],"Intake register | use screen before assuming ability to finance",(32,674,1376,154),600)
    tx(p1,"foot","Evidence: public project master · corrected economics/debt/stress · technical and commercial gates. Source text linked in README.",(32,845,1376,38),650,14,MUTED)
    tx(p2,"kicker",f"PROJECT FINANCE / C&I SOLAR     •     {rev}     •     SELECTED PROJECT ONLY",(32,18,1376,31),100,15,MUTED)
    tx(p2,"title","VietGreen | Tariff and coverage decision",(32,56,1376,54),200,35)
    visual(p2,"project-pick","slicer",(32,123,738,75),300,"Project screening selection",{"Values":{"projections":[fld("Projects","Project")]}},{"selection":obj(singleSelect=lit("true"))})
    tx(p2,"gate","MODELED FRONTIER   ·   NOT AN ACTUAL PPA OR OFFER",(795,127,613,58),350,17,HOLD,white=True)
    for i,(m,title) in enumerate(zip(("Customer ceiling","Screening floor","Base minimum DSCR","Modeled covenant"),("Customer ceiling | VND/kWh","Binding floor | VND/kWh","Base minimum DSCR | x","Assumed covenant | x"))):
        card(p2,f"detail{i}",m,title,(32+i*348,221,332,102),400+i)
    tx(p2,"warning","Choose one project. The dashboard does not add ratios across projects or stress cases. No modeled rows for a technical block.",(32,344,1376,53),460,17,MUTED)
    table(p2,"stress","Stress",[k for k,_ in stress_cols],"Scenario screen | preserve debt treatment; compare ratio on a like-for-like project",(32,411,1376,293),500)
    table(p2,"support","Projects",["Project","Sponsor floor VND kWh","Lender floor VND kWh","Debt capacity USD m","Next diligence actions","Source ID"],"What evidence changes the decision?",(32,724,1376,105),530)
    tx(p2,"foot","Frontier includes modeling assumptions, not borrower or market quotes. Base and stress are alternatives, not additive outcomes.",(32,845,1376,38),600,14,MUTED)
    containers={p:[] for p in pages}
    fields={"Projects":{k:"Column" for k,_ in project_cols}|{k:"Measure" for k in measures},"Stress":{k:"Column" for k,_ in stress_cols}}
    roles={"card":{"Values"},"slicer":{"Values"},"tableEx":{"Values"},"clusteredBarChart":{"Category","Y"},"textbox":set()}
    for path,data in out.items():
        if not path.endswith((".json",".pbip",".pbir",".pbism")): continue
        doc=json.loads(data)
        if not doc["$schema"].startswith(ROOT): raise ValueError(path+": unexpected schema")
        if not path.endswith("/visual.json"): continue
        v=doc["visual"]
        bindings=v.get("query",{}).get("queryState",{})
        if set(bindings)!=roles[v["visualType"]]: raise ValueError(path+": incompatible roles")
        for binding in bindings.values():
            for projection in binding["projections"]:
                [(typ,ref)]=projection["field"].items()
                if fields[ref["Expression"]["SourceRef"]["Entity"]][ref["Property"]]!=typ: raise ValueError(path+": unresolved field")
        rect=doc["position"]
        siblings=containers[path.split("/")[3]]
        for old in siblings:
            if (max(old["x"],rect["x"])<min(old["x"]+old["width"],rect["x"]+rect["width"])
                and max(old["y"],rect["y"])<min(old["y"]+old["height"],rect["y"]+rect["height"])):
                raise ValueError(path+": overlapping visual")
        siblings.append(rect)
    if Path(json.loads(out[NAME+".pbip"])["artifacts"][0]["report"]["path"],"definition.pbir").as_posix() not in out:
        raise ValueError("PBIP report path does not resolve")
    if (Path(REPORT)/json.loads(out[REPORT+"/definition.pbir"])["datasetReference"]["byPath"]["path"]).parts[-1]!=MODEL:
        raise ValueError("PBIR semantic model path does not resolve")
    hashes={name+".json":hashlib.sha256((data_root/(name+".json")).read_bytes()).hexdigest() for name in docs}
    return out,{"revision":rev,"fingerprint":fingerprint,"screened":len(elig),"technical_blocks":len(blocked),"stress":len(stress_rows),"empty_frontiers":sum(row[6].startswith("EMPTY") for row in project_rows),"report_files":len(out),"input_sha256":hashes}

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--repo",type=Path,default=Path(__file__).resolve().parent.parent);mode=a.add_mutually_exclusive_group();mode.add_argument("--write",type=Path);mode.add_argument("--check",type=Path);args=a.parse_args()
    out,result=build(args.repo)
    if args.write:
        if args.write.exists(): a.error("--write must be a new folder")
        for path,body in out.items():
            target=args.write/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(body,encoding="utf-8",newline="\n")
    if args.check:
        for path,body in out.items():
            target=args.check/path
            if not target.is_file() or target.read_text(encoding="utf-8")!=body:
                a.error("generated file missing or differs: "+path)
        result["matched_project_files"]=len(out)
    print(json.dumps(result,indent=2))

