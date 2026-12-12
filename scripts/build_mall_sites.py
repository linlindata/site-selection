"""Build a selectable mall/department store catalogue from validated national OSM tiles."""
import json,math,re,unicodedata
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parents[1]/"data"; P=D/"poi"
m=json.loads((P/"manifest.json").read_text())
geo=json.loads((D/"district-locations.json").read_text())["districts"]
bounds=[]
for name,g in geo.items():
    for poly in g["polygons"]:
        ring=poly[0];xs=[p[0] for p in ring];ys=[p[1] for p in ring]
        bounds.append((min(xs),min(ys),max(xs),max(ys),name,poly))
def inside(x,y,r):
    hit=False
    for (a,b),(c,d) in zip(r,r[1:]+r[:1]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:hit=not hit
    return hit
def district(lat,lon):
    for x,y,X,Y,name,poly in bounds:
        if x<=lon<=X and y<=lat<=Y and inside(lon,lat,poly[0]) and not any(inside(lon,lat,r) for r in poly[1:]):return name
def norm(s):
    return re.sub(r"[\s\-－・．·()（）]+","",unicodedata.normalize("NFKC",s).lower().replace("台","臺"))
def distance(a,b):
    return math.hypot((a["lat"]-b["lat"])*111000,(a["lon"]-b["lon"])*111000*math.cos(math.radians(a["lat"])))
rows=[];total=0;unnamed=0;unmapped=0
for key,count in m["cells"].items():
    a=json.loads((P/"grid"/(key+".json")).read_text())
    if len(a)!=count:raise ValueError("tile count mismatch "+key)
    total+=len(a)
    for p in a:
        t=p["tags"];kind=t.get("shop")
        if kind not in ("mall","department_store"):continue
        name=(t.get("name:zh-Hant") or t.get("name") or "").strip()
        if not name:unnamed+=1;continue
        area=district(p["lat"],p["lon"])
        if not area:unmapped+=1;continue
        rows.append({"id":p["type"]+"/"+str(p["id"]),"name":name,"kind":kind,"area":area,"lat":p["lat"],"lon":p["lon"]})
if total!=m["total"]:raise ValueError("national coverage mismatch")
# Prefer mapped building area over a duplicate node for the same name, within 180m.
rows.sort(key=lambda r:(0 if r["id"].startswith("relation/") else 1 if r["id"].startswith("way/") else 2,r["id"]))
kept=[];dupes=0
for r in rows:
    if any(norm(r["name"])==norm(x["name"]) and distance(r,x)<180 for x in kept):dupes+=1;continue
    kept.append(r)
kept.sort(key=lambda r:(r["area"],r["name"]))
if len(kept)<50 or len({r["area"][:3] for r in kept})<10:raise ValueError("catalogue coverage too low")
out={"schema":1,"source":m["source"],"fetchedAt":m["fetchedAt"],"osmUpdated":m.get("osmUpdated"),"total":len(kept),"counts":dict(Counter(r["kind"] for r in kept)),"countyCounts":dict(Counter(r["area"][:3] for r in kept)),"excludedUnnamed":unnamed,"excludedUnmapped":unmapped,"mergedDuplicates":dupes,"sites":kept}
(D/"mall-sites.json").write_text(json.dumps(out,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print("validated mall sites",out["total"],out["counts"],out["countyCounts"],"duplicates",dupes,flush=True)
