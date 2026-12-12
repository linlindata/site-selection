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
KEYS=("name","name:zh-Hant","shop","amenity","railway","highway","cuisine","leisure","tourism","healthcare","office")
FOOD={"restaurant","cafe","fast_food","ice_cream","food_court"}
SERVICES={"pharmacy","clinic","doctors","dentist","veterinary","bank","post_office","language_school","music_school","driving_school","prep_school","kindergarten","childcare","marketplace"}
LEISURE={"fitness_centre","sports_centre","dance","swimming_pool"}
TOURISM={"hotel","hostel","guest_house","motel"}
HEALTH={"clinic","doctor","dentist","physiotherapist","optometrist"}
records=defaultdict(list)
GRID=40
cells=defaultdict(list)

def matches(t):
    return bool(t.get("shop")) or t.get("amenity") in FOOD|SERVICES|{"parking"} or t.get("leisure") in LEISURE or t.get("tourism") in TOURISM or t.get("healthcare") in HEALTH or t.get("office")=="educational_institution" or t.get("railway") in ("station","halt","subway_entrance") or t.get("highway")=="bus_stop"
def distance(a,b,c,d):
    x=math.sin(math.radians(c-a)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(d-b)/2)**2
    return 6371000*2*math.asin(min(1,math.sqrt(x)))
def add(kind,id,t,lat,lon):
    if not all(map(math.isfinite,(lat,lon))):return
    record={"type":kind,"id":id,"lat":round(lat,7),"lon":round(lon,7),"tags":{k:t[k] for k in KEYS if k in t}}
    cell=f"{math.floor(lat*GRID)}_{math.floor(lon*GRID)}"
    cells[cell].append(record)
    for key,(a,b) in SITES.items():
        if distance(a,b,lat,lon)<=R+15:
            records[key].append(record)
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
total=sum(len(a) for a in cells.values())
if total<50000 or len(cells)<100:raise SystemExit(f"National index failed validation: {total} points / {len(cells)} cells")
# Validate all preset areas before publishing the national index.
if any(len(records[k])<100 for k in SITES):raise SystemExit("Preset coverage check failed")
grid_dir=OUT/"grid";grid_dir.mkdir(exist_ok=True)
for key,a in cells.items():
    (grid_dir/(key+".json")).write_text(json.dumps(a,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
for old in grid_dir.glob("*.json"):
    if old.stem not in cells:old.unlink()
manifest={"schema":1,"features":["cuisine","services-v1"],"scale":GRID,"source":SOURCE,"osmUpdated":stamp or None,"fetchedAt":now,"total":total,"cells":{k:len(v) for k,v in cells.items()},"coverage":"Taiwan Geofabrik extract; map records, not a complete census"}
(OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print("national grid",total,len(cells),flush=True)
status={}
for key,center in SITES.items():
    a=records[key]
    if len(a)<100:
        print(key,"coverage check failed",len(a),flush=True);status[key]=False;continue
    obj={"center":list(center),"coverageMeters":R,"features":["cuisine","services-v1"],"source":SOURCE,"osmUpdated":stamp or None,"fetchedAt":now,"elements":a}
    (OUT/(key+".json")).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    status[key]=True;print(key,len(a),flush=True)
(OUT/"status.json").write_text(json.dumps({"attempted":now,"success":status}),encoding="utf-8")
if not all(status.values()):raise SystemExit("One or more presets failed coverage verification")
