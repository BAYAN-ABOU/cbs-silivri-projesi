"""Sütun adları, takma adlar, kategori normalleştirme ve sayı ayrıştırma."""
from __future__ import annotations
import math, re
import numpy as np
import pandas as pd

TR_TO_ASCII = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g", "ü": "u", "Ü": "u",
                             "ö": "o", "Ö": "o", "ç": "c", "Ç": "c", "²": "2"})


def key(s) -> str:
    s = str(s).translate(TR_TO_ASCII).lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


TR_HEADERS = {  # Excel şablonundaki başlık -> iç ad
    "İlan No": "ilan_no", "İlan Tarihi": "ilan_tarihi", "Veri Toplama Tarihi": "toplama_tarihi", "İlan URL": "url",
    "İl": "il", "İlçe": "ilce", "Mahalle": "mahalle", "Ada No": "ada_no", "Parsel No": "parsel_no",
    "İmar Durumu": "imar", "Yüzölçümü (m²)": "area_m2", "Fiyat (TL)": "price_tl", "Birim Fiyat (TL/m²)": "unit_tl_m2",
    "KAKS (Emsal)": "emsal", "Gabari": "gabari", "Tapu Durumu": "tapu", "Kimden": "kimden",
    "Latitude": "latitude", "Longitude": "longitude", "Konum Kalitesi": "konum_kalitesi",
    "Projected X (EPSG:32635)": "x", "Projected Y (EPSG:32635)": "y", "Eksik Bilgi Notu": "eksik_not",
    "Mükerrer Kontrolü": "_mukerrer",
}
ALIASES = {key(k): v for k, v in TR_HEADERS.items()}
for v in set(TR_HEADERS.values()):
    ALIASES[key(v)] = v
ALIASES.update({"kaks": "emsal", "emsal": "emsal", "alan": "area_m2", "m2": "area_m2", "yuzolcumu": "area_m2",
                "fiyat": "price_tl", "price": "price_tl", "lat": "latitude", "enlem": "latitude",
                "lon": "longitude", "lng": "longitude", "long": "longitude", "boylam": "longitude",
                "imar_durumu": "imar", "tapu_durumu": "tapu", "birim_fiyat": "unit_tl_m2",
                "ilan_tarih": "ilan_tarihi", "tarih": "ilan_tarihi"})

REQUIRED = ["latitude", "longitude", "area_m2", "price_tl"]  # imar: boşsa "bilinmiyor" sınıfı (değer uydurulmaz)
UPLOAD_COLUMNS = ["ilan_tarihi", "mahalle", "imar", "area_m2", "price_tl", "emsal", "gabari", "tapu", "kimden",
                  "latitude", "longitude", "ada_no", "parsel_no", "konum_kalitesi"]
UPLOAD_COLUMN_DOC = {
    "ilan_tarihi": ("gg.aa.yyyy", "isteğe bağlı"), "mahalle": ("metin", "isteğe bağlı"),
    "imar": ("Konut / Ticari / Karma / Sanayi / Tarım / İmarsız / Diğer", "isteğe bağlı (boşsa 'Belirtilmemiş' sınıfı)"),
    "area_m2": ("m², sayı", "ZORUNLU"), "price_tl": ("TL, sayı (toplam fiyat)", "ZORUNLU"),
    "emsal": ("KAKS, örn. 1.5", "isteğe bağlı"), "gabari": ("kat sayısı veya metre", "isteğe bağlı"),
    "tapu": ("Müstakil / Hisseli / Kat Mülkiyeti / Kat İrtifakı / Kooperatif / Tapusuz", "isteğe bağlı"),
    "kimden": ("Sahibinden / Emlak Ofisinden / İnşaat Firmasından", "isteğe bağlı"),
    "latitude": ("ondalık derece, WGS84", "ZORUNLU"), "longitude": ("ondalık derece, WGS84", "ZORUNLU"),
    "ada_no": ("metin/sayı", "isteğe bağlı"), "parsel_no": ("metin/sayı", "isteğe bağlı"),
    "konum_kalitesi": ("Doğrulanmış / Yaklaşık", "isteğe bağlı"),
}

