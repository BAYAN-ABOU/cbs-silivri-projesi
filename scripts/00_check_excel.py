"""Excel dosyasını (şablon) HIZLICA kontrol eder – katman/GEE gerekmez; ilan girerken sık sık çalıştırın.
Kullanım:  python scripts/00_check_excel.py [dosya.xlsx]
Varsayılan dosya: data/private/silivri_arsa_ilanlari.xlsx"""
import sys
from pathlib import Path
from _common import ROOT
from app.config import settings
from app.validation import Boundary, read_upload, validate, UploadError

s = settings()
f = Path(sys.argv[1]) if len(sys.argv) > 1 else s.private_dir / "silivri_arsa_ilanlari.xlsx"
if not f.exists():
    raise SystemExit(f"Dosya yok: {f}\nŞablonu kopyalayın:  copy data\\templates\\silivri_arsa_ilan_veri_sablonu.xlsx data\\private\\silivri_arsa_ilanlari.xlsx")
try:
    raw = read_upload(f.name, f.read_bytes())
except UploadError as e:
    raise SystemExit("HATA: " + e.tr)
clean, rep = validate(raw, Boundary(s))
target = s.cfg["data"]["min_listings_target"]
print(f"Dosya: {f}")
print(f"Girilen satır: {rep['n_rows']} | geçerli: {rep['n_valid']} | hata: {rep['n_errors']} | uyarı: {rep['n_warnings']} | hedef: {target}")
print(f"Sınır kontrolü: {rep['boundary_check']}")
for e in rep["errors"][:40]:
    print(f"  HATA  Excel satır {e['row']} [{e['column']}]: {e['tr']}")
for w in rep["warnings"][:20]:
    print(f"  UYARI Excel satır {w['row']} [{w['column']}]: {w['tr']}")
if len(clean):
    print(f"Birim fiyat (TL/m²) medyan: {clean['unit_tl_m2'].median():,.0f} | min: {clean['unit_tl_m2'].min():,.0f} | maks: {clean['unit_tl_m2'].max():,.0f}")
    if clean["ilan_tarihi"].notna().any(): print(f"İlan tarihi aralığı: {clean['ilan_tarihi'].min()} → {clean['ilan_tarihi'].max()}")
    print("İmar dağılımı:", clean["imar"].value_counts().to_dict())
print("DURUM:", "TAMAMLANMADI" if rep["n_valid"] < target or rep["n_errors"] else "Hedef sayıya ulaşıldı – kaynakları elle doğrulayın", f"({rep['n_valid']}/{target})")
