"""Komut satırı boru hattı (03→06) + Excel şablonu uyumu. Sentetik test verisiyle; gerçek sonuç DEĞİLDİR."""
import json, os, subprocess, sys
from pathlib import Path
import openpyxl, pandas as pd
ROOT = Path(__file__).resolve().parents[1]


def run(script, env):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / script)], env={**os.environ, **env}, capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    return r.stdout


def test_template_roundtrip_and_pipeline(world, tmp_path):
    env = world["env"]; raw = world["raw"]
    wb = openpyxl.load_workbook(ROOT / "data/templates/silivri_arsa_ilan_veri_sablonu.xlsx"); ws = wb["Veri"]
    hdr = {ws.cell(4, c).value: c for c in range(1, ws.max_column + 1)}
    for i, r in enumerate(raw.itertuples(index=False), start=5):
        d = dict(zip(raw.columns, r))
        for k, v in d.items():
            if k == "İlan Tarihi": v = pd.to_datetime(v, dayfirst=True).to_pydatetime()
            ws.cell(i, hdr[k], None if (isinstance(v, float) and v != v) or v == "" else v)
        ws.cell(i, hdr["İlan No"], f"TEST-{i:04d}"); ws.cell(i, hdr["İlan URL"], f"https://example.invalid/test/{i}")
    p = Path(env["APP_DATA_DIR"]) / "private"; p.mkdir(parents=True, exist_ok=True); wb.save(p / "silivri_arsa_ilanlari.xlsx")
    out = run("03_build_dataset.py", env); assert "TAMAMLANMADI" in out      # 160 < 300 → asla 'tamamlandı' denmez
    rep = json.loads((p / "build_report.json").read_text()); assert rep["status"] == "TAMAMLANMADI" and rep["n_valid"] == 160
    priv = pd.read_csv(p / "value_points_private.csv"); assert {"ilan_no", "url"} <= set(priv.columns) and priv.ilan_no.str.startswith("TEST").all()
    pub = pd.read_csv(Path(env["APP_DATA_DIR"]) / "public" / "regression_dataset.csv"); assert not {"ilan_no", "url", "ada_no", "parsel_no", "kimden"} & set(pub.columns)
    assert (pub.unit_tl_m2 == pub.price_tl / pub.area_m2).all()
    run("04_spatial_analysis.py", env)
    run("05_train_models.py", env)
    run("06_generate_maps.py", env)
    o = Path(env["APP_OUTPUT_DIR"]); assert (o / "maps" / "land_value_tl_m2.png").exists() and (o / "maps" / "price_index.png").exists()
    assert list((o / "grid").glob("*/predicted_tl_m2.tif"))
