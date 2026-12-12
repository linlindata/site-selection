"""Aggregate official telecom and active business registrations; publish no individual taxpayer records."""
import csv,io,json,re,zipfile,urllib.request
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime,timezone,timedelta
D=Path(__file__).resolve().parents[1]/"data"
G=json.loads((D/"district-locations.json").read_text())["districts"]
NOW=datetime.now(timezone(timedelta(hours=8)))
BASE="https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/"
SOURCES={
 "dayA":BASE+"F12D8CDB-7758-40FB-8C27-D19987BA5ECB/resource/BDF2E4C1-4F45-48F6-B1BB-4D0AD17F3272/download",
 "dayB":BASE+"F12D8CDB-7758-40FB-8C27-D19987BA5ECB/resource/8912D1ED-D811-419F-8BB6-BAB47260146E/download",
 "night":BASE+"556056F7-2418-493E-B2F8-B94E9F376728/resource/3A0FB7B7-B4DC-4637-9C14-3777E21C3497/download",
 "trips":BASE+"9FFBDD8E-E4C5-4727-BB0F-4D1C79C915AE/resource/D5F965F9-AEFD-4108-9D33-DE3668CD8D18/download",
 "business":"https://eip.fia.gov.tw/data/BGMOPEN1.zip"}
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Linda-OpenData/1.0","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=150) as r:return r.read()
def decode(b):
    for enc in ("utf-8-sig","cp950","big5"):
        try:return b.decode(enc)
        except UnicodeDecodeError:pass
    raise ValueError("CSV encoding not recognized")
def norm(s):return re.sub(r"\s+","",str(s or "")).replace("台","臺").replace("\ufeff","")
def integer(s):
    s=str(s or "").replace(",","").strip()
    return int(s) if s.isdecimal() else None
def period(s):
    m=re.fullmatch(r"(\d{3,4})Y(\d{1,2})M",str(s).strip(),re.I)
    if m:
        y,mo=map(int,m.groups())
        if y<1911:y+=1911
        if 1<=mo<=12:return f"{y}-{mo:02d}"
    return str(s).strip()
def telecom(kind):
    url=SOURCES[kind]; raw=list(csv.reader(io.StringIO(decode(get(url)))))
    if not raw:raise ValueError("empty CSV")
    print(kind,"header",raw[0],"sample",raw[1:3],flush=True)
    header=[norm(x) for x in raw[0]]
    expected={"dayA":11,"dayB":11,"night":7,"trips":13}[kind]
    if len(header)!=expected:raise ValueError("unexpected column count")
    if kind.startswith("day") and not ("DAY_WORK" in header and "DAY_WEEKEND" in header):raise ValueError("unexpected day headers")
    keys=["workAM","workPM","workDay","weekendAM","weekendPM","weekendDay"] if kind.startswith("day") else ["workNight","weekendNight"] if kind=="night" else ["workMorning","workNoon","workAfternoon","workEvening","weekendMorning","weekendNoon","weekendAfternoon","weekendEvening"]
    # Check meaning of all fields in the original header; do not guess new schemas.
    if kind=="night" and not (("平日" in header[4] and "假日" in header[5]) or ("WORK" in header[4].upper() and "WEEKEND" in header[5].upper())):raise ValueError("unrecognized night columns")
    if kind=="trips" and not (all("平日" in x for x in header[4:8]) and all("假日" in x for x in header[8:12]) or all("WORK" in x.upper() for x in header[4:8]) and all("WEEKEND" in x.upper() for x in header[8:12])):raise ValueError("unrecognized trip columns")
    by=defaultdict(dict)
    for row in raw[1:]:
        if len(row)!=expected:continue
        k=norm(row[1])+norm(row[3])
        if k not in G:continue
        vals=[integer(x) for x in row[4:-1]]
        if any(x is None for x in vals):continue
        p=period(row[-1])
        if k in by[p]:raise ValueError("duplicate district "+k)
        by[p][k]=dict(zip(keys,vals))
    valid=[(p,d) for p,d in by.items() if len(d)>=350 and len({k[:3] for k in d})==22]
    if not valid:raise ValueError("insufficient district coverage "+str({k:len(v) for k,v in by.items()}))
    p,d=max(valid,key=lambda x:x[0]);print(kind,p,len(d),flush=True)
    return {"source":url,"period":p,"districts":d,"count":len(d),"updated":NOW.isoformat()}
