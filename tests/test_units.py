import numpy as np, pandas as pd, pytest
from app import schema as S
from app.service import price_label
from app.spatial import spatial_groups
from app.validation import validate, Boundary, read_upload, UploadError


def test_parse_number_turkish_formats():
    assert S.parse_number("1.250.000,50") == 1250000.5
    assert S.parse_number("1.250.000") == 1250000
    assert S.parse_number("1,5") == 1.5
    assert np.isnan(S.parse_number(""))
    with pytest.raises(ValueError): S.parse_number("abc")


def test_category_normalisation():
    assert S.normalize_imar("Konut İmarlı") == "konut"
    assert S.normalize_imar("Ticari+Konut") == "karma"
    assert S.normalize_imar("Tarla") == "tarim"
    assert S.normalize_tapu("Hisseli Tapu") == "hisseli"
    assert S.parse_gabari("4 kat") == 4 and S.parse_gabari("Hmax 9.5 m") == pytest.approx(9.5 / 3)


@pytest.mark.parametrize("asking,pred,label", [(84, 100, "UCUZ"), (85, 100, "MAKUL"), (115, 100, "MAKUL"), (116, 100, "PAHALI"), (50, 100, "UCUZ"), (100, 100, "MAKUL")])
def test_price_label_thresholds(asking, pred, label):
    assert price_label(asking, pred)[0] == label


def test_spatial_groups_merge_close_points():
    # blok sınırının iki yanındaki iki nokta 10 m arayla -> aynı grupta olmalı (sızıntı önleme)
    x = np.array([2999.0, 3009.0, 8000.0, 15000.0]); y = np.zeros(4)
    g = spatial_groups(x, y, 3000, 30)
    assert g[0] == g[1] and g[0] != g[2] and g[2] != g[3]


def test_validation_messages(world):
    df = pd.DataFrame({"Latitude": ["41.07", "28.2", "41.07", "40.0", "41.07"], "Longitude": ["28.2", "41.07", "28.2", "28.2", "28.2"],
                       "Yüzölçümü (m²)": ["500", "500", "-5", "500", "500"], "Fiyat (TL)": ["1.000.000", "1000000", "1000000", "1000000", "x"],
                       "İmar Durumu": ["Konut", "Konut", "Konut", "Konut", "Konut"]})
    clean, rep = validate(df, Boundary())
    codes = {(e["row"], e["code"]) for e in rep["errors"]}
    assert (2, "swapped") in codes or (2, "outside") in codes   # DataFrame girdisinde satır no 1 tabanlı
    assert (3, "not_positive") in codes and (4, "outside") in codes and (5, "bad_number") in codes
    assert not rep["ok"] and rep["n_valid"] == 1
    assert all(e["tr"] and e["en"] for e in rep["errors"])


def test_missing_required_columns(world):
    _, rep = validate(pd.DataFrame({"Latitude": ["41.0"], "Longitude": ["28.2"]}), Boundary())
    assert set(rep["columns_missing"]) == {"area_m2", "price_tl"} and not rep["ok"]


def test_geojson_crs_rejected():
    with pytest.raises(UploadError):
        read_upload("a.geojson", b'{"type":"FeatureCollection","crs":{"type":"name","properties":{"name":"EPSG:32635"}},"features":[]}')


def test_unsupported_type():
    with pytest.raises(UploadError): read_upload("a.pdf", b"x")


def test_missing_zoning_becomes_unknown_class_not_error(world):
    df = pd.DataFrame({"Latitude": ["41.08"], "Longitude": ["28.2"], "Yüzölçümü (m²)": ["500"], "Fiyat (TL)": ["1000000"], "İmar Durumu": ["Belirtilmemiş"]})
    clean, rep = validate(df, Boundary())
    assert rep["ok"] and clean["imar"].iloc[0] == "bilinmiyor"
    assert any(w["code"] == "imar_missing" for w in rep["warnings"])


def test_clustered_coordinates_warning(world):
    n = 40  # 40 listings but only 2 distinct points (e.g. neighbourhood centroids)
    df = pd.DataFrame({"Latitude": ["41.08", "41.09"] * (n // 2), "Longitude": ["28.2", "28.21"] * (n // 2),
                       "Yüzölçümü (m²)": [str(300 + i) for i in range(n)], "Fiyat (TL)": [str(1_000_000 + 1000 * i) for i in range(n)],
                       "İmar Durumu": ["Konut"] * n})
    _, rep = validate(df, Boundary())
    assert any(w["code"] == "coord_clustered" for w in rep["warnings"])
