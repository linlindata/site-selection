"""Refresh official rail passenger counts. Do not use station trips as pedestrian footfall."""
import csv,io,json,re,calendar,urllib.request
from datetime import datetime,timezone,timedelta
from collections import defaultdict
from pathlib import Path
D=Path(__file__).resolve().parents[1]/"data"
NOW=datetime.now(timezone(timedelta(hours=8)))
INDEX="https://data.taipei/api/dataset/63f31c7e-7fc3-418b-bd82-b95158755b4d/resource/eb481f58-1238-4cff-8caa-fa7bb20cb4f4/download"
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Linda-OpenData/1.0","Accept":"*/*"}),timeout=150) as r:return r.read()
def csvrows(b):
    for enc in ("utf-8-sig","cp950","big5"):
        try:return csv.DictReader(io.StringIO(b.decode(enc)))
        except UnicodeDecodeError:pass
    raise ValueError("encoding")
def norm(s):return re.sub(r"\s+","",str(s or "")).replace("台","臺")
def num(s):return int(str(s).replace(",","").strip())
def taipei():
    idx=list(csvrows(get(INDEX))); choices=[]
    for r in idx:
        try:y,m=int(r["西元年"]),int(r["月"]);url=r["URL"].replace("http://","https://",1)
        except (KeyError,ValueError):continue
        if 1<=m<=12 and (y,m)<(NOW.year,NOW.month) and url.startswith("https://tcgmetro.blob.core.windows.net/"):choices.append((y,m,url))
    if not choices:raise ValueError("no dated OD files")
    y,m,url=max(choices)
    reader=csvrows(get(url));print("Taipei OD columns",reader.fieldnames,flush=True)
    cols={norm(k):k for k in reader.fieldnames or []}
    def col(*opts):
        for k in opts:
            if k in cols:return cols[k]
        raise ValueError("unknown OD header "+str(cols))
    dcol=col("日期","年月日");hcol=col("時段","時間");ocol=col("進站","進站站名");tcol=col("出站","出站站名");ncol=col("人次","旅運量")
    data=defaultdict(lambda:{"in":0,"out":0,"weekday":0,"weekend":0,"hour":[0]*24});dates=set();count=0
    for r in reader:
        day=datetime.strptime(r[dcol].strip().replace("/","-"),"%Y-%m-%d")
        if (day.year,day.month)!=(y,m):raise ValueError("date outside selected month")
        h=num(r[hcol]);n=num(r[ncol]);a,b=norm(r[ocol]),norm(r[tcol])
        if not 0<=h<24 or n<0 or not a or not b:raise ValueError("invalid OD row")
        dates.add(day.date());count+=1
        data[a]["in"]+=n;data[b]["out"]+=n
        for station in (a,b):
            v=data[station];v["weekend" if day.weekday()>=5 else "weekday"]+=n;v["hour"][h]+=n
    days=calendar.monthrange(y,m)[1]
    if len(dates)!=days or len(data)<100 or count<100000 or sum(v["in"] for v in data.values())!=sum(v["out"] for v in data.values()):raise ValueError("incomplete OD")
    wd=sum(d.weekday()<5 for d in dates);we=days-wd
    rows=[{"name":k,**v,"daily":round((v["in"]+v["out"])/days),"weekdayDaily":round(v["weekday"]/wd),"weekendDaily":round(v["weekend"]/we)} for k,v in data.items()]
    return {"source":url,"catalog":INDEX,"period":f"{y}-{m:02}","count":count,"stations":rows,"days":days,"unit":"進出站人次合計"}
def rail():
    # Obtain exact download links from the official catalogue, not an invented resource ID.
    page=get("https://data.gov.tw/dataset/8792").decode("utf-8")
    links=re.findall(r'https?://ods\.railway\.gov\.tw/tra-ods-web/ods/download/dataResource/[a-fA-F0-9]+',page)
    links=list(dict.fromkeys(links))
    if not links:raise ValueError("no official rail resource URLs")
    best=None
    for url in links[:10]:
        try:
            j=json.loads(get(url))
            if not isinstance(j,list) or not j or not all(k in j[0] for k in ("trnOpDate","staCode","gateInComingCnt","gateOutGoingCnt")):continue
            # Process only the latest complete month in this resource.
            by=defaultdict(lambda:defaultdict(lambda:{"in":0,"out":0,"dates":set()}));seen=set()
            for r in j:
                d=re.sub(r"\D","",str(r["trnOpDate"]))
                if len(d)!=8:continue
                day=datetime.strptime(d,"%Y%m%d");key=(day.year,day.month);station=str(r["staCode"])
                if (key,day.day,station) in seen:raise ValueError("duplicate")
                seen.add((key,day.day,station));v=by[key][station];v["in"]+=num(r["gateInComingCnt"]);v["out"]+=num(r["gateOutGoingCnt"]);v["dates"].add(day.day)
            for (y,m),stations in sorted(by.items(),reverse=True):
                days=calendar.monthrange(y,m)[1]
                valid=[(k,v) for k,v in stations.items() if len(v["dates"])==days]
                if (y,m)>=(NOW.year,NOW.month) or len(valid)<180:continue
                if best is None or (y,m)>best[0]:best=((y,m),url,valid,days)
                break
        except Exception as e:print("rail resource skipped",type(e).__name__,str(e)[:120],flush=True)
    if not best:raise ValueError("no complete month")
    (y,m),url,valid,days=best
    if y< NOW.year-1:raise ValueError("rail source too old")
    raw=json.loads(get("https://ods.railway.gov.tw/tra-ods-web/ods/download/dataResource/0518b833e8964d53bfea3f7691aea0ee"))
    names={str(x["stationCode"]):x for x in raw}
    rows=[]
    for k,v in valid:
        x=names.get(k)
        if not x:continue
        rows.append({"name":norm(x["stationName"]),"code":k,"address":str(x.get("stationAddrTw","")),"in":v["in"],"out":v["out"],"daily":round((v["in"]+v["out"])/days)})
    if len(rows)<180:raise ValueError("station mapping incomplete")
    return {"source":url,"period":f"{y}-{m:02}","count":len(valid)*days,"stations":rows,"days":days,"unit":"進出站人次合計"}
status={}
for k,fn in [("taipei",taipei),("rail",rail)]:
    try:
        obj=fn();obj["updated"]=NOW.isoformat()
        (D/("transit-"+k+".json")).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        status[k]={"ok":True,"period":obj["period"],"stations":len(obj["stations"]),"count":obj["count"]}
    except Exception as e:status[k]={"ok":False,"error":str(e)[:250]};print(k,type(e).__name__,str(e)[:250],flush=True)
(D/"transit-status.json").write_text(json.dumps({"updated":NOW.isoformat(),"sources":status},ensure_ascii=False),encoding="utf-8")
print(status,flush=True)
