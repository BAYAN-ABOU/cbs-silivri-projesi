import io, json, time, numpy as np, pandas as pd, pytest
from conftest import wait_job


def test_status_before_training_is_honest(world, client):
    s = client.get("/api/meta").json()
    assert s["project"]["course_code"] == "BSM419" and "Silivri" in s["project"]["study_area"]
    assert "Sohaib" in s["project"]["supervisor"] and s["disclaimer"]["tr"]
    assert client.post("/api/predict", json={"latitude": 41.07, "longitude": 28.2}).status_code in (200, 409)


def test_training_artifacts(world, trained):
    from app.config import settings
    s = settings(); v = s.models_dir / "v001"
    for f in ("model.joblib", "feature_config.json", "metadata.json", "model_comparison.csv", "hyperparameter_results.csv", "actual_vs_predicted.png",
              "residuals.png", "feature_importance.png", "shap_summary.png", "spatial/moran_scatter.png", "spatial/lisa_map.png", "spatial/moran_results.json"):
        assert (v / f).exists(), f
    cmp = pd.read_csv(v / "model_comparison.csv")
    assert {"RandomForest", "XGBoost", "LightGBM"} <= set(cmp.model)
    meta = json.loads((v / "metadata.json").read_text())
    assert meta["cv"]["min_train_test_distance_m"] > s.cfg["modeling"]["duplicate_radius_m"]   # sızıntı yok
    assert meta["n_features"] >= 15
    for f in ("regression_dataset.csv", "value_points.csv", "value_points.geojson", "value_points.gpkg", "shp/value_points.shp", "data_dictionary.md"):
        assert (s.public_dir / f).exists(), f
    pub = pd.read_csv(s.public_dir / "regression_dataset.csv")
    assert not {"url", "ilan_no", "ada_no", "parsel_no", "kimden"} & set(pub.columns)   # gizlilik
    assert "unit_tl_m2" in pub and np.allclose(pub.unit_tl_m2, pub.price_tl / pub.area_m2)


def test_predict_compare_scenario(world, client, trained):
    p = {"latitude": 41.08, "longitude": 28.2, "area_m2": 500, "imar": "Konut İmarlı", "emsal": 1.0}
    r = client.post("/api/predict", json=p).json()
    assert r["unit_tl_m2"] > 0 and r["total_tl"] == pytest.approx(r["unit_tl_m2"] * 500) and r["coverage"]["reliable"]
    far = client.post("/api/predict", json={**p, "latitude": 40.0}).json()
    assert far["warning_tr"] and not far["coverage"]["reliable"]
    c = client.post("/api/compare", json={**p, "asking_price_tl": r["total_tl"] * 0.7}).json(); assert c["label"] == "UCUZ"
    c = client.post("/api/compare", json={**p, "asking_price_tl": r["total_tl"] * 1.05}).json(); assert c["label"] == "MAKUL"
    c = client.post("/api/compare", json={**p, "asking_price_tl": r["total_tl"] * 1.4}).json(); assert c["label"] == "PAHALI"
    sc = client.post("/api/scenario", json={**p, "scenario_emsal": 2.0, "new_park": [{"latitude": 41.081, "longitude": 28.201}]}).json()
    assert "dist_park_m" in sc["changed_inputs"] and "emsal" in sc["changed_inputs"] and sc["scenario_unit_tl_m2"] != sc["base_unit_tl_m2"]
    sa = client.post("/api/scenario/area", json={"kind": "metro", "latitude": 41.08, "longitude": 28.2}).json()
    assert sa["n"] > 0


def test_map_layers_and_filters(world, client, trained):
    for mode in ("value", "index", "class"):
        r = client.get(f"/api/grid/overlay?mode={mode}"); assert r.status_code == 200 and r.content[:4] == b"\x89PNG"
        b = json.loads(r.headers["x-bounds"]); assert 40.9 < b[0][0] < 41.3
    assert len(client.get("/api/grid/heat").json()["points"]) > 100
    lg = client.get("/api/grid/legend").json(); assert len(lg["classes"]) == 5
    allf = client.get("/api/listings").json()["features"]; assert len(allf) == 120
    f = client.get("/api/listings?imar=konut&area_min=300&area_max=1500&budget_max=5000000").json()["features"]
    assert all(x["properties"]["imar"] == "konut" and 300 <= x["properties"]["area_m2"] <= 1500 and x["properties"]["price_tl"] <= 5e6 for x in f)
    assert "url" not in allf[0]["properties"] and "ilan_no" not in allf[0]["properties"]
    rec = client.get("/api/recommendations?n=5").json()["items"]
    assert len(rec) == 5 and rec[0]["diff_pct"] <= rec[-1]["diff_pct"]
    cl = client.get("/api/listings?classes=1").json()["features"]; assert all(x["properties"]["value_class"] == 1 for x in cl)


def test_downloads_and_templates(world, client, trained):
    for kind in ("csv", "geojson", "xlsx"): assert client.get(f"/api/template/{kind}").status_code == 200
    for n in ("listings_predictions.csv", "listings.geojson", "grid_rasters.zip", "grid.csv.gz", "model_report.json"):
        r = client.get(f"/api/download/{n}"); assert r.status_code == 200 and len(r.content) > 50, n
    r = client.post("/api/download/valuation.csv", json={"rows": [{"a": 1, "b": "ş"}]}); assert "ş" in r.text


def test_upload_errors_are_clear(world, client, trained):
    bad = world["raw"].iloc[:3].copy().astype(object); bad.loc[0, "Fiyat (TL)"] = "abc"; bad.loc[1, "Latitude"] = 10.0; bad.loc[1, "Longitude"] = 10.0
    r = client.post("/api/upload", files={"file": ("b.csv", bad.to_csv(index=False).encode(), "text/csv")}).json()
    assert not r["ok"] and r["n_errors"] >= 2 and all(e["row"] and e["tr"] for e in r["errors"])


def test_retrain_before_after_and_regeneration(world, client, trained):
    new = world["raw"].iloc[120:].to_csv(index=False).encode("utf-8-sig")
    rep = client.post("/api/upload", files={"file": ("n.csv", new, "text/csv")}).json(); assert rep["ok"]
    job = client.post("/api/retrain", json={"token": rep["token"]}).json(); res = wait_job(client, job["id"])
    assert res["state"] == "done", res.get("error")
    out = res["result"]; assert out["before"]["version"] == "v001" and out["after"]["version"] == "v002" and out["grid_regenerated"]
    assert out["before"]["old_model_on_new_rows"]["n"] == 40 and out["added"] == 40
    m = client.get("/api/meta").json(); assert m["current_version"] == "v002" and m["model"]["n_train"] == 160 and m["grid"]["version"] == "v002"
    # aynı dosyayı tekrar yüklemek mükerrer olarak atlanır
    rep = client.post("/api/upload", files={"file": ("n.csv", new, "text/csv")}).json()
    job = client.post("/api/retrain", json={"token": rep["token"]}).json(); res = wait_job(client, job["id"])
    assert res["result"]["skipped_duplicates"] == 40
