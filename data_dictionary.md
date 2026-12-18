# Veri Sözlüğü – Silivri Arsa Değerleme

Hedef: `unit_tl_m2` (TL/m²). Koordinat sistemi: enlem/boylam WGS84 (EPSG:4326); `x`,`y` EPSG:32635 (UTM 35N).
Ham ilan metni, ilan URL'si ve İlan No bu dosyada/depoda YOKTUR (özel rapor ekinde saklanır).

| Sütun | Açıklama | Birim | Kaynak |
|---|---|---|---|
| `record_id` | Kayıt kimliği (S###/U…); ilan numarası DEĞİLDİR | - | Proje (sıralı üretilir) |
| `source` | Kaydın kaynağı: 'base' (ilk veri) veya 'upload:<kod>' | - | Proje |
| `ilan_tarihi` | İlan yayın tarihi | YYYY-MM-DD | Kamuya açık ilan (elle toplandı) |
| `mahalle` | Mahalle adı | - | Kamuya açık ilan |
| `imar` | İmar durumu (normalleştirilmiş sınıf: konut, ticari, karma, sanayi, tarim, imarsiz, diger) | kategori | Kamuya açık ilan |
| `area_m2` | Parsel yüzölçümü | m² | Kamuya açık ilan |
| `price_tl` | İlan (istenen) toplam fiyat | TL | Kamuya açık ilan |
| `unit_tl_m2` | HEDEF DEĞİŞKEN: birim fiyat = price_tl / area_m2 | TL/m² | Hesaplanır |
| `emsal` | KAKS / Emsal | oran | Kamuya açık ilan |
| `gabari` | Gabari (kat sayısı; metre girildiyse 3 m/kat varsayımıyla kata çevrilir) | kat | Kamuya açık ilan |
| `tapu` | Tapu durumu (mustakil, hisseli, kat_mulkiyeti, kat_irtifaki, kooperatif, tapusuz, diger) | kategori | Kamuya açık ilan |
| `konum_kalitesi` | Koordinat doğruluğu bayrağı (Doğrulanmış/Yaklaşık) | - | Elle belirlenir |
| `latitude` | Parsel merkez enlemi | derece (WGS84) | Harita üzerinden elle |
| `longitude` | Parsel merkez boylamı | derece (WGS84) | Harita üzerinden elle |
| `x` | Projeksiyonlu X | m (EPSG:32635) | pyproj ile dönüştürülür |
| `y` | Projeksiyonlu Y | m (EPSG:32635) | pyproj ile dönüştürülür |
| `ndvi_mean` | ndvi – Bulut maskeli medyan kompozit; (B8-B4)/(B8+B4); 250 m tampon ortalaması | indeks (-1..1) | Sentinel-2 SR Harmonized (COPERNICUS/S2_SR_HARMONIZED), GEE (çözünürlük ≈ 30 m) |
| `ndbi_mean` | ndbi – (B11-B8)/(B11+B8); 250 m tampon ortalaması | indeks (-1..1) | Sentinel-2 SR Harmonized, GEE (çözünürlük ≈ 30 m) |
| `mndwi_mean` | mndwi – (B3-B11)/(B3+B11); 250 m tampon ortalaması | indeks (-1..1) | Sentinel-2 SR Harmonized, GEE (çözünürlük ≈ 30 m) |
| `ntl_mean` | ntl – Dönem medyanı avg_rad; 30 m'ye yeniden örneklendi; 250 m tampon ortalaması | nW/cm²/sr | NOAA VIIRS DNB aylık (NOAA/VIIRS/DNB/MONTHLY_V1/VCMCFG), GEE (çözünürlük ≈ 463 m) |
| `elev_m` | dem – 250 m tampon ortalaması | m | SRTM GL1 (USGS/SRTMGL1_003), GEE (çözünürlük ≈ 30 m) |
| `slope_deg` | slope – 250 m tampon ortalaması | derece | SRTM GL1 → ee.Terrain.slope, GEE (çözünürlük ≈ 30 m) |
| `lc_mode` | landcover – Tampon içi çoğunluk sınıfı; sınıf 50 (yapılaşmış) oranı × 100 | sınıf kodu / % | ESA WorldCover v200 (ESA/WorldCover/v200), GEE (çözünürlük ≈ 10 m) |
| `builtup_pct` | landcover – Tampon içi çoğunluk sınıfı; sınıf 50 (yapılaşmış) oranı × 100 | sınıf kodu / % | ESA WorldCover v200 (ESA/WorldCover/v200), GEE (çözünürlük ≈ 10 m) |
| `ndbi_change` | ndbi_change – NDBI(son yıl) - NDBI(başlangıç yılı); yapılaşma değişimi vekili; 250 m tampon ortalaması | indeks farkı | Sentinel-2 SR Harmonized (iki yıl karşılaştırması), GEE (çözünürlük ≈ 30 m) |
| `dist_center_m` | En yakın 'center' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap (place=town/city, Silivri) |
| `dist_road_m` | En yakın 'roads' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap highway=motorway|trunk|primary|secondary (+_link) |
| `dist_transit_m` | En yakın 'transit' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap highway=bus_stop, public_transport=platform|station, railway=station |
| `dist_metro_m` | En yakın 'metro' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap railway=station + station=subway|light_rail (bölge tamponu içinde) |
| `dist_school_m` | En yakın 'schools' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap amenity=school |
| `dist_hospital_m` | En yakın 'hospitals' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap amenity=hospital|clinic |
| `dist_park_m` | En yakın 'parks' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap leisure=park|garden |
| `dist_coast_m` | En yakın 'coast' nesnesine Öklid uzaklığı (EPSG:32635) | m | OpenStreetMap natural=coastline |

## Eksik değer politikası
Eksik değerler uydurulmaz. Modelde sayısal sütunlar eğitim medyanı ile doldurulur (eksiklik göstergesi eklenir), kategorik eksikler 'bilinmiyor' sınıfı olur.
Shapefile alan adları 10 karakterle sınırlıdır; eşleme `shp_field_map.csv` dosyasındadır.
