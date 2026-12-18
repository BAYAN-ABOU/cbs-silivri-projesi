# Gizlilik ve Veri Politikası
- İlanlar elle, herkese açık sayfalardan toplanır; bot/otomatik veri çekme yoktur; siteler kullanım koşullarına uygun kullanılır.
- Satıcı adı ve telefon numarası **hiçbir dosyada** tutulmaz.
- **İlan URL ve İlan No**: yalnızca `data/private/` (gitignore) ve özel rapor ekinde. `export_public()` ve `build_rows()` bunları (ayrıca ada/parsel/kimden) kamuya açık tabloya almaz (testle doğrulanır: `test_training_artifacts`).
- Uygulamaya yüklenen dosyalardaki URL/İlan No sunucuda saklanmaz (`handle_upload` siler); ilan işaretlerinde yalnızca model değişkenleri (konum, fiyat, m², imar, emsal, gabari, tapu, tarih) gösterilir.
- Kimlik bilgisi/anahtar depoya konmaz (`.gitignore`).
