"""Silivri ilçe sınırı ve OpenStreetMap vektör katmanlarını indirir (internet gerekir; yalnızca veri hazırlama aşaması).
Gereksinim: pip install -r requirements-gis.txt
Not: OSM sınırı 'resmî sınır' yerine geçmez; HGM/e-Devlet idari sınırıyla karşılaştırıp raporda belgeleyin.
Vektörler, ilçe sınırı çevresinde --margin-km tampon içinde çekilir (kenardaki noktaların uzaklıkları doğru olsun diye);
bu yalnızca coğrafi bağlamdır, ilan verisi değildir."""
import argparse, json
from datetime import datetime, timezone
from pathlib import Path
from _common import ROOT
import geopandas as gpd
import osmnx as ox

ap = argparse.ArgumentParser(); ap.add_argument("--margin-km", type=float, default=10); ap.add_argument("--out", default=str(ROOT / "data"))
a = ap.parse_args(); out = Path(a.out)
(out / "boundary").mkdir(parents=True, exist_ok=True); (out / "layers").mkdir(parents=True, exist_ok=True)
CRS = "EPSG:32635"
log = {"downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "osmnx": ox.__version__, "layers": {}}
b = ox.geocoder.geocode_to_gdf("Silivri, İstanbul, Türkiye")
b = b[b.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].iloc[:1]
log["boundary_osm"] = {k: str(b.iloc[0].get(k)) for k in ("display_name", "osm_id", "class", "type")}
b.to_crs(CRS).to_file(out / "boundary" / "silivri_boundary.gpkg", driver="GPKG")
poly_ctx = gpd.GeoSeries(b.to_crs(CRS).geometry.buffer(a.margin_km * 1000), crs=CRS).to_crs(4326).iloc[0]


def grab(name, tags, keep=None, geom=None):
    if (out / "layers" / f"{name}.gpkg").exists():
        print(f"[{name}] zaten var, atlandı (yeniden indirmek için dosyayı silin)"); return
    print(f"[{name}] indiriliyor... (1-5 dakika sürebilir, Ctrl+C yapmayın)", flush=True)
    try:
        g = ox.features.features_from_polygon(poly_ctx, tags)
    except Exception as e:  # noqa
        print(f"[{name}] bulunamadı/hata: {e}"); g = gpd.GeoDataFrame(geometry=[], crs=4326)
    if keep is not None and len(g): g = keep(g)
    if geom and len(g): g = g[g.geometry.geom_type.isin(geom)]
    g = g[["geometry"]].reset_index(drop=True) if len(g) else gpd.GeoDataFrame(geometry=[], crs=4326)
    g.to_crs(CRS).to_file(out / "layers" / f"{name}.gpkg", driver="GPKG")
    log["layers"][name] = {"n": int(len(g)), "tags": tags}; print(name, len(g))


grab("roads", {"highway": ["motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"]}, geom=["LineString", "MultiLineString"])
grab("transit", {"highway": "bus_stop", "public_transport": ["platform", "station", "stop_position"], "railway": ["station", "halt"]}, geom=["Point"])
def keep_metro(g):
    # 'station' sütunu hiç yoksa (ör. bölgede metro yoksa) boş katman döndür
    return g[g["station"].isin(["subway", "light_rail"])] if "station" in g.columns else g.iloc[0:0]


grab("metro", {"railway": ["station"], "station": ["subway", "light_rail"]}, keep=keep_metro, geom=["Point"])
grab("schools", {"amenity": "school"})
grab("hospitals", {"amenity": ["hospital", "clinic"]})
grab("parks", {"leisure": ["park", "garden"]}, geom=["Polygon", "MultiPolygon"])
grab("coast", {"natural": "coastline"}, geom=["LineString", "MultiLineString"])
c = ox.features.features_from_polygon(poly_ctx, {"place": ["town", "city"]})
c = c[(c.geometry.geom_type == "Point") & (c["name"] == "Silivri")] if len(c) and "name" in c else c.iloc[0:0]
if len(c):
    cen = c.iloc[:1][["geometry"]]; log["center"] = "OSM place düğümü 'Silivri'"
else:
    cen = gpd.GeoDataFrame(geometry=[b.to_crs(CRS).geometry.centroid.iloc[0]], crs=CRS).to_crs(4326)
    log["center"] = "UYARI: place düğümü bulunamadı; sınır ağırlık merkezi kullanıldı"
cen.to_crs(CRS).to_file(out / "layers" / "center.gpkg", driver="GPKG")
(out / "layers" / "osm_acquisition_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
print("Tamam. Sınırı resmî kaynakla karşılaştırmayı unutmayın.")