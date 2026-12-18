"""Excel'deki MEKANİK hataları düzeltir (değer uydurmaz; her değişiklik 'Eksik Bilgi Notu'na yazılır).
 1) Mükerrer satırları siler (ilk kayıt kalır).
 2) 'Sınır dışı' satırlar: mahalle merkezi koordinatı ilçe sınırının dışında kalıyorsa (≤ --max-snap-m, varsayılan 1500 m),
    koordinat sınırın İÇİNDEKİ en yakın noktaya çekilir; orijinal koordinat nota yazılır; kalite 'Yaklaşık' kalır.
    (Daha doğrusu: mahalle merkezinin gerçek koordinatını --coords ile verin.)
 3) Çok uzakta olanlar (> --max-snap-m) DOKUNULMAZ; elle bakılmalı.
Kullanım:
  python scripts/fix_excel.py [dosya.xlsx] [--coords "Gümüşyaka Mah.=41.0600,28.0100" ...] [--no-snap] [--dry-run]
Orijinal dosya önce *_YEDEK.xlsx olarak yedeklenir."""
import argparse, shutil
from pathlib import Path
import numpy as np, openpyxl, shapely
from shapely.ops import nearest_points
from _common import ROOT
from app import schema as S
from app.config import settings
from app.validation import Boundary, read_upload, validate

ap = argparse.ArgumentParser(); ap.add_argument("file", nargs="?"); ap.add_argument("--coords", nargs="*", default=[])
ap.add_argument("--max-snap-m", type=float, default=1500); ap.add_argument("--no-snap", action="store_true"); ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args(); s = settings()
f = Path(a.file) if a.file else s.private_dir / "silivri_arsa_ilanlari.xlsx"
if not f.exists(): raise SystemExit(f"Dosya yok: {f}")
b = Boundary(s)
if not b.has_polygon: raise SystemExit("data/boundary/silivri_boundary.gpkg yok.")
_, rep0 = validate(read_upload(f.name, f.read_bytes()), b)
if not a.dry_run: shutil.copy(f, f.with_name(f.stem + "_YEDEK.xlsx"))
wb = openpyxl.load_workbook(f); ws = wb["Veri"] if "Veri" in wb.sheetnames else wb[wb.sheetnames[0]]
hdr = next(i for i in range(1, 16) if sum(S.key(c.value) in S.ALIASES for c in ws[i] if c.value is not None) >= 3)
col = {}
for c in ws[hdr]:
    if c.value is not None and S.key(c.value) in S.ALIASES: col.setdefault(S.ALIASES[S.key(c.value)], c.column)
for need in ("latitude", "longitude", "mahalle"):
    if need not in col: raise SystemExit(f"Sütun bulunamadı: {need}")
note_c = col.get("eksik_not") or ws.max_column + 1
if "eksik_not" not in col: ws.cell(hdr, note_c, "Eksik Bilgi Notu")
qual_c = col.get("konum_kalitesi")
def addnote(r, t):
    old = ws.cell(r, note_c).value; ws.cell(r, note_c, (str(old) + " | " if old else "") + t)

errs = rep0["errors"]; dup_rows = sorted({e["row"] for e in errs if e["code"] == "duplicate"}); out_rows = sorted({e["row"] for e in errs if e["code"] == "outside"})
overrides = {}
for c in a.coords:
    k, v = c.rsplit("=", 1); lat, lon = [float(x) for x in v.split(",")]
    if not b.inside([lon], [lat])[0]: raise SystemExit(f"'{k}' için verilen koordinat sınır içinde değil: {lat},{lon}")
    overrides[S.key(k)] = (lat, lon)
inner = b.poly.buffer(-60) if not b.poly.buffer(-60).is_empty else b.poly
fixed_override = snapped = left = 0
for r in out_rows:
    mah = S.key(ws.cell(r, col["mahalle"]).value or ""); lat0, lon0 = ws.cell(r, col["latitude"]).value, ws.cell(r, col["longitude"]).value
    if mah in overrides:
        lat, lon = overrides[mah]; ws.cell(r, col["latitude"], lat); ws.cell(r, col["longitude"], lon)
        addnote(r, f"Koordinat güncellendi (mahalle merkezi, kullanıcı girdisi). Önceki: {lat0},{lon0}"); fixed_override += 1; continue
    if a.no_snap: left += 1; continue
    x, y = b.tr.transform(float(lon0), float(lat0)); p = shapely.Point(x, y); d = b.poly.distance(p)
    if d > a.max_snap_m: left += 1; continue
    q = nearest_points(inner, p)[0]; lon, lat = b.tr.transform(q.x, q.y, direction="INVERSE")
    ws.cell(r, col["latitude"], round(lat, 5)); ws.cell(r, col["longitude"], round(lon, 5))
    addnote(r, f"Koordinat sınır içine çekildi (mahalle merkezi sınırın {d:.0f} m dışındaydı). Önceki: {lat0},{lon0}"); snapped += 1
    if qual_c: ws.cell(r, qual_c, "Yaklaşık")
for r in sorted(dup_rows, reverse=True): ws.delete_rows(r)       # formül yok; satır silmek güvenli
if a.dry_run: print("[dry-run] kaydedilmedi")
else: wb.save(f)
_, rep1 = validate(read_upload(f.name, f.read_bytes() if not a.dry_run else f.read_bytes()), b) if not a.dry_run else (None, None)
print(f"Mükerrer silinen: {len(dup_rows)} | koordinatı sınır içine çekilen: {snapped} | --coords ile güncellenen: {fixed_override} | elle bakılacak (çok uzak): {left}")
print(f"Önce: geçerli {rep0['n_valid']}/{rep0['n_rows']}, hata {rep0['n_errors']}")
if rep1: print(f"Sonra: geçerli {rep1['n_valid']}/{rep1['n_rows']}, hata {rep1['n_errors']}, uyarı {rep1['n_warnings']}")
