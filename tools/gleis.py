# SPDX-License-Identifier: AGPL-3.0-or-later
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "shapely>=2.1", "pyproj>=3.6"]
# ///
"""Abzweige aus OpenStreetMap und Fahrspuren auf den Wiener Straßenflächen."""
import json
import numpy as np
from pyproj import Transformer
import shapely as sh
from wien import ASSETS, ORIGIN, SWITCHES, dump, fetch


def branches(line, switches):
    api = "https://api.openstreetmap.org/api/0.6/"
    route = json.loads(fetch("osm.json", api + "relation/1991686/full.json").read_bytes())
    main = {e["id"] for e in route["elements"] if e["type"]=="way"}
    pr = Transformer.from_crs(4326,31256,always_xy=True)
    for node,s in zip(SWITCHES,switches,strict=True):
        ways = json.loads(fetch(f"abzweig-{node}.json",api+f"node/{node}/ways.json").read_bytes())
        way, = [e["id"] for e in ways["elements"] if e["id"] not in main
                and e.get("tags",{}).get("railway")=="tram" and node in (e["nodes"][0],e["nodes"][-1])]
        raw = json.loads(fetch(f"gleis-{way}.json",api+f"way/{way}/full.json").read_bytes())
        coords = {e["id"]:(pr.transform(e["lon"],e["lat"])-ORIGIN)*[1,-1]
                  for e in raw["elements"] if e["type"]=="node"}
        nodes = next(e["nodes"] for e in raw["elements"] if e["type"]=="way")
        if nodes[0]!=node:
            nodes.reverse()
        points=np.array([coords[n] for n in nodes])
        path=sh.LineString(points)
        d=np.linspace(0,min(path.length,95),max(6,round(min(path.length,95))))
        points=sh.get_coordinates(path.interpolate(d))
        points+=(np.array(line.interpolate(s).coords[0])-points[0])*np.maximum(0,1-d[:,None]/6)
        print(node, way, round(path.length,2))
        yield points.round(4).tolist()


def lanes(line, data):
    roads=sh.union_all(sh.polygons(np.array(data["road"]))).buffer(-1.06)
    sh.prepare(roads)
    d=np.arange(0,line.length,3)
    p=sh.get_coordinates(line.interpolate(d))
    v=np.gradient(p,axis=0)
    n=np.column_stack([-v[:,1],v[:,0]])/np.linalg.norm(v,axis=1)[:,None]
    for offset in (-11.6,-7.7,6.6,10.4):
        ok=sh.contains_xy(roads,*(p+offset*n).T)
        for seg in np.split(d,np.flatnonzero(ok[1:]!=ok[:-1])+1):
            if not ok[int(seg[0]//3)] or len(seg)<19:continue
            yield [int(seg[0]+4),int(seg[-1]-4),offset]


if __name__=="__main__":
    data=json.loads((ASSETS/"ring.json").read_text())
    line=sh.LineString(data["route"])
    dump(ASSETS/"bahn/abzweige.json",list(branches(line,data["switches"])))
    dump(ASSETS/"bahn/spuren.json",list(lanes(line,data)))
