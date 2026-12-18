"""RF / XGBoost / LightGBM eğitimi (iç içe mekânsal blok CV + hiperparametre ayarı + SHAP). Çıktı: models/vNNN/"""
import argparse
from _common import ROOT
from app import dataset as D
from app.config import settings
from app.features import FeatureBuilder
from app.modeling import train_all

ap = argparse.ArgumentParser(); ap.add_argument("--note", default="cli"); a = ap.parse_args()
s = settings(); t = D.load_table(s)
if t is None: raise SystemExit("Önce 03_build_dataset.py çalıştırın.")
fb = FeatureBuilder(s)
meta = train_all(t, fb.spatial_features, s, progress=lambda m, f: print(f"[{f:4.0%}] {m}"), note=a.note)
print("Sürüm:", meta["version"], "| En iyi model:", meta["best_model"])
for r in meta["metrics_all"]: print(f"  {r['model']:<20} R²={r['r2']:.3f}  RMSE={r['rmse_tl_m2']:.0f} TL/m²")
