# Test Belgeleri
`pytest` (≈40 sn). **Sentetik** düzenek (`tests/synthetic.py`) geçici klasörde sahte raster/vektör/ilan üretir; yalnızca yazılımı doğrular.
| Dosya | Kapsam |
|---|---|
| test_units.py | Türkçe sayı ayrıştırma, kategori normalleştirme, ±%15 etiket sınırları (84/85/115/116), mekânsal grup birleştirme (sızıntı), doğrulama hata kodları/mesajları, GeoJSON CRS reddi |
| test_gis.py | En yakın uzaklık = Shapely referansı, raster tampon ortalaması = elle hesap, kapsam dışı NaN |
| test_api_flow.py | Eğitim çıktıları, gizlilik (URL/İlan No yok), sızıntı mesafesi, tahmin/karşılaştırma/senaryo, güvenilmez bölge uyarısı, harita katmanları, filtreler, öneriler, indirmeler/şablonlar, yükleme hata mesajları, yeniden eğitim önce/sonra + ızgara yenileme + mükerrer atlama |
| test_scripts.py | Excel şablonu → 03→04→05→06 komut satırı hattı; 160<300 kayıtta durumun "TAMAMLANMADI" kalması |
Arayüz: jsdom ile canlı API'ye karşı duman testi (başlık/üye/danışman, tahmin, karşılaştırma, öneri, senaryo, katman, dil) – JS hatası yok. Gerçek tarayıcı/mobil görsel test yapılmadı.
**Test edilemeyenler:** GEE (`gee/*`) ve OSM (`01_fetch_osm.py`) betikleri bu ortamda internet/hesap olmadığından çalıştırılmadı.
