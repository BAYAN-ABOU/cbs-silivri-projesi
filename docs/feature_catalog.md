# Öznitelik Kataloğu (otomatik, config.yaml'dan)

Tampon yarıçapı (raster): 250 m. Tarihler GEE çalıştırılınca `data/layers/gee_acquisition_log.json` dosyasına yazılır.

| Öznitelik | Birim | Çözünürlük | Kaynak | Yöntem |
|---|---|---|---|---|
| `ndvi_mean` | indeks (-1..1) | 30 m | Sentinel-2 SR Harmonized (COPERNICUS/S2_SR_HARMONIZED), GEE | Bulut maskeli medyan kompozit; (B8-B4)/(B8+B4); 250 m tampon ortalaması |
| `ndbi_mean` | indeks (-1..1) | 30 m | Sentinel-2 SR Harmonized, GEE | (B11-B8)/(B11+B8); 250 m tampon ortalaması |
| `mndwi_mean` | indeks (-1..1) | 30 m | Sentinel-2 SR Harmonized, GEE | (B3-B11)/(B3+B11); 250 m tampon ortalaması |
| `ntl_mean` | nW/cm²/sr | 463 m | NOAA VIIRS DNB aylık (NOAA/VIIRS/DNB/MONTHLY_V1/VCMCFG), GEE | Dönem medyanı avg_rad; 30 m'ye yeniden örneklendi; 250 m tampon ortalaması |
| `elev_m` | m | 30 m | SRTM GL1 (USGS/SRTMGL1_003), GEE | 250 m tampon ortalaması |
| `slope_deg` | derece | 30 m | SRTM GL1 → ee.Terrain.slope, GEE | 250 m tampon ortalaması |
| `lc_mode` | sınıf kodu / % | 10 m | ESA WorldCover v200 (ESA/WorldCover/v200), GEE | Tampon içi çoğunluk sınıfı; sınıf 50 (yapılaşmış) oranı × 100 |
| `builtup_pct` | sınıf kodu / % | 10 m | ESA WorldCover v200 (ESA/WorldCover/v200), GEE | Tampon içi çoğunluk sınıfı; sınıf 50 (yapılaşmış) oranı × 100 |
| `ndbi_change` | indeks farkı | 30 m | Sentinel-2 SR Harmonized (iki yıl karşılaştırması), GEE | NDBI(son yıl) - NDBI(başlangıç yılı); yapılaşma değişimi vekili; 250 m tampon ortalaması |
| `dist_center_m` | m | vektör | OpenStreetMap (place=town/city, Silivri) | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_road_m` | m | vektör | OpenStreetMap highway=motorway|trunk|primary|secondary (+_link) | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_transit_m` | m | vektör | OpenStreetMap highway=bus_stop, public_transport=platform|station, railway=station | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_metro_m` | m | vektör | OpenStreetMap railway=station + station=subway|light_rail (bölge tamponu içinde) | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_school_m` | m | vektör | OpenStreetMap amenity=school | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_hospital_m` | m | vektör | OpenStreetMap amenity=hospital|clinic | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_park_m` | m | vektör | OpenStreetMap leisure=park|garden | En yakın nesneye Öklid uzaklığı (EPSG:32635) |
| `dist_coast_m` | m | vektör | OpenStreetMap natural=coastline | En yakın nesneye Öklid uzaklığı (EPSG:32635) |

İlan öznitelikleri: `area_m2`, `imar` (kategori), `emsal`, `gabari` (kat), `tapu` (kategori).