IMAR_LABELS = {"konut": "Konut imarlı", "ticari": "Ticari / turizm", "karma": "Ticari + konut (karma)",
               "sanayi": "Sanayi / depolama", "tarim": "Tarla / bağ-bahçe / zeytinlik", "imarsiz": "İmarsız / plansız",
               "diger": "Diğer", "bilinmiyor": "Belirtilmemiş"}
TAPU_LABELS = {"mustakil": "Müstakil parsel", "hisseli": "Hisseli tapu", "kat_mulkiyeti": "Kat mülkiyeti",
               "kat_irtifaki": "Kat irtifakı", "kooperatif": "Kooperatif hisseli", "tapusuz": "Tapusuz / zilliyet",
               "diger": "Diğer"}


def is_missing(v) -> bool:
    if v is None: return True
    if isinstance(v, float) and math.isnan(v): return True
    if isinstance(v, str) and v.strip().lower() in ("", "nan", "none", "null", "-", "yok", "belirtilmemiş"): return True
    return v is pd.NA or v is pd.NaT


def parse_number(v):
    """Türkçe/İngilizce sayı biçimlerini ayrıştırır. Başarısızsa ValueError, boşsa NaN."""
    if is_missing(v): return float("nan")
    if isinstance(v, (int, float, np.integer, np.floating)): return float(v)
    s = str(v).strip().replace("\u00a0", "").replace(" ", "")
    s = re.sub(r"(?i)(tl|₺|m2|m²)$", "", s)
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    return float(s)


def parse_gabari(v):
    """Gabari -> kat sayısı. 'kat' içeriyorsa kat; metre ise 3 m/kat varsayımıyla kata çevrilir (belgelenmiştir)."""
    if is_missing(v): return float("nan")
    if isinstance(v, (int, float, np.integer, np.floating)):
        x = float(v)
        return x if x <= 25 else x / 3.0
    s = key(v)
    if "serbest" in s: return float("nan")
    m = re.search(r"(\d+(?:[.,]\d+)?)", str(v).replace(",", "."))
    if not m: raise ValueError(str(v))
    x = float(m.group(1))
    if "kat" in s: return x
    if re.search(r"(^|_)(m|metre|hmax|h_max|yukseklik)(_|$)", s) or x > 25: return x / 3.0
    return x


def normalize_imar(v):
    if is_missing(v): return None
    s = key(v)
    if "karma" in s or ("ticari" in s and "konut" in s): return "karma"
    if any(w in s for w in ("konut", "villa", "apartman", "toplu_konut", "mesken")): return "konut"
    if any(w in s for w in ("ticari", "turizm", "ofis", "otel")): return "ticari"
    if any(w in s for w in ("sanayi", "depolama", "organize", "lojistik")): return "sanayi"
    if any(w in s for w in ("tarla", "tarim", "zeytin", "bag", "bahce", "meyve", "ciftlik")): return "tarim"
    if any(w in s for w in ("imarsiz", "plansiz", "arazi", "orman")): return "imarsiz"
    return "diger"


def normalize_tapu(v):
    if is_missing(v): return None
    s = key(v)
    if "hisse" in s and "kooperatif" in s: return "kooperatif"
    if "kooperatif" in s: return "kooperatif"
    if "hisse" in s: return "hisseli"
    if "kat_mulk" in s: return "kat_mulkiyeti"
    if "kat_irtifak" in s: return "kat_irtifaki"
    if "mustakil" in s or "parsel" in s: return "mustakil"
    if "tapusuz" in s or "zilliyet" in s or "tahsis" in s: return "tapusuz"
    return "diger"


def normalize_kimden(v):
    if is_missing(v): return None
    s = key(v)
    if "sahib" in s: return "sahibinden"
    if "emlak" in s: return "emlak_ofisi"
    if "insaat" in s: return "insaat_firmasi"
    if "banka" in s or "belediye" in s or "kurum" in s: return "kurum"
    return "diger"
