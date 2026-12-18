"""Düzenli ızgara (varsayılan 30 m) tahmini, endeks/sınıf rasterleri ve harita bindirmeleri."""
from __future__ import annotations
import io, json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.transform import from_origin
from rasterio.warp import calculate_default_transform, reproject, Resampling, transform_bounds
from matplotlib import cm, colors as mcolors
from PIL import Image
from pyproj import Transformer
from .config import settings
from .features import FeatureBuilder, LISTING_NUMERIC

CLASS_COLORS = ["#2c7bb6", "#abd9e9", "#ffffbf", "#fdae61", "#d7191c"]
CLASS_NAMES = {"tr": ["Çok düşük", "Düşük", "Orta", "Yüksek", "Çok yüksek"], "en": ["Very low", "Low", "Medium", "High", "Very high"]}


class GridStore:
    def __init__(self, s=None):
        self.s = s or settings()
        self.dir = None
        self.meta = None
        self.arrays = None

    def grid_dir(self, version): return Path(self.s.out_dir) / "grid" / version

    def load(self, version):
        d = self.grid_dir(version)
        if (d / "grid_meta.json").exists():
            self.dir = d
            self.meta = json.loads((d / "grid_meta.json").read_text(encoding="utf-8"))
            z = np.load(d / "grid_arrays.npz")
            self.arrays = {k: z[k] for k in z.files}
            return True
        self.dir = self.meta = self.arrays = None
        return False

    # --- ızgara öznitelikleri (model sürümünden bağımsız, önbelleğe alınır) ---
    def _features(self, fb: FeatureBuilder, boundary_poly, cell):
        cache = self.s.derived_dir / "grid_features.npz"
        sig = json.dumps({"cell": cell, "feats": fb.spatial_features, "bounds": [round(v) for v in boundary_poly.bounds],
                          "layers": sorted(str(p.stat().st_mtime_ns) for p in (self.s.data_dir / "layers").glob("*") if p.is_file())})
        if cache.exists():
            z = np.load(cache, allow_pickle=True)
            if str(z["sig"]) == sig:
                return z["rows"], z["cols"], z["x"], z["y"], {k: z[k] for k in z.files if k.startswith("f_")}, tuple(int(v) for v in z["shape"])
        minx, miny, maxx, maxy = boundary_poly.bounds
        x0 = np.floor(minx / cell) * cell; ytop = np.ceil(maxy / cell) * cell
        ncols = int(np.ceil((maxx - x0) / cell)); nrows = int(np.ceil((ytop - miny) / cell))
        cc, rr = np.meshgrid(np.arange(ncols), np.arange(nrows))
        X = x0 + (cc + 0.5) * cell; Y = ytop - (rr + 0.5) * cell
        shapely.prepare(boundary_poly)
        m = shapely.contains_xy(boundary_poly, X, Y)
        rows, cols = rr[m], cc[m]; xs, ys = X[m], Y[m]
        feats = {f"f_{k}": v.to_numpy(dtype="float32") for k, v in fb.spatial_xy(xs, ys).items()}
        self.s.derived_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, sig=sig, rows=rows, cols=cols, x=xs, y=ys, shape=np.array([nrows, ncols]), x0=x0, ytop=ytop, **feats)
        return rows, cols, xs, ys, feats, (nrows, ncols)

    def generate(self, model, fb: FeatureBuilder, boundary_poly, progress=None):
        s, cfg = self.s, self.s.cfg["grid"]; cell = float(cfg["cell_m"]); prog = progress or (lambda *_: None)
        if boundary_poly is None:
            raise ValueError("Izgara için ilçe sınır dosyası gerekli (data/boundary/silivri_boundary.gpkg).")
        prog("Izgara öznitelikleri", 0.1)
        rows, cols, xs, ys, feats, (nrows, ncols) = self._features(fb, boundary_poly, cell)
        z = np.load(s.derived_dir / "grid_features.npz", allow_pickle=True)
        x0, ytop = float(z["x0"]), float(z["ytop"])
        ref = model.cfg["reference_parcel"]
        n = len(xs); pred = np.zeros(n, dtype="float32"); rel = np.zeros(n, dtype=bool)
        for a in range(0, n, 200_000):
            b = min(a + 200_000, n)
            df = pd.DataFrame({k[2:]: v[a:b] for k, v in feats.items()})
            for c in ("area_m2", "emsal", "gabari"): df[c] = ref.get(c)
            for c in ("imar", "tapu"): df[c] = ref.get(c)
            pred[a:b] = model.predict(df)
            r, _, _, _ = model.coverage(df, xs[a:b], ys[a:b], s)
            rel[a:b] = r
            prog("Tahmin", 0.1 + 0.8 * b / n)
        base = pred[rel] if rel.sum() >= 10 else pred
        med = float(np.median(base)); nc = cfg["n_classes"]
        breaks = [float(q) for q in np.quantile(base, np.linspace(0, 1, nc + 1)[1:-1])]
        cls = (np.digitize(pred, breaks) + 1).astype("uint8")
        idx = (pred / med * 100).astype("float32")
        shape = (nrows, ncols)
        def to2d(v, fill, dt):
            a = np.full(shape, fill, dtype=dt); a[rows, cols] = v; return a
        arrays = {"pred": to2d(pred, np.nan, "float32"), "index": to2d(idx, np.nan, "float32"),
                  "cls": to2d(cls, 0, "uint8"), "rel": to2d(rel.astype("uint8"), 0, "uint8")}
        meta = {"version": model.version, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "cell_m": cell,
                "n_cells": int(n), "n_reliable": int(rel.sum()), "median_tl_m2": med, "breaks_tl_m2": breaks,
                "min_tl_m2": float(pred.min()), "max_tl_m2": float(pred.max()), "reference_parcel": ref,
                "x0": x0, "ytop": ytop, "shape": [nrows, ncols], "crs": s.proj_crs,
                "assumption_tr": "Izgara tahmini, her hücre için 'referans parsel' varsayar (alan/imar/emsal/gabari/tapu eğitim verisi medyan/modu). Gerçek parselin özellikleri farklıysa değer değişir.",
                "reliability_rule_tr": f"Güvenilir: en yakın eğitim noktasına ≤ {s.cfg['modeling']['coverage_radius_m']} m, aşırı-aralık öznitelik ≤ {s.cfg['modeling']['max_out_of_range_features']} ve eksik öznitelik yok."}
        d = self.grid_dir(model.version); d.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(d / "grid_arrays.npz", **arrays)
        (d / "grid_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        t = from_origin(x0, ytop, cell, cell)
        for name, arr, dt, nod in (("predicted_tl_m2", arrays["pred"], "float32", np.nan), ("price_index", arrays["index"], "float32", np.nan),
                                   ("value_class", arrays["cls"], "uint8", 0), ("reliable_mask", arrays["rel"], "uint8", 255)):
            with rasterio.open(d / f"{name}.tif", "w", driver="GTiff", height=shape[0], width=shape[1], count=1, dtype=dt,
                               crs=s.proj_crs, transform=t, nodata=nod, compress="deflate") as dst:
                dst.write(arr, 1)
        prog("Izgara tamamlandı", 1.0)
        self.load(model.version)
        return meta

    # --- görselleştirme ---
    def overlay_png(self, mode="value", classes=None, show_unreliable=True):
        a, m, s = self.arrays, self.meta, self.s
        pred, idx, cls, rel = a["pred"], a["index"], a["cls"], a["rel"].astype(bool)
        valid = np.isfinite(pred)
        if mode == "index":
            v = np.clip(np.log(np.maximum(idx, 1) / 100.0), np.log(0.4), np.log(2.5)); n = (v - np.log(0.4)) / (np.log(2.5) - np.log(0.4))
            rgba = cm.RdYlBu_r(n)
        elif mode == "class":
            rgba = np.zeros(pred.shape + (4,)); pal = np.array([mcolors.to_rgba(c) for c in CLASS_COLORS])
            ok = cls > 0; rgba[ok] = pal[cls[ok] - 1]
        else:
            lo, hi = np.nanpercentile(pred[rel] if rel.any() else pred, [2, 98]); n = np.clip((pred - lo) / max(hi - lo, 1e-9), 0, 1)
            rgba = cm.viridis(n)
        show = valid & (rel | show_unreliable)
        if classes: show &= np.isin(cls, classes)
        rgba = (rgba * 255).astype("uint8"); rgba[..., 3] = np.where(show, np.where(rel, 190, 70), 0)
        rgba[(~rel) & show, :3] = (120, 120, 120)
        h, w = pred.shape; cell = m["cell_m"]
        left, top = m["x0"], m["ytop"]; right, bottom = left + w * cell, top - h * cell
        src_t = from_origin(left, top, cell, cell)
        dst_t, dw, dh = calculate_default_transform(s.proj_crs, "EPSG:3857", w, h, left, bottom, right, top)
        dst = np.zeros((4, dh, dw), dtype="uint8")
        for b in range(4):
            reproject(np.ascontiguousarray(rgba[..., b]), dst[b], src_transform=src_t, src_crs=s.proj_crs, dst_transform=dst_t,
                      dst_crs="EPSG:3857", resampling=Resampling.nearest)
        buf = io.BytesIO(); Image.fromarray(np.moveaxis(dst, 0, -1), "RGBA").save(buf, "PNG", optimize=True)
        west, south, east, north = transform_bounds(s.proj_crs, "EPSG:4326", left, bottom, right, top)
        return buf.getvalue(), [[south, west], [north, east]]

    def heat_points(self, max_points):
        a, m, s = self.arrays, self.meta, self.s
        pred, rel = a["pred"], a["rel"].astype(bool)
        r, c = np.where(rel & np.isfinite(pred))
        if len(r) == 0: return []
        step = max(1, int(np.ceil(len(r) / max_points))); r, c = r[::step], c[::step]
        cell = m["cell_m"]; x = m["x0"] + (c + .5) * cell; y = m["ytop"] - (r + .5) * cell
        lon, lat = Transformer.from_crs(s.proj_crs, s.geo_crs, always_xy=True).transform(x, y)
        v = pred[r, c]; lo, hi = np.percentile(v, [2, 98]); n = np.clip((v - lo) / max(hi - lo, 1e-9), 0, 1)
        return np.c_[lat, lon, n].round(5).tolist()

    def value_at(self, x, y):
        if self.arrays is None: return None
        m = self.meta; cell = m["cell_m"]
        c = int(np.floor((x - m["x0"]) / cell)); r = int(np.floor((m["ytop"] - y) / cell))
        h, w = self.arrays["pred"].shape
        if not (0 <= r < h and 0 <= c < w) or not np.isfinite(self.arrays["pred"][r, c]): return None
        return {"pred": float(self.arrays["pred"][r, c]), "index": float(self.arrays["index"][r, c]), "cls": int(self.arrays["cls"][r, c]),
                "reliable": bool(self.arrays["rel"][r, c])}

    def legend(self):
        m = self.meta; b = m["breaks_tl_m2"]; edges = [m["min_tl_m2"]] + b + [m["max_tl_m2"]]
        return {"classes": [{"id": i + 1, "color": CLASS_COLORS[i], "name_tr": CLASS_NAMES["tr"][i], "name_en": CLASS_NAMES["en"][i],
                             "from": edges[i], "to": edges[i + 1]} for i in range(len(CLASS_COLORS))],
                "median_tl_m2": m["median_tl_m2"], "cell_m": m["cell_m"]}
