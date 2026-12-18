"""Tüm boru hattı (katmanlar hazırsa): 03 → 05 → 06. 01 (OSM) ve gee/export_layers.py internet/hesap gerektirir; ayrıca çalıştırılır."""
import subprocess, sys
from _common import ROOT
for step in ("03_build_dataset.py", "04_spatial_analysis.py", "05_train_models.py", "06_generate_maps.py"):
    print("=== ", step); r = subprocess.run([sys.executable, str(ROOT / "scripts" / step)])
    if r.returncode: raise SystemExit(f"{step} başarısız")
