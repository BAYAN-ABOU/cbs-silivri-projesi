"""Global Moran's I + LISA (model eğitiminden bağımsız çalıştırma). Çıktı: outputs/spatial/"""
from _common import ROOT
import geopandas as gpd
from app import dataset as D
from app.config import settings
from app.spatial import run_spatial_analysis

s = settings(); t = D.load_table(s)
if t is None: raise SystemExit("Önce 03_build_dataset.py çalıştırın.")
bg = gpd.read_file(s.boundary_path).to_crs(s.proj_crs) if s.boundary_path.exists() else None
m = s.cfg["modeling"]
res = run_spatial_analysis(t, s.out_dir / "spatial", m["moran_k"], m["moran_permutations"], m["seed"], bg)
for k, v in res["variables"].items(): print(k, f"I={v['I']:.4f}  p_sim={v['p_sim']:.4f}  z={v['z_sim']:.2f}", v["yorum_tr"])
print(res["lisa_counts"])
