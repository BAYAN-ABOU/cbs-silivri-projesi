# Gereksinim Kontrol Listesi (100 puan) – Silivri

Durum: ✅ yazılım tamam ve test edildi · 🟡 kod hazır, **gerçek veri/hesap/erişim bekliyor** · ⛔ bu ortamda engelli (sizin hesabınız/elle iş gerekir) · ❌ yapılmadı

> Sentetik testler yazılımı doğrular; hiçbir sentetik değer rapora/modele/depoya girmez. Gerçek sonuçlar için veri gereklidir.

## 1) Çalışma alanı ve ilan toplama (10)
| Madde | Durum |
|---|---|
| Silivri ilçe sınırı (OSM) indirme betiği | 🟡 `scripts/01_fetch_osm.py` hazır; internet gerekir. OSM sınırı resmî sınırla karşılaştırılmalı |
| Silivri'de yeterli ilan var mı kontrolü | ⛔ Elle sayım gerekir (otomatik çekme yasak) – sonucu bildirin |
| Sentinel-2 RGB + tarih (GEE) | 🟡 `gee/silivri_features.js`, `gee/export_layers.py` hazır; GEE yetkilendirmesi sizde |
| ≥300 gerçek, benzersiz ilan (≤~2 ay) | ⛔ **Elle toplanacak**; 0/300 |
| Excel + CSV şablon (formüllü birim fiyat, mükerrer kontrolü, doğrulama) | ✅ `data/templates/` |
| Satıcı adı/telefon yok, URL kaydı | ✅ şablon/kural; URL yalnızca özel |
## 2) Koordinat ve ilan ayrıntıları (10)
| Birim fiyat = fiyat/alan, value_points.{xlsx,csv,shp,geojson,gpkg} dışa aktarımı | ✅ kod + test (sentetik) · 🟡 gerçek veriyle üretilecek |
| Koordinatlar elle (harita) doğrulanır; yaklaşık/eksik bayrağı | ✅ alan var · ⛔ koordinatlar elle girilecek |
## 3) Öznitelikler (10)
| ≥15 öznitelik (5 ilan + 9 uzaktan algılama + 8 erişilebilirlik = 22) | ✅ kod · 🟡 katmanlar gerçek veriyle indirilecek |
| Kaynak/tarih/çözünürlük belgesi | ✅ `config.yaml`, `docs/feature_catalog.md`, `data_dictionary.md` · 🟡 tarihler GEE çalıştırılınca `gee_acquisition_log.json` |
## 4) Mekânsal regresyon veri seti (10)
| Temizleme, mükerrer, koordinat doğrulama, EPSG:32635, kategorik kodlama, uç değer uyarısı | ✅ |
| Global Moran's I, serpme grafiği, LISA haritası, anlamlılık | ✅ kod + test · 🟡 gerçek sonuç veriyle |
| regression_dataset.csv, value_points.gpkg/.shp, data_dictionary.md | ✅ kod · 🟡 gerçek veriyle |
## 5) Model (15)
| RF, XGBoost, LightGBM; hiperparametre; iç içe mekânsal blok CV; sızıntı denetimi | ✅ kod + test |
| R², RMSE (TL/m²), karşılaştırma tablosu, gerçek-tahmin, artık, önem, SHAP, model kaydı | ✅ kod + test · 🟡 gerçek sonuç veriyle (başarım uydurulmaz) |
## 6) Haritalama (5)
| 30 m ızgara, TL/m², endeks (medyan=100), sınıf haritası, ısı haritası, güvenilmez bölge bayrağı, GeoTIFF | ✅ kod + test · 🟡 gerçek model ile |
## 7) Web uygulaması (20)
| 28 işlev (tıklayarak tahmin, ilan işaretleri, karşılaştırma ±%15, filtreler, öneri, ısı/endeks haritası, gösterge, senaryo, emsal/park/metro, yükleme, doğrulama, yeniden eğitim, önce/sonra, sürüm, indirmeler) | ✅ uygulandı, API + arayüz (jsdom) testleri geçti |
| Her sayfada başlık, **üyeler**, danışman, uyarı | ✅ · ⛔ üye adları sizden |
| Dış servis yok (çalışma zamanı) | ✅ |
## 8) GitHub, Zenodo, barındırma (20)
| Depo yapısı, README, requirements, .gitignore, CITATION/.zenodo betiği, Dockerfile | ✅ |
| Gerçek commit geçmişi (her üyenin katkısı) | ⛔ Üyeler kendi commit'lerini atmalı |
| GitHub yayını, Zenodo DOI, herkese açık barındırma URL'si | ⛔ Sizin hesaplarınız gerekir |
## 9) Rapor
| Word + PDF rapor (gerçek sonuç, şekil, ekran görüntüsü, doğrulanmış kaynakça) | ❌ Gerçek sonuçlar olmadan yazılmadı; veri geldikten sonra hazırlanacak |
