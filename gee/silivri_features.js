/**
 * Silivri (İstanbul) – Google Earth Engine Code Editor betiği
 * 1) Sentinel-2 RGB görüntü (seçilen tarih konsola yazdırılır)
 * 2) NDVI / NDBI / MNDWI / VIIRS gece ışıkları / yükseklik / eğim / arazi örtüsü / NDBI değişimi katmanları
 * Katmanları Drive'a dışa aktarır (Tasks sekmesi → Run). EPSG:32635. Çıktıları data/layers/ içine kopyalayın:
 *   ndvi.tif, ndbi.tif, mndwi.tif, ntl.tif, dem.tif, slope.tif, landcover.tif, ndbi_change.tif
 * ÖNEMLİ: Kendi Silivri sınırınızı (OSM/resmî) asset olarak yükleyip BOUNDARY_ASSET'e yazın.
 * Yedek: FAO GAUL (resmî sınır değildir). Veri kümesi kimlikleri çalıştırma sırasında doğrulanmalıdır.
 */
var BOUNDARY_ASSET = '';   // örn. 'projects/<proje>/assets/silivri_boundary'
var region = BOUNDARY_ASSET ? ee.FeatureCollection(BOUNDARY_ASSET).geometry()
  : ee.FeatureCollection('FAO/GAUL/2015/level2').filter(ee.Filter.eq('ADM2_NAME', 'Silivri')).geometry();
Map.centerObject(region, 10);
Map.addLayer(region, {color: 'yellow'}, 'Silivri sınırı', true, 0.5);

var END = ee.Date(Date.now()), START = END.advance(-12, 'month');              // yıllık medyan (mevsimselliği azaltır)
var BASE_END = END.advance(-4, 'year'), BASE_START = BASE_END.advance(-12, 'month'); // değişim için karşılaştırma dönemi

function maskS2(img) {
  var scl = img.select('SCL');
  var ok = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)).and(scl.neq(11));
  return img.updateMask(ok).divide(10000).copyProperties(img, ['system:time_start']);
}
function s2(a, b) {
  return ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region).filterDate(a, b)
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 60)).map(maskS2);
}
var cur = s2(START, END).median(), base = s2(BASE_START, BASE_END).median();
var ndvi = cur.normalizedDifference(['B8', 'B4']).rename('ndvi');
var ndbi = cur.normalizedDifference(['B11', 'B8']).rename('ndbi');
var mndwi = cur.normalizedDifference(['B3', 'B11']).rename('mndwi');
var ndbiChange = ndbi.subtract(base.normalizedDifference(['B11', 'B8'])).rename('ndbi_change');
var ntl = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMCFG')
  .filterDate(END.advance(-18, 'month'), END).select('avg_rad').median().rename('ntl');
var srtm = ee.Image('USGS/SRTMGL1_003');
var dem = srtm.rename('dem'), slope = ee.Terrain.slope(srtm).rename('slope');
var lc = ee.ImageCollection('ESA/WorldCover/v200').first().select('Map').rename('landcover');  // 2021, 10 m

// --- Sentinel-2 RGB: son 60 günün en az bulutlu GÜNÜ ---
var recent = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').filterBounds(region)
  .filterDate(END.advance(-60, 'day'), END).filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)).sort('CLOUDY_PIXEL_PERCENTAGE');
var days = recent.aggregate_array('system:time_start').map(function (t) { return ee.Date(t).format('YYYY-MM-dd'); });
print('Sentinel-2 uygun görüntü günleri (son 60 gün):', days);
var bestDay = ee.String(ee.List(days).get(0));
var rgb = recent.filterDate(bestDay, ee.Date(bestDay).advance(1, 'day')).mosaic().select(['B4', 'B3', 'B2']);
print('SEÇİLEN GÖRÜNTÜ TARİHİ:', bestDay);
Map.addLayer(rgb.clip(region), {min: 0, max: 3000}, 'Sentinel-2 RGB');
Export.image.toDrive({image: rgb.clip(region).visualize({min: 0, max: 3000}), description: 'silivri_s2_rgb',
  region: region, scale: 10, crs: 'EPSG:32635', maxPixels: 1e10});

[[ndvi, 'ndvi'], [ndbi, 'ndbi'], [mndwi, 'mndwi'], [ntl, 'ntl'], [dem, 'dem'], [slope, 'slope'], [ndbiChange, 'ndbi_change']].forEach(function (p) {
  Export.image.toDrive({image: p[0].toFloat().clip(region), description: p[1], fileNamePrefix: p[1],
    region: region, scale: 30, crs: 'EPSG:32635', maxPixels: 1e10});
});
Export.image.toDrive({image: lc.toByte().clip(region), description: 'landcover', fileNamePrefix: 'landcover',
  region: region, scale: 10, crs: 'EPSG:32635', maxPixels: 1e10});
print('Güncel dönem:', START.format('YYYY-MM-dd'), END.format('YYYY-MM-dd'),
  ' Karşılaştırma dönemi:', BASE_START.format('YYYY-MM-dd'), BASE_END.format('YYYY-MM-dd'));
