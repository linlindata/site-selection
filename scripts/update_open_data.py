import csv, io, json, re, statistics, zipfile, urllib.request
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"; OUT.mkdir(exist_ok=True)
NOW=datetime.now(timezone(timedelta(hours=8)))
# Explicit official county letter mapping (including merged cities).
CITIES={"A":"臺北市","B":"臺中市","C":"基隆市","D":"臺南市","E":"高雄市","F":"新北市","G":"宜蘭縣","H":"桃園市","I":"嘉義市","J":"新竹縣","K":"苗栗縣","M":"南投縣","N":"彰化縣","O":"新竹市","P":"雲林縣","Q":"嘉義縣","T":"屏東縣","U":"花蓮縣","V":"臺東縣","X":"澎湖縣","W":"金門縣","Z":"連江縣"}
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Linda-OpenData-Dashboard/1.0","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=70) as r: return r.read()
def norm(s):return re.sub(r"\s+","",str(s or "")).replace("台","臺").replace("\ufeff","")
def num(s):
    try:return float(str(s).replace(",","").strip())
    except (ValueError,TypeError):return None
def rows(b):
    for enc in ("utf-8-sig","cp950","big5"):
        try:
            return [{norm(k):v for k,v in r.items() if k is not None} for r in csv.DictReader(io.StringIO(b.decode(enc)))]
        except UnicodeDecodeError:pass
    raise ValueError("CSV encoding")
def field(r,*names):
    return next((r[norm(k)] for k in names if norm(k) in r),"")
def district(s,city=""):
    s=norm(s);city=norm(city)
    for c in CITIES.values():
        if s.startswith(c):city=c;s=s[len(c):];break
    if city in CITIES.values() and re.fullmatch(r".{1,12}[區市鎮鄉]",s):return city+s
    return None
