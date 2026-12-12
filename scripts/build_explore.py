"""Generate exploratory commercial clusters from validated Taiwan OSM POI tiles."""
import json, math
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/"data"; P=D/"poi"
m=json.loads((P/"manifest.json").read_text())
geo=json.loads((D/"district-locations.json").read_text())["districts"]
def distance(a,b,c,d):
    h=math.sin(math.radians(c-a)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(d-b)/2)**2
    return 6371000*2*math.asin(min(1,math.sqrt(h)))
def inside(x,y,r):
    hit=False
    for (a,b),(c,d) in zip(r,r[1:]+r[:1]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:hit=not hit
    return hit
bounds=[]
for name,g in geo.items():
    for poly in g["polygons"]:
        r=poly[0]; xs=[p[0] for p in r];ys=[p[1] for p in r]
        bounds.append((min(xs),min(ys),max(xs),max(ys),name,poly))
def district(lat,lon):
    for x,y,X,Y,name,poly in bounds:
        if x<=lon<=X and y<=lat<=Y and inside(lon,lat,poly[0]) and not any(inside(lon,lat,r) for r in poly[1:]):return name
    return None
SCALE=250; R=500
bins=defaultdict(list)
def cell(lat,lon):return math.floor(lat*SCALE),math.floor(lon*SCALE)
seen=set();n=0
for key,count in m["cells"].items():
    a=json.loads((P/"grid"/(key+".json")).read_text())
    if len(a)!=count:raise ValueError("Tile count mismatch "+key)
    n+=len(a)
    for p in a:
        ident=(p["type"],p["id"])
        if ident in seen:continue
        seen.add(ident);bins[cell(p["lat"],p["lon"])].append(p)
if n!=m["total"]:raise ValueError("National total mismatch")
FOOD={"restaurant","cafe","fast_food","ice_cream","food_court"}
SERVICES={"pharmacy","clinic","doctors","dentist","veterinary","bank","post_office","language_school","music_school","driving_school","prep_school","kindergarten","childcare","marketplace"}
LEISURE={"fitness_centre","sports_centre","dance","swimming_pool"}
TOURISM={"hotel","hostel","guest_house","motel"}
HEALTH={"clinic","doctor","dentist","physiotherapist","optometrist"}
def primary(t):
    if t.get("shop"):return "shop:"+t["shop"]
    for k,allowed in (("amenity",FOOD|SERVICES),("leisure",LEISURE),("tourism",TOURISM),("healthcare",HEALTH),("office",{"educational_institution"})):
        if t.get(k) in allowed:return k+":"+t[k]
    return None
def commercial(t):return primary(t) is not None
def cuisines(t):
    return {x.strip().lower().replace(" ","_").replace("-","_") for x in t.get("cuisine","").split(";") if x.strip()}

candidates=defaultdict(list)
for k,a in bins.items():
    shops=[p for p in a if commercial(p["tags"])]
    if not shops:continue
    cy=sum(p["lat"] for p in shops)/len(shops);cx=sum(p["lon"] for p in shops)/len(shops)
    center=min(shops,key=lambda p:distance(cy,cx,p["lat"],p["lon"]))
    lat,lon=center["lat"],center["lon"];name=district(lat,lon)
    if not name:continue
    dy=R/110000;dx=dy/math.cos(math.radians(lat));counts=dict(retail=0,food=0,transport=0,parking=0,shoes=0,clothes=0,beauty=0,total=0);anchors=[];types=defaultdict(int);cuisine_combos=defaultdict(int)
    for y in range(math.floor((lat-dy)*SCALE),math.floor((lat+dy)*SCALE)+1):
        for x in range(math.floor((lon-dx)*SCALE),math.floor((lon+dx)*SCALE)+1):
            for p in bins.get((y,x),[]):
                dd=distance(lat,lon,p["lat"],p["lon"])
                if dd>R:continue
                t=p["tags"];shop=t.get("shop");amen=t.get("amenity")
                counts["total"]+=1
                key=primary(t)
                if key:types[key]+=1
                if key and key.startswith("amenity:") and amen in FOOD:
                    counts["food"]+=1
                    tags=cuisines(t)
                    if tags:cuisine_combos[";".join(sorted(tags))]+=1
                elif key:
                    counts["retail"]+=1
                    if shop in ("shoes","clothes"):counts[shop]+=1
                    if shop in ("beauty","cosmetics"):counts["beauty"]+=1
                elif amen=="parking":counts["parking"]+=1
                else:counts["transport"]+=1
                label=t.get("name:zh-Hant") or t.get("name")
                if label and commercial(t):anchors.append((dd,label))
    activity=counts["retail"]+counts["food"]
    if activity<5:continue
    anchors.sort();names=list(dict.fromkeys(x[1] for x in anchors))[:3]
    candidates[name[:3]].append(dict(area=name,lat=lat,lon=lon,counts=counts,types=dict(types),cuisines=dict(cuisine_combos),anchors=names,activity=activity))
out={}
for county,rows in candidates.items():
    rows.sort(key=lambda p:(-p["activity"],-p["counts"]["transport"],p["lat"],p["lon"]))
    # First preserve the strongest qualifying candidate in each district; then add distinct clusters.
    chosen=[]; used=set()
    for p in rows:
        if p["area"] in used:continue
        chosen.append(p);used.add(p["area"])
    limit=max(60,len(chosen))
    for p in rows:
        if len(chosen)>=limit:break
        if any(distance(p["lat"],p["lon"],q["lat"],q["lon"])<900 for q in chosen):continue
        chosen.append(p)
    chosen.sort(key=lambda p:(-p["activity"],-p["counts"]["transport"],p["lat"],p["lon"]))
    out[county]=chosen
if len(out)!=22:raise ValueError("Too few county clusters "+str(len(out)))
if "cuisine" in m.get("features",[]) and not any(p["cuisines"] for rows in out.values() for p in rows):raise ValueError("Missing cuisine coverage")
obj=dict(schema=3 if "cuisine" in m.get("features",[]) else 2,features=m.get("features",[]),radius=R,source=m["source"],fetchedAt=m["fetchedAt"],osmUpdated=m.get("osmUpdated"),method="500m circle; candidate from commercial POI cluster; min 5 retail/food records; strongest qualifying point per district first; additional points separated by 900m; up to 60 per county; not official trade areas or footfall",counties=out,total=sum(map(len,out.values())))
(D/"explore.json").write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print("explore",obj["total"],"counties",len(out),{k:len(v) for k,v in out.items()},flush=True)
