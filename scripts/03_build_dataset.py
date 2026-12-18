"""Elle toplanan ilan Excel/CSV dosyasından model veri setini üretir.
Girdi : data/private/silivri_arsa_ilanlari.xlsx  (şablon: data/templates/…)  [GİZLİ – depoya girmez]
Çıktı : data/derived/model_table.csv, data/public/* (value_points.*, regression_dataset.csv, data_dictionary.md),
        data/private/value_points_private.{xlsx,csv} (URL/İlan No içeren özel rapor eki), data/private/build_report.json"""
import argparse, json
from pathlib import Path
from datetime import datetime, timezone
from _common import ROOT
import pandas as pd
from app import dataset as D
from app.config import settings
from app.features import FeatureBuilder
from app.validation import Boundary, read_upload, validate

ap = argparse.ArgumentParser(); ap.add_argument("--input", default=None); a = ap.parse_args()
s = settings(); s.ensure_dirs()
inp = Path(a.input) if a.input else s.private_dir / "silivri_arsa_ilanlari.xlsx"
if not inp.exists():
    raise SystemExit(f"Girdi dosyası yok: {inp}\nŞablonu data/templates/ içinden kopyalayıp elle toplanan ilanlarla doldurun.")
raw = read_upload(inp.name, inp.read_bytes())
clean, rep = validate(raw, Boundary(s))
print(f"Satır: {rep['n_rows']}  geçerli: {rep['n_valid']}  hata: {rep['n_errors']}  uyarı: {rep['n_warnings']}")
for e in rep["errors"][:50]: print("  HATA  satır", e["row"], e["column"], "-", e["tr"])
for w in rep["warnings"][:30]: print("  UYARI satır", w["row"], w["column"], "-", w["tr"])
fb = FeatureBuilder(s)
print("Kullanılabilir öznitelikler:", fb.spatial_features)
missing = [l for l in fb.layer_status if not l["available"]]
if missing: print("UYARI – eksik katmanlar:", [(m["layer"], m["note"]) for m in missing])
priv = D.build_rows(clean, fb, "base", "S", 1, keep_private=True)
priv.to_excel(s.private_dir / "value_points_private.xlsx", index=False); priv.to_csv(s.private_dir / "value_points_private.csv", index=False, encoding="utf-8-sig")
pub = priv.drop(columns=[c for c in D.PRIVATE_COLS if c in priv.columns])
D.save_table(pub, s); info = D.export_public(pub, s)
target = s.cfg["data"]["min_listings_target"]
status = "HEDEF SAYIYA ULAŞILDI – kaynakları elle doğrulayın" if len(pub) >= target and rep["n_errors"] == 0 else "TAMAMLANMADI"
report = {"built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "n_valid": len(pub), "target": target, "status": status,
          "validation": {k: rep[k] for k in ("n_rows", "n_valid", "n_errors", "n_warnings", "columns_missing", "boundary_check")},
          "missing_values": pub.isna().sum()[lambda x: x > 0].to_dict()}
(s.private_dir / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("Durum:", status, f"({len(pub)}/{target})"); print("Kamuya açık çıktılar:", info["dir"])
