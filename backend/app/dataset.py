"""Model tablosu (her satır bir ilan): oluşturma, birleştirme, kamuya açık dışa aktarım, veri sözlüğü."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
from .config import settings
from .features import FeatureBuilder, LISTING_NUMERIC, LISTING_CATEGORICAL

BASE_COLS = ["record_id", "source", "ilan_tarihi", "mahalle", "imar", "area_m2", "price_tl", "unit_tl_m2", "emsal", "gabari",
             "tapu", "konum_kalitesi", "latitude", "longitude", "x", "y"]

SHP_MAP = {"record_id": "rec_id", "ilan_tarihi": "ilan_trh", "unit_tl_m2": "unit_tlm2", "price_tl": "price_tl", "area_m2": "area_m2",
           "konum_kalitesi": "konum_kal", "ndvi_mean": "ndvi", "ndbi_mean": "ndbi", "mndwi_mean": "mndwi", "ntl_mean": "ntl",
           "elev_m": "elev_m", "slope_deg": "slope", "lc_mode": "lc_mode", "builtup_pct": "builtup", "ndbi_change": "ndbi_chg",
           "dist_center_m": "d_center", "dist_road_m": "d_road", "dist_transit_m": "d_transit", "dist_metro_m": "d_metro",
           "dist_school_m": "d_school", "dist_hospital_m": "d_hosp", "dist_park_m": "d_park", "dist_coast_m": "d_coast"}

COLUMN_DOCS = {
    "record_id": ("Kayıt kimliği (S###/U…); ilan numarası DEĞİLDİR", "-", "Proje (sıralı üretilir)"),
    "source": ("Kaydın kaynağı: 'base' (ilk veri) veya 'upload:<kod>'", "-", "Proje"),
    "ilan_tarihi": ("İlan yayın tarihi", "YYYY-MM-DD", "Kamuya açık ilan (elle toplandı)"),
    "mahalle": ("Mahalle adı", "-", "Kamuya açık ilan"),
    "imar": ("İmar durumu (normalleştirilmiş sınıf: konut, ticari, karma, sanayi, tarim, imarsiz, diger)", "kategori", "Kamuya açık ilan"),
    "area_m2": ("Parsel yüzölçümü", "m²", "Kamuya açık ilan"),
    "price_tl": ("İlan (istenen) toplam fiyat", "TL", "Kamuya açık ilan"),
    "unit_tl_m2": ("HEDEF DEĞİŞKEN: birim fiyat = price_tl / area_m2", "TL/m²", "Hesaplanır"),
    "emsal": ("KAKS / Emsal", "oran", "Kamuya açık ilan"),
    "gabari": ("Gabari (kat sayısı; metre girildiyse 3 m/kat varsayımıyla kata çevrilir)", "kat", "Kamuya açık ilan"),
    "tapu": ("Tapu durumu (mustakil, hisseli, kat_mulkiyeti, kat_irtifaki, kooperatif, tapusuz, diger)", "kategori", "Kamuya açık ilan"),
    "konum_kalitesi": ("Koordinat doğruluğu bayrağı (Doğrulanmış/Yaklaşık)", "-", "Elle belirlenir"),
    "latitude": ("Parsel merkez enlemi", "derece (WGS84)", "Harita üzerinden elle"),
    "longitude": ("Parsel merkez boylamı", "derece (WGS84)", "Harita üzerinden elle"),
    "x": ("Projeksiyonlu X", "m (EPSG:32635)", "pyproj ile dönüştürülür"),
    "y": ("Projeksiyonlu Y", "m (EPSG:32635)", "pyproj ile dönüştürülür"),
}


def _dedupe_key(df):
    return df[["latitude", "longitude", "area_m2", "price_tl"]].round(6).astype(str).agg("|".join, axis=1)


PRIVATE_COLS = ["ilan_no", "ada_no", "parsel_no", "kimden", "url", "eksik_not", "toplama_tarihi"]


def build_rows(clean: pd.DataFrame, fb: FeatureBuilder, source: str, id_prefix: str, start=1, keep_private=False) -> pd.DataFrame:
    """keep_private=False: ilan no/ada/parsel/kimden gibi kamuya açılmayacak sütunlar atılır (varsayılan)."""
    df = clean.copy()
    if not keep_private:
        df = df.drop(columns=[c for c in PRIVATE_COLS if c in df.columns])
    df["x"], df["y"] = fb.to_xy(df["longitude"].to_numpy(), df["latitude"].to_numpy())
    sp = fb.spatial_xy(df["x"].to_numpy(), df["y"].to_numpy())
    df = pd.concat([df.reset_index(drop=True), sp.reset_index(drop=True)], axis=1)
    df["record_id"] = [f"{id_prefix}{i:03d}" for i in range(start, start + len(df))]
    df["source"] = source
    return df


def load_table(s=None) -> pd.DataFrame | None:
    """Önce data/derived/model_table.csv; yoksa (ör. barındırılan sitede derived/ gitignore'da olduğu için)
    kamuya açık data/public/regression_dataset.csv kullanılır (aynı sütunlar, URL/İlan No yok)."""
    s = s or settings()
    for p in (s.table_path, s.public_dir / "regression_dataset.csv"):
        if p.exists():
            return pd.read_csv(p)
    return None


def save_table(df: pd.DataFrame, s=None):
    s = s or settings(); s.derived_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(s.table_path, index=False)


def merge_tables(existing: pd.DataFrame | None, new: pd.DataFrame):
    """Mükerrerleri (aynı konum+alan+fiyat) ayıklayarak birleştirir. Döner: (birleşik, atlanan_sayı)."""
    if existing is None or existing.empty:
        return new.copy(), 0
    keys = set(_dedupe_key(existing))
    mask = ~_dedupe_key(new).isin(keys)
    return pd.concat([existing, new[mask]], ignore_index=True), int((~mask).sum())


def feature_columns(df: pd.DataFrame):
    return [c for c in df.columns if c not in BASE_COLS and c not in PRIVATE_COLS]


def export_public(table: pd.DataFrame, s=None) -> dict:
    """Kamuya açık çıktılar: URL ve İlan No İÇERMEZ."""
    s = s or settings(); out = s.public_dir; out.mkdir(parents=True, exist_ok=True)
    feats = feature_columns(table)
    cols = [c for c in BASE_COLS if c in table.columns] + feats
    t = table[cols].copy()
    t.to_csv(out / "regression_dataset.csv", index=False, encoding="utf-8-sig")
    t.to_csv(out / "value_points.csv", index=False, encoding="utf-8-sig")
    t.to_excel(out / "value_points.xlsx", index=False)
    gdf = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.longitude, t.latitude), crs=s.geo_crs)
    gdf.to_file(out / "value_points.geojson", driver="GeoJSON")
    gdf.to_file(out / "value_points.gpkg", layer="value_points", driver="GPKG")
    sh = gdf.rename(columns={c: SHP_MAP.get(c, c[:10]) for c in gdf.columns if c != "geometry"})
    for c in sh.columns:
        if sh[c].dtype == object: sh[c] = sh[c].astype(str)
    (out / "shp").mkdir(exist_ok=True)
    sh.to_file(out / "shp" / "value_points.shp", driver="ESRI Shapefile", encoding="utf-8")
    pd.DataFrame([{"shapefile_alan": SHP_MAP.get(c, c[:10]), "tam_ad": c} for c in t.columns]).to_csv(out / "shp_field_map.csv", index=False, encoding="utf-8-sig")
    (out / "data_dictionary.md").write_text(data_dictionary_md(t, s), encoding="utf-8")
    return {"n": len(t), "dir": str(out)}


def data_dictionary_md(table: pd.DataFrame, s=None) -> str:
    s = s or settings(); cfg = s.cfg["features"]
    fdoc = {}
    for r in cfg["rasters"]:
        for f in r["features"]:
            fdoc[f] = (f"{r['name']} – {r['method']}", r["unit"], f"{r['source']} (çözünürlük ≈ {r['resolution_m']} m)")
    for v in cfg["vectors"]:
        fdoc[v["feature"]] = (f"En yakın '{v['name']}' nesnesine Öklid uzaklığı (EPSG:32635)", "m", v["source"])
    lines = ["# Veri Sözlüğü – Silivri Arsa Değerleme", "",
             "Hedef: `unit_tl_m2` (TL/m²). Koordinat sistemi: enlem/boylam WGS84 (EPSG:4326); `x`,`y` EPSG:32635 (UTM 35N).",
             "Ham ilan metni, ilan URL'si ve İlan No bu dosyada/depoda YOKTUR (özel rapor ekinde saklanır).", "",
             "| Sütun | Açıklama | Birim | Kaynak |", "|---|---|---|---|"]
    for c in table.columns:
        d = COLUMN_DOCS.get(c) or fdoc.get(c) or ("-", "-", "-")
        lines.append(f"| `{c}` | {d[0]} | {d[1]} | {d[2]} |")
    lines += ["", "## Eksik değer politikası", "Eksik değerler uydurulmaz. Modelde sayısal sütunlar eğitim medyanı ile doldurulur (eksiklik göstergesi eklenir), kategorik eksikler 'bilinmiyor' sınıfı olur.",
              "Shapefile alan adları 10 karakterle sınırlıdır; eşleme `shp_field_map.csv` dosyasındadır."]
    return "\n".join(lines) + "\n"
