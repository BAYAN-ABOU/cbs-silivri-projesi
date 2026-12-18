# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

**Çalışma alanı:** Silivri, İstanbul · **Üniversite:** Karabük Üniversitesi · **Bölüm:** Bilgisayar Mühendisliği
**Ders:** BSM419 Coğrafi Bilgi Sistemleri *(PDF'te README maddesinde CME434 geçmektedir; ders kodu danışmandan teyit edilecektir)*
**Danışman:** Dr. Öğr. Üyesi Sohaib K. M. Abujayyab

| | |
|---|---|
| **Grup üyeleri ve öğrenci numaraları** | _(eklenecek – `python scripts/set_members.py "Ad Soyad:No" ...`)_ |
| **Barındırılan uygulama** | _(yayın sonrası eklenecek)_ |
| **Zenodo DOI** | _(gerçek DOI alındıktan sonra rozet eklenecek)_ |

> ⚠ **Durum (17 Aralık 2026):** Boru hattı ilk veri seti (375 geçerli kayıt) ve gerçek GEE/OSM katmanlarıyla çalıştırıldı; model v001 eğitildi. **Mevcut model zayıftır** (mekânsal CV R² ≈ 0,03; bkz. `models/v001/model_comparison.csv`). Nedenler ve sınırlılıklar: `docs/data_limitations.md`. Bu sonuçlar karar desteği için güvenilir tahmin olarak SUNULMAMALIDIR.

## Proje açıklaması
Silivri ilçesindeki "Satılık Arsa" ilanlarının birim fiyatını (TL/m²) CBS (OpenStreetMap, Sentinel-2/VIIRS/SRTM/WorldCover türevi öznitelikler) ve makine öğrenmesi (Random Forest, XGBoost, LightGBM) ile modelleyen, sonuçları etkileşimli bir web CBS uygulamasında sunan karar destek sistemidir. Değerlendirme **iç içe mekânsal blok çapraz doğrulama** ile yapılır; en iyi model SHAP ile açıklanır; Global Moran's I ve LISA ile mekânsal özilişki test edilir.

> Sonuçlar yol göstericidir; lisanslı bir değerleme uzmanının resmî ekspertizi değildir. Senaryo sonuçları model tabanlı tahminlerdir, nedensel etki garantisi vermez.

## Mimari
- `backend/app` – FastAPI + GeoPandas/Rasterio/scikit-learn/XGBoost/LightGBM/SHAP/esda. **Çalışma zamanında dış servis çağrılmaz**; öznitelikler yerel raster/vektör katmanlarından hesaplanır.
- `frontend` – Leaflet tabanlı Türkçe/İngilizce arayüz (kütüphaneler `frontend/vendor` içinde yereldir; çevrimiçi altlık harita isteğe bağlıdır).
- `gee` – Google Earth Engine betikleri (yalnızca veri hazırlama). `scripts` – OSM indirme, veri seti, Moran/LISA, eğitim, harita üretimi.
- `data/layers` yerel raster/vektör katmanları · `models/vNNN` model sürümleri · `outputs` haritalar ve ızgara.

## Kurulum
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # çalıştırma + eğitim
pip install -r requirements-gis.txt      # yalnızca OSM/GEE veri hazırlama için
```
## Kullanım (veri hazırlandığında)
```bash
python scripts/01_fetch_osm.py                         # Silivri sınırı + OSM katmanları (internet)
python gee/export_layers.py --project <gee-proje>      # uzaktan algılama katmanları (GEE hesabı; ya da gee/silivri_features.js)
python scripts/02_make_excel_template.py               # şablon (yeniden üretim)
# Elle topladığınız ilanları data/private/silivri_arsa_ilanlari.xlsx dosyasına işleyin (≥300 kayıt)
python scripts/run_all.py                              # veri seti → Moran/LISA → model eğitimi → haritalar
PYTHONPATH=backend uvicorn app.main:app --port 8000    # http://localhost:8000
```
Uygulamadan da veri yüklenip model yeniden eğitilebilir ("Veri & Model" sekmesi). Grup üyeleri: `python scripts/set_members.py "Ad Soyad:No" ...`

## Gizlilik ve veri kuralları
İlanlar **elle** toplanır; bot/otomatik çekme yoktur; satıcı adı/telefon kaydedilmez. **İlan URL ve İlan No** yalnızca `data/private/` (gitignore) ve özel rapor ekinde tutulur; `data/public/` çıktıları (value_points.*, regression_dataset.csv) bunları içermez. Ayrıntı: `docs/privacy.md`.

## Test
`pip install -r requirements-dev.txt && pytest` (bkz. `docs/testing.md`). Testler **sentetik** düzenek kullanır; gerçek sonuç üretmez.

## Dağıtım
`Dockerfile`, `render.yaml`, `Procfile` hazırdır (bkz. `docs/deployment.md`).
