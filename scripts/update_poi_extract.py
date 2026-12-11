"""Build offline trade-area POIs from the public Taiwan OSM extract."""
import json, math, sys, osmium
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"/"poi"; OUT.mkdir(parents=True,exist_ok=True)
SITES={"taipei-zhongshan":(25.052,121.521),"taipei-xinyi":(25.041,121.565),"taichung-xitun":(24.163,120.647),"kaohsiung-center":(22.627,120.301)}
R=2000
SOURCE="https://download.geofabrik.de/asia/taiwan-latest.osm.pbf"
KEYS=("name","name:zh-Hant","shop","amenity","railway","highway")
records=defaultdict(list)
def matches(t):
    return bool(t.get("shop")) or t.get("amenity") in ("restaurant","cafe","fast_food","parking") or t.get("railway") in ("station","halt","subway_entrance") or t.get("highway")=="bus_stop"
def distance(a,b,c,d):
    x=math.sin(math.radians(c-a)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(d-b)/2)**2
    return 6371000*2*math.asin(min(1,math.sqrt(x)))
def add(kind,id,t,lat,lon):
    if not all(map(math.isfinite,(lat,lon))):return
    for key,(a,b) in SITES.items():
        if distance(a,b,lat,lon)<=R+15:
            records[key].append({"type":kind,"id":id,"lat":lat,"lon":lon,"tags":{k:t[k] for k in KEYS if k in t}})
class Handler(osmium.SimpleHandler):
    def node(self,n):
        if matches(n.tags) and n.location.valid():add("node",n.id,n.tags,n.location.lat,n.location.lon)
    def way(self,w):
        if not matches(w.tags):return
        loc=[(n.lat,n.lon) for n in w.nodes if n.location.valid()]
        if loc:add("way",w.id,w.tags,(min(x[0] for x in loc)+max(x[0] for x in loc))/2,(min(x[1] for x in loc)+max(x[1] for x in loc))/2)
    def area(self,a):
        if a.from_way() or not matches(a.tags):return
        try:
            geom=json.loads(osmium.geom.GeoJSONFactory().create_multipolygon(a))
            loc=[pt for polygon in geom["coordinates"] for ring in polygon for pt in ring]
            if loc:add("relation",a.orig_id(),a.tags,(min(x[1] for x in loc)+max(x[1] for x in loc))/2,(min(x[0] for x in loc)+max(x[0] for x in loc))/2)
        except Exception:pass
pbf=sys.argv[1]
with osmium.io.Reader(pbf) as reader:
    stamp=reader.header().get("osmosis_replication_timestamp")
Handler().apply_file(pbf,locations=True,idx="flex_mem")
now=datetime.now(timezone.utc).isoformat()
status={}
for key,center in SITES.items():
    a=records[key]
    if len(a)<100:
        print(key,"coverage check failed",len(a),flush=True);status[key]=False;continue
    obj={"center":list(center),"coverageMeters":R,"source":SOURCE,"osmUpdated":stamp or None,"fetchedAt":now,"elements":a}
    (OUT/(key+".json")).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    status[key]=True;print(key,len(a),flush=True)
(OUT/"status.json").write_text(json.dumps({"attempted":now,"success":status}),encoding="utf-8")
if not all(status.values()):raise SystemExit("One or more presets failed coverage verification")