def emit(name,data,source,period):
    if not data:raise ValueError("No validated records")
    dest=OUT/(name+".json")
    dest.write_text(json.dumps({"source":source,"period":period,"updated":NOW.isoformat(),"districts":data},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print(name,len(data))
def population():
    # ODRP014: village households and single-age population; use documented total columns.
    first=NOW.replace(day=1)
    for _ in range(4):
        first=(first-timedelta(days=1)).replace(day=1)
        period=f"{first.year-1911:03d}{first.month:02d}"
        base="https://www.ris.gov.tw/rs-opendata/api/v1/datastore/ODRP014/"+period
        try:
            one=json.loads(get(base+"?page=1"))
            if not one.get("responseData"):
                print(period,"empty",one.get("responseCode"),one.get("responseMessage"));continue
            total=int(one.get("totalPage",1))
            if not 1<=total<=1000:raise ValueError("Invalid pagination")
            data=list(one["responseData"])
            for p in range(2,total+1):
                obj=json.loads(get(base+"?page="+str(p)))
                if not obj.get("responseData"):raise ValueError("Missing page")
                data+=obj["responseData"]
            if len(data)<7000:raise ValueError("Incomplete national village coverage")
            seen=set(); agg=defaultdict(lambda:[0,0,0])
            for r in data:
                key=district(r.get("site_id"));v=norm(r.get("village"))
                if not key or not v or v in ("合計","總計"):continue
                if (key,v) in seen:raise ValueError("Duplicate village")
                vals=[num(r.get(k)) for k in ("people_total","household_no","people_total_f")]
                if any(v is None for v in vals):raise ValueError("Missing population column")
                seen.add((key,v));a=agg[key]
                for i,x in enumerate(vals):a[i]+=int(x)
            if len(agg)<350 or not 20_000_000<sum(a[0] for a in agg.values())<26_000_000:raise ValueError("Population coverage check failed")
            emit("population",{k:{"population":a[0],"households":a[1],"femalePct":round(a[2]*100/a[0],2) if a[0] else None} for k,a in agg.items()},base,period)
            return
        except Exception as e:print(period,type(e).__name__,str(e)[:300])
    raise ValueError("No complete recent population month")
def income():
    # National tax statistics: preserve official district totals; never average village medians.
    url="https://www.fia.gov.tw/WEB/fia/ias/ias111/111_165-9.csv"
    records=rows(get(url))
    print("income columns",list(records[0]) if records else [])
    data={};city="";area=None
    total_labels={"合計","總計","小計","總合計","全區","全鄉","全鎮","全市","全區合計","全鄉合計","全鎮合計","全市合計"}
    for r in records:
        raw=norm(field(r,"縣市別","縣市","縣市名稱"))
        d=norm(field(r,"鄉鎮市區","鄉鎮市區別"))
        v=norm(field(r,"村里","村里別"))
        # The national CSV uses a combined geography in its first column.
        # Recognize only explicit city/district text, never infer district from village name.
        new_area=None
        for label in (raw,d):
            if not label:continue
            for c in CITIES.values():
                if label.startswith(c):
                    if c!=city:area=None
                    city=c
                    break
            if label==city:
                area=None
                continue
            clean=re.sub(r"(合計|小計|總計)$","",label)
            candidate=district(clean,city)
            if candidate and candidate!=city:new_area=candidate
        if new_area:area=new_area
        if not area:continue
        is_total=(v in total_labels or v in (area,area[3:]) or v in (area+"合計",area[3:]+"合計"))
        if not is_total:continue
        n=num(field(r,"納稅單位(戶)","納稅單位"));a=num(field(r,"平均數","平均數(千元)"));m=num(field(r,"中位數","中位數(千元)"))
        if a is None or m is None or n is None or min(a,m,n)<=0:continue
        value={"average":round(a*1000),"median":round(m*1000),"taxUnits":int(n)}
        if area in data and data[area]!=value:raise ValueError("Ambiguous district totals "+area)
        data[area]=value
    print("income geography sample",[(field(r,"縣市別","縣市","縣市名稱"),field(r,"鄉鎮市區"),field(r,"村里")) for r in records[:15]],flush=True)
    print("income total labels",[(field(r,"縣市別","縣市"),field(r,"村里")) for r in records if "合計" in field(r,"村里") or "小計" in field(r,"村里")][:15],flush=True)
    print("income validated totals",len(data),flush=True)
    if len(data)<300 or len({k[:3] for k in data})<20:raise ValueError("National income district totals not confidently identified")
    emit("income",data,url,"111年度（2022）")
def rent():
    url="https://plvr.land.moi.gov.tw/opendata/lvr_landCcsv.zip"
    agg=defaultdict(list); periods=[]
    with zipfile.ZipFile(io.BytesIO(get(url))) as z:
        for name in z.namelist():
            m=re.search(r"(?:^|/)([a-z])_lvr_land_c\.csv$",name,re.I)
            if not m or m[1].upper() not in CITIES:continue
            city=CITIES[m[1].upper()]
            for r in rows(z.read(name)):
                typ=norm(field(r,"建物型態"));use=norm(field(r,"主要用途"))
                if not ("店面" in typ or "店鋪" in typ or "店舖" in typ or use in ("店面","店鋪","店舖")):continue
                key=district(field(r,"鄉鎮市區"),city)
                amount=num(field(r,"總額元","租金總額元","總價元"));area=num(field(r,"建物總面積平方公尺","建物移轉總面積平方公尺","租賃建物面積平方公尺"))
                if not key or not amount or not area or amount<=0 or area<=0:continue
                date=norm(field(r,"租賃年月日","交易年月日"))
                if date.isdigit() and len(date)>=5:periods.append(date[:5])
                agg[key].append((amount,amount/(area/3.305785)))
    data={k:{"samples":len(a),"median":round(statistics.median(x[0] for x in a)),"medianPing":round(statistics.median(x[1] for x in a))} for k,a in agg.items()}
    emit("rent",data,url,("訂約月份 "+min(periods)+"–"+max(periods) if periods else "本期發布批次"))
errors={}
for fn in (population,income,rent):
    try:fn()
    except Exception as e:errors[fn.__name__]=str(e);print(fn.__name__,str(e))
(OUT/"status.json").write_text(json.dumps({"attempted":NOW.isoformat(),"errors":errors},ensure_ascii=False),encoding="utf-8")
