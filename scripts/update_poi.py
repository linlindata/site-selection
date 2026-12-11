import json, urllib.request, urllib.parse, math, time
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"/"poi"; OUT.mkdir(parents=True,exist_ok=True)
SITES={"taipei-zhongshan":(25.052,121.521),"taipei-xinyi":(25.041,121.565),"taichung-xitun":(24.163,120.647),"kaohsiung-center":(22.627,120.301)}
ENDPOINTS=["https://overpass.private.coffee/api/interpreter","https://overpass-api.de/api/interpreter"]
R=2000
def request(url,q):
    req=urllib.request.Request(url,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":"LindaSiteSelection/1.0 (https://github.com/linlindata/site-selection)","Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req,timeout=70) as res: data=json.load(res)
    if data.get("remark") or not isinstance(data.get("elements"),list):raise ValueError("Incomplete Overpass response")
    return data
def build(key,lat,lon):
    dlat=R/111000;dlon=R/(111000*math.cos(math.radians(lat)))
    box=f"({lat-dlat:.6f},{lon-dlon:.6f},{lat+dlat:.6f},{lon+dlon:.6f})"
    q=f'[out:json][timeout:45];(nwr[shop]{box};nwr[amenity~"^(restaurant|cafe|fast_food|parking)$"]{box};nwr[railway~"^(station|halt|subway_entrance)$"]{box};nwr[highway=bus_stop]{box};);out center;'
    for url in ENDPOINTS:
        try:
            d=request(url,q)
            records=[]
            for e in d["elements"]:
                loc=e.get("center",e)
                if not isinstance(loc.get("lat"),(int,float)) or not isinstance(loc.get("lon"),(int,float)):continue
                t=e.get("tags",{})
                records.append({"type":e.get("type"),"id":e.get("id"),"lat":loc["lat"],"lon":loc["lon"],"tags":{k:t[k] for k in ("name","name:zh-Hant","shop","amenity","railway","highway") if k in t}})
            if not records:raise ValueError("Empty snapshot for urban preset")
            obj={"center":[lat,lon],"coverageMeters":R,"source":url,"osmUpdated":d.get("osm3s",{}).get("timestamp_osm_base"),"fetchedAt":datetime.now(timezone.utc).isoformat(),"elements":records}
            (OUT/(key+".json")).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
            print(key,len(records),url,flush=True);return True
        except Exception as e:print(key,url,type(e).__name__,str(e)[:200],flush=True)
    return False
status={}
for k,(lat,lon) in SITES.items():
    status[k]=build(k,lat,lon)
    time.sleep(3)
(OUT/"status.json").write_text(json.dumps({"attempted":datetime.now(timezone.utc).isoformat(),"success":status}),encoding="utf-8")
