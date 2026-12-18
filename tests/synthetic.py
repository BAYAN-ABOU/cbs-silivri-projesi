"""YALNIZCA YAZILIM TESTLERİ İÇİN sentetik test düzeneği (SYNTHETIC TEST FIXTURE).
Bu veriler gerçek ilan/katman DEĞİLDİR; yalnızca geçici test klasörlerinde üretilir, depoya/rapora/modele girmez.
Uygulama gerçek veri yüklenince çalışacak şekilde yazılmıştır; bu düzenek boru hattını doğrulamak içindir."""
from __future__ import annotations
import json, os
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio, yaml
from rasterio.transform import from_origin
from scipy.ndimage import gaussian_filter
from shapely.geometry import Polygon, LineString, Point, box
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
LON0, LAT0, LON1, LAT1 = 28.10, 41.02, 28.32, 41.14


def make_world(root: Path, n_listings=160, seed=1, cell=400):
    rng = np.random.default_rng(seed)
    root = Path(root); data = root / "data"; (data / "layers").mkdir(parents=True, exist_ok=True); (data / "boundary").mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32635", always_xy=True); back = Transformer.from_crs("EPSG:32635", "EPSG:4326", always_xy=True)
    x0, y0 = tr.transform(LON0, LAT0); x1, y1 = tr.transform(LON1, LAT1)
    poly = box(x0 + 500, y0 + 500, x1 - 500, y1 - 500)
    gpd.GeoDataFrame({"name": ["Silivri (SENTETIK TEST)"]}, geometry=[poly], crs="EPSG:32635").to_file(data / "boundary" / "silivri_boundary.gpkg", driver="GPKG")
    res = 60.0; W = int((x1 - x0) / res); H = int((y1 - y0) / res)
    t = from_origin(x0, y1, res, res)
    def smooth(sig): return gaussian_filter(rng.normal(size=(H, W)), sig)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    yy, xx = np.mgrid[0:H, 0:W]; X = x0 + xx * res; Y = y1 - yy * res
    dcen = np.hypot(X - cx, Y - cy)
    fields = {"ndvi": 0.5 - dcen / 40000 + 0.05 * smooth(8), "ndbi": -0.1 + (1 - dcen / 20000).clip(0, 1) * .3 + 0.03 * smooth(6),
              "mndwi": -0.3 + 0.1 * smooth(10), "ntl": (8 * np.exp(-dcen / 6000)).astype("float32"), "dem": 40 + 30 * smooth(15) + Y * 0 + (Y - y0) / 400,
              "slope": np.abs(2 + smooth(5) * 3), "ndbi_change": 0.02 * smooth(7)}
    lc = np.where(fields["ndbi"] > 0.05, 50, np.where(fields["ndvi"] > 0.35, 10, 40)).astype("float32")
    fields["landcover"] = lc
    for n, a in fields.items():
        with rasterio.open(data / "layers" / f"{n}.tif", "w", driver="GTiff", height=H, width=W, count=1, dtype="float32", crs="EPSG:32635", transform=t, nodata=-9999) as d:
            d.write(a.astype("float32"), 1)
    def save(name, geoms):
        gpd.GeoDataFrame(geometry=geoms, crs="EPSG:32635").to_file(data / "layers" / f"{name}.gpkg", driver="GPKG")
    save("center", [Point(cx, cy)])
    save("roads", [LineString([(x0, cy), (x1, cy + 800)]), LineString([(cx, y0), (cx + 400, y1)])])
    pts = lambda n: [Point(rng.uniform(x0 + 800, x1 - 800), rng.uniform(y0 + 800, y1 - 800)) for _ in range(n)]
    save("transit", pts(25)); save("metro", pts(2)); save("schools", pts(12)); save("hospitals", pts(4))
    save("parks", [Point(p.x, p.y).buffer(150) for p in pts(6)]); save("coast", [LineString([(x0, y0 + 300), (x1, y0 + 600)])])
    cfg = yaml.safe_load((ROOT / "config" / "config.yaml").read_text(encoding="utf-8"))
    cfg["grid"]["cell_m"] = cell; cfg["modeling"].update(n_iter=3, cv_splits=3, inner_cv_splits=2, spatial_block_m=3000, moran_permutations=99)
    cfg["study_area"]["sanity_bbox"] = [LON0 - .05, LAT0 - .05, LON1 + .05, LAT1 + .05]
    (root / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    info = json.loads((ROOT / "config" / "project_info.json").read_text(encoding="utf-8")); (root / "project_info.json").write_text(json.dumps(info, ensure_ascii=False))
    # ilan satırları (şablon başlıklarıyla)
    px = rng.uniform(x0 + 1200, x1 - 1200, n_listings); py = rng.uniform(y0 + 1200, y1 - 1200, n_listings)
    ix = ((px - x0) / res).astype(int); iy = ((y1 - py) / res).astype(int)
    imar = rng.choice(["Konut İmarlı", "Ticari+Konut", "Tarla", "Sanayi İmarlı", "Bağ-Bahçe"], n_listings, p=[.4, .15, .25, .1, .1])
    area = rng.lognormal(6.3, .6, n_listings).round(0).clip(120, 8000)
    base = 20000 * np.exp(-dcen[iy, ix] / 15000) * (1 + 1.5 * fields["ndbi"][iy, ix]) 
    mult = pd.Series(imar).map({"Konut İmarlı": 1.0, "Ticari+Konut": 1.5, "Tarla": .35, "Sanayi İmarlı": .8, "Bağ-Bahçe": .3}).to_numpy()
    unit = (base * mult * rng.lognormal(0, .12, n_listings)).round(0) + 800
    lon, lat = back.transform(px, py)
    raw = pd.DataFrame({"İlan Tarihi": pd.Timestamp("2026-11-01").strftime("%d.%m.%Y"), "Mahalle": rng.choice(["A", "B", "C"], n_listings), "İmar Durumu": imar,
                        "Yüzölçümü (m²)": area, "Fiyat (TL)": (area * unit), "KAKS (Emsal)": np.where(np.isin(imar, ["Tarla", "Bağ-Bahçe"]), np.nan, rng.choice([.3, .5, 1.0, 1.5], n_listings)),
                        "Gabari": np.where(np.isin(imar, ["Tarla", "Bağ-Bahçe"]), "", rng.choice(["2 kat", "3 kat", "4 kat"], n_listings)),
                        "Tapu Durumu": rng.choice(["Müstakil Parsel", "Hisseli Tapu"], n_listings, p=[.7, .3]), "Kimden": "Sahibinden",
                        "Latitude": lat.round(6), "Longitude": lon.round(6)})
    return {"env": {"APP_CONFIG": str(root / "config.yaml"), "APP_DATA_DIR": str(data), "APP_MODELS_DIR": str(root / "models"),
                    "APP_OUTPUT_DIR": str(root / "outputs"), "APP_PROJECT_INFO": str(root / "project_info.json")}, "raw": raw, "root": root}


if __name__ == "__main__":
    import sys
    w = make_world(Path(sys.argv[1]), n_listings=int(sys.argv[2]) if len(sys.argv) > 2 else 160)
    w["raw"].to_csv(Path(sys.argv[1]) / "listings_upload.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(w["env"], indent=1))
