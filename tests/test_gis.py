import numpy as np, geopandas as gpd, shapely
from app.features import FeatureBuilder
from app.rasters import RasterLayer


def test_vector_distance_matches_shapely(world):
    fb = FeatureBuilder()
    xs = np.array([ *fb.to_xy([28.2], [41.07])[0], *fb.to_xy([28.25], [41.1])[0]]); ys = np.array([*fb.to_xy([28.2], [41.07])[1], *fb.to_xy([28.25], [41.1])[1]])
    d = fb.vectors["roads"].distance(xs, ys)
    ref = [min(g.distance(shapely.Point(x, y)) for g in fb.vectors["roads"].geoms) for x, y in zip(xs, ys)]
    assert np.allclose(d, ref, atol=1e-3)


def test_raster_buffer_mean_equals_manual(world):
    fb = FeatureBuilder(); lay = fb.rasters["ndvi"]
    x, y = fb.to_xy([28.2], [41.07]); got = lay.buffer_mean(x, y, 250)[0]
    r = lay._r(250); t = lay.transform
    c = int((x[0] - t.c) / t.a); rr = int((y[0] - t.f) / t.e)
    yy, xx = np.ogrid[-r:r + 1, -r:r + 1]; m = xx * xx + yy * yy <= r * r
    manual = np.nanmean(lay.arr[rr - r:rr + r + 1, c - r:c + r + 1][m])
    assert got == np.float32(manual) or abs(got - manual) < 1e-4


def test_features_complete_and_outside_nan(world):
    fb = FeatureBuilder()
    assert len(fb.spatial_features) >= 15 - 3   # 3 listing features + spatial >= 15 toplam
    df = fb.spatial([28.2, 10.0], [41.07, 10.0])
    assert df.iloc[0].notna().all() and df.drop(columns=[c for c in df if c.startswith("dist_")]).iloc[1].isna().all()
