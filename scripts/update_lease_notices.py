"""Fetch official public lease notices; never interpret bid base as monthly rent."""
import csv,io,json,re,urllib.request
from datetime import datetime,timedelta,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/"data"
now=datetime.now(timezone(timedelta(hours=8)))
districts=json.loads((D/"district-locations.json").read_text())["districts"]
sources={"notices":["https://od.fnp.gov.tw/api/Json/9656","https://od.fnp.gov.tw/api/CSV/9656"],"advance":["https://esvc.fnp.gov.tw/openDataSource?area=all&format=json&source=RtSale"]}
def norm(s):return re.sub(r"\s+","",str(s or "")).replace("台","臺")
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Linda-OpenData/1.0","Accept":"application/json,text/csv,*/*"})
    with urllib.request.urlopen(req,timeout=45) as r:return r.read()
def decode(b):
    for enc in ("utf-8-sig","cp950"):
        try:return b.decode(enc)
        except UnicodeError:pass
    raise ValueError("encoding")
def read(url):
    s=decode(get(url))
    if s.lstrip().startswith("<"):raise ValueError("HTML instead of data")
    if "/CSV/" in url:return list(csv.DictReader(io.StringIO(s)))
    j=json.loads(s)
    if isinstance(j,list):return j
    if isinstance(j,dict):
        print("JSON root keys",list(j),flush=True)
        def candidates(obj):
            if isinstance(obj,list):
                if obj and all(isinstance(x,dict) for x in obj) and any(field(x,"mark","不動產標示") for x in obj):yield obj
                else:
                    for x in obj:yield from candidates(x)
            elif isinstance(obj,dict):
                for v in obj.values():yield from candidates(v)
        found=list(candidates(j))
        if len(found)==1:return found[0]
    raise ValueError("unrecognized JSON structure")
def field(r,*keys):
    def canonical(k):return re.sub(r"[-_\s]","",str(k)).lower()
    lookup={canonical(k):v for k,v in r.items()}
    for k in keys:
        v=lookup.get(canonical(k))
        if v is not None and str(v).strip():return str(v).strip()
    return ""
def parse_date(s):
    m=re.search(r"(\d{3,4})\D+(\d{1,2})\D+(\d{1,2})",s)
    if not m:return None
    y,mo,d=map(int,m.groups())
    if y<1911:y+=1911
    try:return datetime(y,mo,d).date().isoformat()
    except ValueError:return None
def normalize(r,kind):
    mark=field(r,"mark","不動產標示","標租不動產標示")
    if not mark:return None
    text=norm(mark); area=next((k for k in districts if k in text),None)
    if not area:
        # Accept district only if the same county is explicit in the source.
        county=next((c for c in {k[:3] for k in districts} if c in text),None)
        if county:
            hits=[k for k in districts if k.startswith(county) and k[3:] in text]
            if len(hits)==1:area=hits[0]
    stop=field(r,"stop","是否停標")
    bid=field(r,"bid_date","開標日期")
    date=parse_date(bid)
    state="預告" if kind=="advance" else "需確認"
    if kind=="notices":
        if stop in ("是","Y","y","1","true","True","停標"):state="停標"
        elif date and date<now.date().isoformat():state="已過開標日"
        elif date:state="開標日未到（請核對公告）"
    url=field(r,"bulletin_url","招標公告")
    if url.startswith("http://esvc.fnp.gov.tw/"):url="https://"+url[len("http://"):]
    if not url.startswith("https://"):url=""
    return {"area":area,"mark":mark,"agency":field(r,"name","單位"),"type":field(r,"type","租約類別"),"bidDate":bid,"postDate":field(r,"post_date","公告日期","teaser-date","teaser_date"),"state":state,"basePrice":field(r,"base_price","競標底價"),"rentArea":field(r,"rent_area","出租面積_平方公尺","rent-area"),"use":field(r,"use","使用分區或使用地類別"),"restriction":field(r,"restriction","使用限制"),"period":field(r,"rent_period","租約期限"),"url":url}
old={}
try:old=json.loads((D/"lease-notices.json").read_text())["sources"]
except Exception:pass
result={}
for kind,urls in sources.items():
    errors=[]
    for url in urls:
        try:
            raw=read(url)
            if raw:print(kind,"source fields",list(raw[0]),flush=True)
            if not all(isinstance(x,dict) for x in raw):raise ValueError("invalid rows")
            rows=[x for r in raw if (x:=normalize(r,kind))]
            if raw and len(rows)!=len(raw):raise ValueError("unrecognized property fields")
            result[kind]={"ok":True,"source":url,"updated":now.isoformat(),"rows":rows}
            print(kind,"records",len(rows),"matched areas",sum(bool(x["area"]) for x in rows),"states", {s:sum(x["state"]==s for x in rows) for s in set(x["state"] for x in rows)},flush=True)
            break
        except Exception as e:errors.append(str(e)[:160]);print(kind,url,type(e).__name__,str(e)[:160],flush=True)
    if kind not in result:result[kind]={**old.get(kind,{"rows":[]}),"ok":False,"error":"; ".join(errors)}
(D/"lease-notices.json").write_text(json.dumps({"schema":1,"attempted":now.isoformat(),"sources":result},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
