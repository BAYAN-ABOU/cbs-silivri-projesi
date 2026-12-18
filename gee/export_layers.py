"""Silivri raster katmanlarını Google Earth Engine'den DOĞRUDAN data/layers/ içine indirir.
Yalnızca VERİ HAZIRLAMA aşamasında kullanılır; web uygulaması çalışırken GEE çağrılmaz.
Gereksinim: pip install -r requirements-gis.txt ; earthengine authenticate (kendi hesabınızla)
Kullanım:   python gee/export_layers.py --project <gee-proje-id> [--end-date YYYY-MM-DD]
NOT: Geliştirme ortamında GEE'ye erişilemediği için bu betik burada ÇALIŞTIRILMAMIŞTIR; GEE erişimi olan makinede çalıştırılmalıdır."""
import argparse, io, json, urllib.request, zipfile
from datetime import date, datetime, timezone
from pathlib import Path
import ee, geopandas as gpd, numpy as np, rasterio
from rasterio.merge import merge

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--project", required=True); ap.add_argument("--end-date", default=str(date.today()))
ap.add_argument("--boundary", default=str(ROOT / "data/boundary/silivri_boundary.gpkg")); ap.add_argument("--out", default=str(ROOT / "data/layers"))
ap.add_argument("--baseline-shift-years", type=int, default=4); ap.add_argument("--tiles", type=int, default=3, help="n×n döşeme")
a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
ee.Initialize(project=a.project)
g = gpd.read_file(a.boundary).to_crs(4326)
region = ee.Geometry(json.loads(gpd.GeoSeries([g.geometry.union_all()]).to_json())["features"][0]["geometry"])
END = ee.Date(a.end_date); START = END.advance(-12, "month")
BEND = END.advance(-a.baseline_shift_years, "year"); BSTART = BEND.advance(-12, "month")


def mask_s2(img):
    scl = img.select("SCL"); ok = scl.neq(3).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10)).And(scl.neq(11))
    return img.updateMask(ok).divide(10000).copyProperties(img, ["system:time_start"])


def s2(x, y):
    return (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(region).filterDate(x, y)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 60)).map(mask_s2))


cur, base = s2(START, END).median(), s2(BSTART, BEND).median()
ndbi = cur.normalizedDifference(["B11", "B8"]); srtm = ee.Image("USGS/SRTMGL1_003")
layers = {
    "ndvi": (cur.normalizedDifference(["B8", "B4"]), 30), "ndbi": (ndbi, 30), "mndwi": (cur.normalizedDifference(["B3", "B11"]), 30),
    "ndbi_change": (ndbi.subtract(base.normalizedDifference(["B11", "B8"])), 30),
    "ntl": (ee.ImageCollection("NOAA/VIIRS/DNB/MONTHLY_V1/VCMCFG").filterDate(END.advance(-18, "month"), END).select("avg_rad").median(), 30),
    "dem": (srtm, 30), "slope": (ee.Terrain.slope(srtm), 30),
    "landcover": (ee.ImageCollection("ESA/WorldCover/v200").first().select("Map"), 10)}


def download(img, scale, name):
    minx, miny, maxx, maxy = g.total_bounds; n = a.tiles; parts = []
    for i in range(n):
        for j in range(n):
            bx = [minx + (maxx - minx) * i / n, miny + (maxy - miny) * j / n, minx + (maxx - minx) * (i + 1) / n, miny + (maxy - miny) * (j + 1) / n]
            url = img.clip(region).getDownloadURL({"region": ee.Geometry.Rectangle(bx), "scale": scale, "crs": "EPSG:32635", "format": "GEO_TIFF"})
            data = urllib.request.urlopen(url).read()
            if data[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(data)); data = z.read(z.namelist()[0])
            p = out / f"_{name}_{i}_{j}.tif"; p.write_bytes(data); parts.append(p)
    srcs = [rasterio.open(p) for p in parts]; mosaic, tr = merge(srcs); meta = srcs[0].meta.copy()
    meta.update(height=mosaic.shape[1], width=mosaic.shape[2], transform=tr, count=1, compress="deflate")
    with rasterio.open(out / f"{name}.tif", "w", **meta) as dst:
        dst.write(mosaic[0], 1)
    for s_ in srcs: s_.close()
    for p in parts: p.unlink()


for name, (img, scale) in layers.items():
    print("indiriliyor:", name); download(img, scale, name)

rec = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(region).filterDate(END.advance(-60, "day"), END)
       .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20)))
info = rec.reduceColumns(ee.Reducer.toList(2), ["system:time_start", "CLOUDY_PIXEL_PERCENTAGE"]).get("list").getInfo()
days = {}
for t, c in info:
    days.setdefault(datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-%d"), []).append(c)
log = {"end_date": a.end_date, "window_current": [START.format("YYYY-MM-dd").getInfo(), a.end_date],
       "window_baseline": [BSTART.format("YYYY-MM-dd").getInfo(), BEND.format("YYYY-MM-dd").getInfo()],
       "datasets": {"s2": "COPERNICUS/S2_SR_HARMONIZED", "viirs": "NOAA/VIIRS/DNB/MONTHLY_V1/VCMCFG", "dem": "USGS/SRTMGL1_003", "landcover": "ESA/WorldCover/v200 (2021)"},
       "s2_candidate_days": {d: float(np.mean(v)) for d, v in days.items()}}
if days:
    best = min(days, key=lambda d: (-len(days[d]), np.mean(days[d]))); log["s2_rgb_date"] = best
    day = ee.Date(best)
    rgb = rec.filterDate(day, day.advance(1, "day")).mosaic().select(["B4", "B3", "B2"]).clip(region)
    url = rgb.getThumbURL({"min": 0, "max": 3000, "dimensions": 1800, "region": region, "format": "png"})
    (ROOT / "outputs/figures").mkdir(parents=True, exist_ok=True)
    (ROOT / "outputs/figures/sentinel2_rgb_silivri.png").write_bytes(urllib.request.urlopen(url).read())
    print("Sentinel-2 RGB tarihi:", best)
else:
    print("UYARI: son 60 günde uygun Sentinel-2 görüntüsü yok; bulut eşiğini artırın.")
(out / "gee_acquisition_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
print("Bitti:", out)