def business():
    url=SOURCES["business"]; b=get(url); print("business compressed bytes",len(b),flush=True)
    agg=defaultdict(lambda:{"total":0,"codes":Counter(),"established":Counter()}); names={}; total=matched=0; seen=set()
    # Parse each file in ZIP, count active registrations by primary industry only.
    # Do not publish addresses, names, tax IDs or capital values.
    keys=sorted(G,key=len,reverse=True)
    bycity=defaultdict(list)
    for k in keys:bycity[k[:3]].append(k)
    addr_re=re.compile("^("+"|".join(re.escape(x) for x in bycity)+")")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for entry in z.infolist():
            if entry.is_dir() or not entry.filename.lower().endswith((".csv",".txt")):continue
            raw=decode(z.read(entry)); reader=csv.DictReader(io.StringIO(raw))
            h={norm(k):k for k in reader.fieldnames or []}
            required=["營業地址","統一編號","行業代號","名稱","設立日期"]
            if not all(k in h for k in required):raise ValueError("unexpected business header "+str(list(h)))
            print("business member",entry.filename,entry.file_size,flush=True)
            for r in reader:
                total+=1
                uid=str(r.get(h["統一編號"],"")).strip()
                if not re.fullmatch(r"\d{8}",uid) or uid in seen:continue
                seen.add(uid)
                addr=norm(r.get(h["營業地址"])); m=addr_re.match(addr)
                if not m:continue
                k=next((x for x in bycity[m[0]] if addr.startswith(x)),None)
                if not k:continue
                matched+=1; a=agg[k];a["total"]+=1
                code=str(r.get(h["行業代號"],"")).strip()
                name=str(r.get(h["名稱"],"")).strip()
                if re.fullmatch(r"\d{6}",code):
                    a["codes"][code]+=1
                    if name:names[code]=name
                date=str(r.get(h["設立日期"],"")).strip()
                if re.fullmatch(r"\d{7}",date):
                    y=int(date[:3])+1911
                    if 1900<=y<=NOW.year:a["established"][str(y)]+=1
    if total<500000 or matched<500000 or matched/max(1,len(seen))<.8 or len(agg)<350:raise ValueError(f"coverage check {total} {matched} {len(agg)}")
    # Avoid exposing age-restricted industry lookup details; retain broad counts and permitted codes only.
    excluded=re.compile(r"菸|煙|酒|檳榔|博弈|賭|彩券|成人|色情|武器|槍|彈藥|毒品|爆竹|煙火|刀具")
    names={c:n for c,n in names.items() if not excluded.search(n)}
    for a in agg.values():a["codes"]={c:n for c,n in a["codes"].items() if c in names}
    print("business validated",total,len(seen),matched,len(agg),len(names),flush=True)
    return {"source":url,"updated":NOW.isoformat(),"count":total,"unique":len(seen),"matched":matched,"districts":agg,"industryNames":names}
status={}
for kind in SOURCES:
    try:
        obj=business() if kind=="business" else telecom(kind)
        dest=D/("intel-"+kind+".json")
        dest.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        status[kind]={"ok":True,"count":obj["count"],"period":obj.get("period")}
    except Exception as e:
        status[kind]={"ok":False,"error":str(e)[:300]};print(kind,type(e).__name__,str(e)[:300],flush=True)
(D/"intel-status.json").write_text(json.dumps({"attempted":NOW.isoformat(),"sources":status},ensure_ascii=False),encoding="utf-8")
