"""En iyi modelle ızgara tahmini (varsayılan 30 m) + statik haritalar (PNG) + GeoTIFF'ler. Çıktı: outputs/grid/<sürüm>/, outputs/maps/"""
from _common import ROOT
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, geopandas as gpd
from app.config import settings
from app.features import FeatureBuilder
from app.grid import GridStore, CLASS_COLORS, CLASS_NAMES
from app.modeling import load_current
from app.validation import Boundary

s = settings(); m = load_current(s)
if m is None: raise SystemExit("Önce 05_train_models.py çalıştırın.")
b = Boundary(s)
if not b.has_polygon: raise SystemExit("data/boundary/silivri_boundary.gpkg yok (01_fetch_osm.py).")
g = GridStore(s); meta = g.generate(m, FeatureBuilder(s), b.poly, lambda msg, f: print(f"[{f:4.0%}] {msg}"))
out = s.out_dir / "maps"; out.mkdir(parents=True, exist_ok=True)
a = g.arrays; ext = [meta["x0"], meta["x0"] + a["pred"].shape[1] * meta["cell_m"], meta["ytop"] - a["pred"].shape[0] * meta["cell_m"], meta["ytop"]]
bg = gpd.read_file(s.boundary_path).to_crs(s.proj_crs)
from matplotlib.colors import ListedColormap
def draw(arr, name, title, cmap, label, vmin=None, vmax=None, cats=None):
    fig, ax = plt.subplots(figsize=(11, 7)); im = ax.imshow(arr, extent=ext, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest")
    bg.boundary.plot(ax=ax, color="k", lw=.8); ax.set_title(title); ax.set_xlabel("X (EPSG:32635)"); ax.set_ylabel("Y")
    if cats: ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in CLASS_COLORS], labels=[f"{i+1} – {n}" for i, n in enumerate(CLASS_NAMES["tr"])], loc="lower left", title="Değer sınıfı")
    else: fig.colorbar(im, ax=ax, shrink=.7, label=label)
    fig.text(.01, .01, f"Model {meta['version']} · hücre {meta['cell_m']:.0f} m · gri/boş = güvenilmez veya alan dışı · Referans parsel varsayımı: {meta['reference_parcel']}", fontsize=7)
    fig.tight_layout(); fig.savefig(out / f"{name}.png", dpi=170); plt.close(fig)
rel = a["rel"].astype(bool); pred = np.where(rel, a["pred"], np.nan)
lo, hi = np.nanpercentile(pred, [2, 98])
draw(pred, "land_value_tl_m2", "Tahmini arazi değeri (TL/m²) – Silivri", "viridis", "TL/m²", lo, hi)
draw(np.where(rel, a["index"], np.nan), "price_index", "Arazi fiyat endeksi (ilçe medyanı = 100)", "RdYlBu_r", "Endeks", 50, 200)
draw(np.where(rel & (a["cls"] > 0), a["cls"], np.nan), "value_class", "Sınıflandırılmış arazi değeri", ListedColormap(CLASS_COLORS), "", 0.5, 5.5, cats=True)
draw(np.where(a["rel"] == 0, 1.0, np.nan).astype(float) * np.isfinite(a["pred"]).astype(float).clip(0, 1) + np.where(np.isfinite(a["pred"]), 0, np.nan), "reliability", "Güvenilmez bölgeler (1 = model kapsamı dışı)", "Reds", "", 0, 1)
print("Haritalar:", out); print("GeoTIFF:", g.dir)
