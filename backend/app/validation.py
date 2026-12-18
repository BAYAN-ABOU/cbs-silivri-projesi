"""Yükleme okuma + sütun/koordinat/değer doğrulaması. Hata mesajları Türkçe ve İngilizce, satır numaralı."""
from __future__ import annotations
import csv, io, json
from dataclasses import dataclass, field, asdict
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
from shapely.geometry import shape
from .config import settings
from . import schema as S

MAX_REPORTED = 200


@dataclass
class Issue:
    level: str          # error | warning
    code: str
    tr: str
    en: str
    row: int | None = None
    column: str | None = None


class UploadError(Exception):
    def __init__(self, tr, en):
        super().__init__(tr); self.tr, self.en = tr, en


def _decode(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    raise UploadError("Dosya kodlaması okunamadı (UTF-8 önerilir).", "File encoding could not be read (UTF-8 recommended).")


def read_upload(filename: str, content: bytes) -> pd.DataFrame:
    name = filename.lower()
    if name.endswith((".csv", ".txt")):
        text = _decode(content)
        head = text[:3000]
        sep = max([",", ";", "\t"], key=head.count)
        df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=False)
        df["_src_row"] = np.arange(len(df)) + 2
        return df
    if name.endswith((".xlsx", ".xlsm")):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        ws = wb["Veri"] if "Veri" in wb.sheetnames else wb[wb.sheetnames[0]]
        rows = list(ws.iter_rows(values_only=True))
        hdr = next((i for i, r in enumerate(rows[:15]) if sum(S.key(c) in S.ALIASES for c in r if c is not None) >= 3), None)
        if hdr is None:
            raise UploadError("Excel dosyasında başlık satırı bulunamadı. Şablonu kullanın.",
                              "No header row found in the Excel file. Use the template.")
        header = [str(c) if c is not None else f"_bos_{j}" for j, c in enumerate(rows[hdr])]
        recs = [dict(zip(header, r), _src_row=hdr + 2 + i) for i, r in enumerate(rows[hdr + 1:])]
        df = pd.DataFrame(recs)
        data_cols = [c for c in df.columns if not c.startswith("_bos_")]
        df = df[data_cols]
        chk = [c for c in data_cols if c != "_src_row" and S.ALIASES.get(S.key(c)) not in ("unit_tl_m2", "_mukerrer")]
        return df.dropna(how="all", subset=chk).reset_index(drop=True)
    if name.endswith((".geojson", ".json")):
        try:
            gj = json.loads(_decode(content))
        except json.JSONDecodeError as e:
            raise UploadError(f"GeoJSON ayrıştırılamadı: {e}", f"GeoJSON could not be parsed: {e}")
        crs = (gj.get("crs") or {}).get("properties", {}).get("name", "")
        if crs and not any(t in crs for t in ("CRS84", "4326")):
            raise UploadError(f"GeoJSON koordinat sistemi WGS84 (EPSG:4326) olmalı; dosyada '{crs}' tanımlı.",
                              f"GeoJSON CRS must be WGS84 (EPSG:4326); the file declares '{crs}'.")
        feats = gj.get("features") if gj.get("type") == "FeatureCollection" else None
        if feats is None:
            raise UploadError("GeoJSON bir FeatureCollection olmalı.", "GeoJSON must be a FeatureCollection.")
        recs = []
        for i, f in enumerate(feats):
            r = dict(f.get("properties") or {})
            g = f.get("geometry")
            if g and not any(S.ALIASES.get(S.key(k)) in ("latitude", "longitude") for k in r):
                try:
                    pt = shape(g)
                    pt = pt if pt.geom_type == "Point" else pt.centroid
                    r["longitude"], r["latitude"] = pt.x, pt.y
                    if g["type"] != "Point": r["_poly_centroid"] = True
                except Exception:
                    pass
            r["_src_row"] = i + 1
            recs.append(r)
        return pd.DataFrame(recs)
    raise UploadError("Desteklenmeyen dosya türü. CSV, XLSX veya GeoJSON yükleyin.",
                      "Unsupported file type. Upload CSV, XLSX or GeoJSON.")


