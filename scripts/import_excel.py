"""Elle hazırladığınız ilan Excel dosyasını (ör. silivri_arsa_verileri_tam_duzenlenmis_v3.xlsx) projenin
beklediği biçime çevirir ve data/private/silivri_arsa_ilanlari.xlsx olarak kaydeder.

YAPTIĞI: sütun adlarını eşler, 'Belirtilmemiş' hücrelerini boşaltır, '15 December 2026' gibi tarihleri gg.aa.yyyy yapar.
YAPMADIĞI: hiçbir değer uydurmaz/tahmin etmez; koordinatları değiştirmez; ilan başlığını (Ilan_Basligi) KOPYALAMAZ.

Kullanım:
  python scripts/import_excel.py --input yol/silivri_arsa_verileri_tam_duzenlenmis_v3.xlsx [--collection-date 2026-12-17]
         [--keep-tahmini-imar] [--coord-quality Yaklaşık]
"""
import argparse, re
from datetime import datetime
from pathlib import Path
import pandas as pd
from _common import ROOT
from app.config import settings
from app import schema as S

ap = argparse.ArgumentParser()
ap.add_argument("--input", required=True)
ap.add_argument("--sheet", default=None, help="varsayılan: 'Veriler' ya da ilk sayfa")
ap.add_argument("--collection-date", default=None, help="Veri toplama tarihi (YYYY-MM-DD). Verilmezse boş bırakılır; UYDURULMAZ.")
ap.add_argument("--keep-tahmini-imar", action="store_true", help="'Tarla (Tahmini)' gibi tahmini imar değerlerini de kullan (varsayılan: belirtilmemiş say)")
ap.add_argument("--coord-quality", default="Yaklaşık", choices=["Doğrulanmış", "Yaklaşık"], help="Tüm satırların konum kalitesi etiketi")
a = ap.parse_args()

src = Path(a.input)
xl = pd.ExcelFile(src)
sheet = a.sheet or ("Veriler" if "Veriler" in xl.sheet_names else xl.sheet_names[0])
raw = xl.parse(sheet, dtype=object)
cols = {S.key(c): c for c in raw.columns}
pick = lambda *names: next((cols[S.key(n)] for n in names if S.key(n) in cols), None)

MONTHS = {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8, "september": 9,
          "october": 10, "november": 11, "december": 12, "ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6,
          "temmuz": 7, "agustos": 8, "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12}


def fix_date(v):
    if v is None or (isinstance(v, float) and pd.isna(v)): return None
    if isinstance(v, (datetime, pd.Timestamp)): return v.strftime("%d.%m.%Y")
    s = str(v).strip()
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{4})", s)
    if m and S.key(m.group(2)) in MONTHS:
        return f"{int(m.group(1)):02d}.{MONTHS[S.key(m.group(2))]:02d}.{m.group(3)}"
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[ T].*)?", s)
    if m: return f"{m.group(3)}.{m.group(2)}.{m.group(1)}"
    return s  # tanınmadı: olduğu gibi bırak, doğrulayıcı uyarır


def blank_if_unspecified(v):
    return None if S.is_missing(v) else v


out = pd.DataFrame()
out["İlan No"] = raw[pick("Ilan_No", "İlan No")]
out["İlan Tarihi"] = raw[pick("Ilan_Tarihi", "İlan Tarihi")].map(fix_date)
cd = None
if a.collection_date:
    cd = datetime.strptime(a.collection_date, "%Y-%m-%d").strftime("%d.%m.%Y")
out["Veri Toplama Tarihi"] = cd
out["İlan URL"] = raw[pick("Ilan_URL", "İlan URL")]
out["İl"] = "İstanbul"
out["İlçe"] = raw[pick("Ilce", "İlçe")] if pick("Ilce", "İlçe") else "Silivri"
out["Mahalle"] = raw[pick("Mahalle")]
imar = raw[pick("Imar_Durumu", "İmar Durumu")].map(blank_if_unspecified)
n_tahmini = int(imar.astype(str).str.contains("Tahmini", case=False, na=False).sum())
if not a.keep_tahmini_imar:
    imar = imar.where(~imar.astype(str).str.contains("Tahmini", case=False, na=False), None)
else:
    imar = imar.astype(str).str.replace(r"\s*\(Tahmini\)", "", regex=True).where(imar.notna(), None)
out["İmar Durumu"] = imar
out["Yüzölçümü (m²)"] = raw[pick("Alan_m2", "Yüzölçümü (m²)")]
out["Fiyat (TL)"] = raw[pick("Fiyat_TL", "Fiyat (TL)")]
out["KAKS (Emsal)"] = raw[pick("Kaks_Emsal", "KAKS (Emsal)")].map(blank_if_unspecified)
out["Gabari"] = raw[pick("Gabari")].map(blank_if_unspecified)
out["Tapu Durumu"] = raw[pick("Tapu_Durumu", "Tapu Durumu")].map(blank_if_unspecified)
out["Kimden"] = raw[pick("Kimden")].map(blank_if_unspecified)
out["Latitude"] = raw[pick("Latitude")]
out["Longitude"] = raw[pick("Longitude")]
out["Konum Kalitesi"] = a.coord_quality
out["Eksik Bilgi Notu"] = None

n_pairs = out[["Latitude", "Longitude"]].drop_duplicates().shape[0]
if a.coord_quality == "Yaklaşık":
    out["Eksik Bilgi Notu"] = "Koordinat: kaynak dosyada mahalle merkezi olarak işaretli (parsel konumu değil)"

s = settings(); s.ensure_dirs()
dst = s.private_dir / "silivri_arsa_ilanlari.xlsx"
with pd.ExcelWriter(dst, engine="openpyxl") as w:
    out.to_excel(w, sheet_name="Veri", index=False)
print(f"Okunan satır: {len(out)}  → {dst}")
print(f"Benzersiz koordinat çifti: {n_pairs} / {len(out)}")
if n_pairs / max(len(out), 1) < 0.5:
    print("⚠ UYARI: Koordinatların çoğu tekrar ediyor (mahalle merkezi). Parsel/ilan konumu girilmeden Moran/LISA, mekânsal CV ve haritalar güvenilir olmaz.")
print(f"Belirtilmemiş imar: {int(out['İmar Durumu'].isna().sum())}  (tahmini olarak işaretli: {n_tahmini}, {'kullanıldı' if a.keep_tahmini_imar else 'belirtilmemiş sayıldı'})")
if not cd: print("ℹ Veri Toplama Tarihi boş bırakıldı. Gerçek toplama tarihini --collection-date YYYY-MM-DD ile verin.")
print("Sonraki adım:  python scripts/03_build_dataset.py")
