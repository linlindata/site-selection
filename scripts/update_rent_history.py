"""Aggregate four completed quarterly official lease archives. Keep current batch separate."""
import csv,io,json,re,statistics,zipfile,urllib.request
from collections import defaultdict
from datetime import datetime,timezone,timedelta
from pathlib import Path
D=Path(__file__).resolve().parents[1]/"data"
NOW=datetime.now(timezone(timedelta(hours=8)))
CITIES={"A":"臺北市","B":"臺中市","C":"基隆市","D":"臺南市","E":"高雄市","F":"新北市","G":"宜蘭縣","H":"桃園市","I":"嘉義市","J":"新竹縣","K":"苗栗縣","M":"南投縣","N":"彰化縣","O":"新竹市","P":"雲林縣","Q":"嘉義縣","T":"屏東縣","U":"花蓮縣","V":"臺東縣","X":"澎湖縣","W":"金門縣","Z":"連江縣"}
G=json.loads((D/"district-locations.json").read_text())["districts"]
def norm(s):return re.sub(r"\s+","",str(s or "")).replace("台","臺").replace("\ufeff","")
def num(s):
    try:return float(str(s).replace(",","").strip())
    except (ValueError,TypeError):return None
def rows(b):
    for enc in ("utf-8-sig","cp950","big5"):
        try:return [{norm(k):v for k,v in r.items() if k is not None} for r in csv.DictReader(io.StringIO(b.decode(enc)))]
        except UnicodeDecodeError:pass
    raise ValueError("CSV encoding")
def field(r,*names):return next((r[norm(k)] for k in names if norm(k) in r),"")
def stats(a):
    return {"samples":len(a),"median":round(statistics.median(x[0] for x in a)),"medianPing":round(statistics.median(x[1] for x in a)),"q1Ping":round(statistics.quantiles([x[1] for x in a],n=4,method="inclusive")[0]) if len(a)>=4 else None,"q3Ping":round(statistics.quantiles([x[1] for x in a],n=4,method="inclusive")[2]) if len(a)>=4 else None}
quarter=NOW.year*4+(NOW.month-1)//3
seasons=[f"{q//4-1911}S{q%4+1}" for q in range(quarter-4,quarter)]
agg=defaultdict(list); months=defaultdict(lambda:defaultdict(list)); seen=set(); periods=[]; counts={};urls=[]
for season in seasons:
    url=f"https://plvr.land.moi.gov.tw/DownloadSeason?season={season}&type=zip&fileName=lvr_landcsv.zip"
    req=urllib.request.Request(url,headers={"User-Agent":"Linda-OpenData-Dashboard/1.0","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=150) as resp: b=resp.read()
    covered=set(); accepted=0; allrows=0
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for entry in z.infolist():
            m=re.search(r"(?:^|/)([a-z])_lvr_land_c\.csv$",entry.filename,re.I)
            if not m or m[1].upper() not in CITIES:continue
            city=CITIES[m[1].upper()];covered.add(city)
            records=rows(z.read(entry))
            for r in records:
                allrows+=1
                typ=norm(field(r,"建物型態"));use=norm(field(r,"主要用途"))
                if not ("店面" in typ or "店鋪" in typ or "店舖" in typ or use in ("店面","店鋪","店舖")):continue
                key=city+norm(field(r,"鄉鎮市區"))
                if key not in G:continue
                amount=num(field(r,"總額元","租金總額元","總價元"));area=num(field(r,"建物總面積平方公尺","建物移轉總面積平方公尺","租賃建物面積平方公尺"))
                date=norm(field(r,"租賃年月日","交易年月日"))
                if not amount or not area or amount<=0 or area<=0 or not re.fullmatch(r"\d{7}",date) or not 1<=int(date[3:5])<=12:continue
                serial=norm(field(r,"編號"))
                # Use the official serial across archives when present. No synthetic address identity.
                if serial:
                    ident=(city,serial)
                    if ident in seen:continue
                    seen.add(ident)
                sample=(amount,amount/(area/3.305785))
                agg[key].append(sample);months[key][date[:5]].append(sample);periods.append(date[:5]);accepted+=1
    if len(covered)<20 or allrows<1000 or accepted<100:raise ValueError(f"Invalid quarterly archive {season}: {len(covered)} cities, {allrows} rows, {accepted} shops")
    urls.append(url);counts[season]=accepted;print(season,len(covered),allrows,accepted,flush=True)
if len(agg)<100 or sum(counts.values())<500:raise ValueError("Too few historical rental records")
data={k:{**stats(a),"months":{m:stats(v) for m,v in sorted(months[k].items())}} for k,a in agg.items()}
obj={"schema":1,"source":"內政部不動產成交案件實際資訊資料供應系統","sources":urls,"period":"訂約月份 "+min(periods)+"–"+max(periods),"quarters":seasons,"quarterCounts":counts,"updated":NOW.isoformat(),"total":sum(counts.values()),"districts":data}
(D/"rent-history.json").write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print("validated",obj["total"],len(data),"qualified",sum(x["samples"]>=5 for x in data.values()),flush=True)
