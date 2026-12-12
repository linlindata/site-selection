"""Use official ODRP014; publish village-level aggregates in district-specific files."""
import json,urllib.request,re
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import defaultdict
D=Path(__file__).resolve().parents[1]/"data"
NOW=datetime.now(timezone(timedelta(hours=8)))
def norm(s):return re.sub(r"\s+","",str(s or "")).replace("台","臺")
def read(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Linda-OpenData/1.0"}),timeout=90) as r:return json.load(r)
pop=json.loads((D/"population.json").read_text())
geo=json.loads((D/"district-locations.json").read_text())["districts"]
period=pop["period"];base="https://www.ris.gov.tw/rs-opendata/api/v1/datastore/ODRP014/"+period
one=read(base+"?page=1");n=int(one.get("totalPage",0))
if not 1<=n<=1000:raise ValueError("pagination")
data=list(one["responseData"])
for i in range(2,n+1):
    part=read(base+"?page="+str(i))["responseData"]
    if not part:raise ValueError("empty page")
    data.extend(part)
out=defaultdict(list);seen=set()
groups=[(0,14),(15,24),(25,34),(35,44),(45,54),(55,64),(65,100)]
for r in data:
    k=norm(r.get("site_id"));v=norm(r.get("village"))
    if k not in geo or not v or v in ("合計","總計"):continue
    if (k,v) in seen:raise ValueError("duplicate "+k+v)
    seen.add((k,v))
    p=int(r["people_total"]);f=int(r["people_total_f"]);h=int(r["household_no"])
    ages=[[int(r[f"people_age_{i:03d}_{sex}" if i<100 else f"people_age_100up_{sex}"]) for i in range(101)] for sex in ("m","f")]
    if sum(ages[1])!=f or sum(map(sum,ages))!=p or min(x for a in ages for x in a)<0:raise ValueError("age mismatch")
    out[k].append({"name":v,"population":p,"households":h,"male":p-f,"female":f,"ageMale":ages[0],"ageFemale":ages[1]})
if set(out)!=set(pop["districts"]) or len(seen)<7000:raise ValueError("coverage")
for k,vs in out.items():
    p=pop["districts"][k]
    for key in ("population","households","male","female"):
        if sum(v[key] for v in vs)!=p[key]:raise ValueError("district mismatch "+k+key)
    for key in ("ageMale","ageFemale"):
        if [sum(v[key][i] for v in vs) for i in range(101)]!=p[key]:raise ValueError("district age mismatch "+k)
folder=D/"villages";folder.mkdir(exist_ok=True)
manifest={}
for k,vs in out.items():
    code=str(geo[k]["code"])
    if not re.fullmatch(r"\d+",code):raise ValueError("district code")
    manifest[k]={"code":code,"count":len(vs)}
    (folder/(code+".json")).write_text(json.dumps({"area":k,"period":period,"source":base,"villages":vs},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
(D/"village-manifest.json").write_text(json.dumps({"period":period,"source":base,"updated":NOW.isoformat(),"total":len(seen),"districts":manifest},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print("validated villages",len(seen),"districts",len(out),period)