class Boundary:
    """Çalışma alanı sınırı (varsa çokgen, yoksa kaba kutu)."""
    def __init__(self, s=None):
        s = s or settings()
        self.s = s
        self.poly = None
        p = s.boundary_path
        if p.exists():
            g = gpd.read_file(p)
            self.gdf_geo = g.to_crs(s.geo_crs)
            self.poly = g.to_crs(s.proj_crs).geometry.union_all()
            tol = s.cfg["study_area"].get("boundary_tolerance_m", 0)
            self.poly_tol = self.poly.buffer(tol)
            from pyproj import Transformer
            self.tr = Transformer.from_crs(s.geo_crs, s.proj_crs, always_xy=True)
        self.bbox = s.cfg["study_area"]["sanity_bbox"]

    @property
    def has_polygon(self): return self.poly is not None

    def inside(self, lon, lat):
        lon, lat = np.asarray(lon, dtype=float), np.asarray(lat, dtype=float)
        if self.poly is not None:
            x, y = self.tr.transform(lon, lat)
            return shapely.contains_xy(self.poly_tol, x, y)
        b = self.bbox
        return (lon >= b[0]) & (lon <= b[2]) & (lat >= b[1]) & (lat <= b[3])


def validate(df_raw: pd.DataFrame, boundary: Boundary | None = None, min_rows: int = 1):
    """Döner: (temiz_df, rapor_dict). Geçersiz satırlar temiz_df'e alınmaz."""
    boundary = boundary or Boundary()
    issues: list[Issue] = []
    add = lambda *a, **k: issues.append(Issue(*a, **k))
    df = df_raw.copy()
    src_rows = df["_src_row"].to_numpy() if "_src_row" in df else np.arange(len(df)) + 1
    ren, seen = {}, {}
    for c in df.columns:
        if c == "_src_row": continue
        t = S.ALIASES.get(S.key(c))
        if t is None: continue
        if t in seen:
            add("warning", "dup_col", f"'{c}' sütunu '{seen[t]}' ile aynı alanı tanımlıyor; yok sayıldı.",
                f"Column '{c}' duplicates '{seen[t]}'; ignored.", column=c)
            continue
        seen[t] = c; ren[c] = t
    unknown = [c for c in df.columns if c not in ren and c != "_src_row"]
    df = df[list(ren) + (["_src_row"] if "_src_row" in df else [])].rename(columns=ren)
    if "_poly_centroid" in df_raw.columns:
        add("warning", "poly_centroid", "Poligon geometriler için merkez noktası kullanıldı.", "Polygon centroids were used for polygon geometries.")
    if unknown:
        add("warning", "unknown_cols", f"Tanınmayan sütunlar yok sayıldı: {', '.join(map(str, unknown[:10]))}.",
            f"Unrecognised columns ignored: {', '.join(map(str, unknown[:10]))}.")
    missing_cols = [c for c in S.REQUIRED if c not in df.columns]
    for c in missing_cols:
        add("error", "missing_column", f"Zorunlu sütun eksik: '{c}'. Şablondaki sütun adlarını kullanın.",
            f"Required column missing: '{c}'. Use the template's column names.", column=c)
    n = len(df)
    ok = np.ones(n, dtype=bool)

    def mark(i, level, code, tr, en, col=None):
        add(level, code, tr, en, int(src_rows[i]), col)
        if level == "error": ok[i] = False

    def num_col(c, req=False, pos=False, parser=S.parse_number, label=None):
        label = label or c
        vals = np.full(n, np.nan)
        if c not in df.columns: return vals
        for i, v in enumerate(df[c].tolist()):
            try:
                x = parser(v)
            except Exception:
                mark(i, "error", "bad_number", f"'{label}' sayı olmalı, bulunan değer: '{v}'.", f"'{label}' must be numeric, found: '{v}'.", c); continue
            if np.isnan(x):
                if req: mark(i, "error", "empty", f"'{label}' boş olamaz.", f"'{label}' cannot be empty.", c)
                continue
            if pos and x <= 0: mark(i, "error", "not_positive", f"'{label}' sıfırdan büyük olmalı (değer: {x:g}).", f"'{label}' must be > 0 (value: {x:g}).", c)
            vals[i] = x
        return vals

    area = num_col("area_m2", True, True, label="Arsa alanı (m²)")
    price = num_col("price_tl", True, True, label="Fiyat (TL)")
    lat = num_col("latitude", True, label="Latitude")
    lon = num_col("longitude", True, label="Longitude")
    emsal = num_col("emsal", label="Emsal (KAKS)")
    gab = num_col("gabari", parser=S.parse_gabari, label="Gabari")
    for i in range(n):
        if np.isfinite(lat[i]) and np.isfinite(lon[i]):
            if abs(lat[i]) > 90 or abs(lon[i]) > 180:
                mark(i, "error", "coord_range", f"Koordinat geçersiz (enlem {lat[i]}, boylam {lon[i]}). Ondalık derece (WGS84) kullanın; projeksiyonlu metre değil.",
                     f"Invalid coordinate (lat {lat[i]}, lon {lon[i]}). Use decimal degrees (WGS84), not projected metres.", "latitude")
            elif 27 < lat[i] < 30 and 40 < lon[i] < 42:
                mark(i, "error", "swapped", "Enlem ve boylam yer değiştirmiş görünüyor (Silivri için enlem ≈41, boylam ≈28).",
                     "Latitude and longitude look swapped (for Silivri lat ≈41, lon ≈28).", "latitude")
    with np.errstate(invalid="ignore"):
        valid_xy = np.isfinite(lat) & np.isfinite(lon) & ok
    if valid_xy.any():
        ins = np.zeros(n, dtype=bool)
        ins[valid_xy] = boundary.inside(lon[valid_xy], lat[valid_xy])
        for i in np.where(valid_xy & ~ins)[0]:
            mark(i, "error", "outside", f"Nokta Silivri çalışma alanının dışında (enlem {lat[i]:.5f}, boylam {lon[i]:.5f}). Başka ilçeden veri kullanılamaz.",
                 f"Point is outside the Silivri study area (lat {lat[i]:.5f}, lon {lon[i]:.5f}). Data from other districts is not allowed.", "latitude")
    if "emsal" in df.columns:
        for i in range(n):
            if np.isfinite(emsal[i]):
                if emsal[i] < 0 or emsal[i] > 10: mark(i, "error", "emsal_range", f"Emsal (KAKS) 0–10 aralığında olmalı (değer: {emsal[i]:g}).", f"FAR (KAKS) must be within 0–10 (value: {emsal[i]:g}).", "emsal")
                elif emsal[i] > 5: mark(i, "warning", "emsal_high", f"Emsal çok yüksek görünüyor ({emsal[i]:g}); kontrol edin.", f"FAR looks very high ({emsal[i]:g}); please check.", "emsal")
    imar = pd.Series(["bilinmiyor"] * n, dtype=object)
    if "imar" in df.columns:
        n_unknown = 0
        for i, v in enumerate(df["imar"].tolist()):
            if S.is_missing(v):
                n_unknown += 1; continue  # değer uydurulmaz: 'bilinmiyor' sınıfı
            c = S.normalize_imar(v); imar.iloc[i] = c
            if c == "diger": mark(i, "warning", "imar_unknown", f"İmar durumu '{v}' tanınmadı, 'diger' olarak kodlandı.", f"Zoning '{v}' not recognised; coded as 'diger'.", "imar")
        if n_unknown:
            add("warning", "imar_missing", f"{n_unknown} satırda İmar durumu belirtilmemiş; 'Belirtilmemiş' sınıfı olarak kodlandı (değer uydurulmadı).",
                f"{n_unknown} rows have no zoning status; coded as the 'unspecified' class (no value invented).", column="imar")
    tapu = pd.Series([S.normalize_tapu(v) for v in df["tapu"]] if "tapu" in df.columns else [None] * n, dtype=object)
    kimden = pd.Series([S.normalize_kimden(v) for v in df["kimden"]] if "kimden" in df.columns else [None] * n, dtype=object)
    date = pd.Series([pd.NaT] * n)
    if "ilan_tarihi" in df.columns:
        date = pd.to_datetime(df["ilan_tarihi"], dayfirst=True, errors="coerce")
        for i in np.where(date.isna() & ~df["ilan_tarihi"].map(S.is_missing).to_numpy())[0]:
            mark(i, "warning", "bad_date", f"İlan tarihi okunamadı: '{df['ilan_tarihi'].iloc[i]}' (gg.aa.yyyy kullanın).", f"Listing date unreadable: '{df['ilan_tarihi'].iloc[i]}' (use dd.mm.yyyy).", "ilan_tarihi")
    tdate = pd.to_datetime(df["toplama_tarihi"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d").values if "toplama_tarihi" in df.columns else None
    out = pd.DataFrame({
        "_src_row": src_rows, "latitude": lat, "longitude": lon, "area_m2": area, "price_tl": price,
        "unit_tl_m2": np.where((area > 0) & (price > 0), price / np.where(area > 0, area, np.nan), np.nan),
        "imar": imar, "emsal": emsal, "gabari": gab, "tapu": tapu, "kimden": kimden,
        "ilan_tarihi": date.dt.strftime("%Y-%m-%d").values,
    })
    for c in ("mahalle", "ada_no", "parsel_no", "konum_kalitesi", "ilan_no", "url"):
        out[c] = df[c].map(lambda v: None if S.is_missing(v) else str(v).strip()).values if c in df.columns else None
    # dosya içi mükerrerler
    key_cols = out[["latitude", "longitude", "area_m2", "price_tl"]].round(6)
    dup = key_cols.duplicated(keep="first").to_numpy() & ok
    if out["ilan_no"].notna().any():
        dup |= out["ilan_no"].notna().to_numpy() & out["ilan_no"].duplicated(keep="first").to_numpy() & ok
    for i in np.where(dup)[0]:
        mark(i, "error", "duplicate", "Mükerrer kayıt (aynı konum/alan/fiyat veya aynı İlan No); ilk kayıt korunur.",
             "Duplicate record (same location/area/price or same listing id); the first one is kept.")
    # uç değer uyarısı (robust z)
    u = out["unit_tl_m2"].to_numpy()
    good = np.isfinite(u) & ok
    if good.sum() >= 10:
        lu = np.log(u[good]); med = np.median(lu); mad = np.median(np.abs(lu - med)) * 1.4826 or 1e-9
        z = (np.log(np.where(np.isfinite(u), np.maximum(u, 1e-9), 1)) - med) / mad
        for i in np.where(good & (np.abs(z) > 4))[0]:
            mark(i, "warning", "outlier", f"Birim fiyat uç değer olabilir ({u[i]:,.0f} TL/m²; medyan ≈ {np.exp(med):,.0f}). Kaynağı kontrol edin.",
                 f"Unit price may be an outlier ({u[i]:,.0f} TL/m²; median ≈ {np.exp(med):,.0f}). Check the source.", "price_tl")
    m_ok = int(ok.sum())
    if m_ok >= 30:
        n_pairs = out.loc[ok, ["latitude", "longitude"]].round(6).drop_duplicates().shape[0]
        if n_pairs / m_ok < 0.5:
            add("warning", "coord_clustered", f"Koordinatların yalnızca {n_pairs} tanesi benzersiz ({m_ok} satırdan). Bu, parsel konumu yerine mahalle/sokak merkezi kullanıldığını gösterir; "
                "Moran's I, mekânsal çapraz doğrulama ve haritalar güvenilir olmaz. Her ilan için harita üzerinden konum girin.",
                f"Only {n_pairs} of {m_ok} coordinates are unique. This suggests neighbourhood/street centroids were used instead of parcel locations; "
                "Moran's I, spatial CV and maps will not be reliable. Enter a map location for each listing.", column="latitude")
    out["toplama_tarihi"] = tdate
    clean = out[ok].drop(columns=["_src_row"]).reset_index(drop=True)
    errs = [i for i in issues if i.level == "error"]
    warns = [i for i in issues if i.level == "warning"]
    report = {
        "ok": len(errs) == 0 and len(clean) >= min_rows,
        "n_rows": int(n), "n_valid": int(len(clean)), "n_invalid": int(n - ok.sum()),
        "n_errors": len(errs), "n_warnings": len(warns),
        "errors": [asdict(i) for i in errs[:MAX_REPORTED]], "warnings": [asdict(i) for i in warns[:MAX_REPORTED]],
        "columns_found": sorted(set(ren.values())), "columns_missing": missing_cols,
        "boundary_check": "polygon" if boundary.has_polygon else "bbox (sınır dosyası yok / no boundary file)",
        "message_tr": ("Doğrulama başarılı." if len(errs) == 0 else f"{len(errs)} hata bulundu; hatalı satırlar eğitime alınmaz."),
        "message_en": ("Validation passed." if len(errs) == 0 else f"{len(errs)} error(s) found; invalid rows are excluded from training."),
    }
    return clean, report
