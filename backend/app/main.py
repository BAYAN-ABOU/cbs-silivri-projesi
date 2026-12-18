"""FastAPI arka ucu. Çalışma zamanında hiçbir dış analiz servisi çağrılmaz; yalnızca yerel veri/model/katman kullanılır."""
from __future__ import annotations
import csv, gzip, io, json, zipfile
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pyproj import Transformer
from . import schema as S
from .config import settings, ROOT
from .service import AppState, price_label
from .validation import UploadError

app = FastAPI(title="Silivri Arsa Değerleme CBS API", version="1.0.0")
_state: AppState | None = None


def state() -> AppState:
    global _state
    if _state is None:
        settings().ensure_dirs(); _state = AppState()
    return _state


def reset_state():
    global _state
    _state = None


class Parcel(BaseModel):
    latitude: float
    longitude: float
    area_m2: Optional[float] = None
    imar: Optional[str] = None
    emsal: Optional[float] = None
    gabari: Optional[float] = None
    tapu: Optional[str] = None


class CompareReq(Parcel):
    asking_price_tl: float


class Facility(BaseModel):
    latitude: float
    longitude: float


class ScenarioReq(Parcel):
    scenario_emsal: Optional[float] = None
    new_metro: list[Facility] = []
    new_park: list[Facility] = []


class AreaScenarioReq(BaseModel):
    kind: str
    latitude: float
    longitude: float
    radius_m: float = 3000


class RetrainReq(BaseModel):
    token: str


def _no_model(e):
    return HTTPException(status_code=409, detail={"tr": "Model henüz eğitilmedi. Önce veri yükleyip modeli eğitin.", "en": "No model trained yet. Upload data and train first."})


def _filters(budget_min, budget_max, area_min, area_max, imar, classes):
    return {"budget_min": budget_min, "budget_max": budget_max, "area_min": area_min, "area_max": area_max,
            "imar": [x for x in (imar or "").split(",") if x], "classes": [int(x) for x in (classes or "").split(",") if x.strip().isdigit()]}


def _guard(fn, *a):
    try:
        return fn(*a)
    except RuntimeError as e:
        if str(e) == "model_yok": raise _no_model(e)
        raise


@app.get("/api/health")
def health(): return {"ok": True}


@app.get("/api/meta")
def meta(): return state().meta()


@app.get("/api/listings")
def listings(budget_min: float | None = None, budget_max: float | None = None, area_min: float | None = None,
             area_max: float | None = None, imar: str | None = None, classes: str | None = None):
    return state().listings_geojson(_filters(budget_min, budget_max, area_min, area_max, imar, classes))


@app.get("/api/recommendations")
def recommendations(budget_min: float | None = None, budget_max: float | None = None, area_min: float | None = None,
                    area_max: float | None = None, imar: str | None = None, classes: str | None = None, n: int = 10):
    return {"items": state().recommend(_filters(budget_min, budget_max, area_min, area_max, imar, classes), n),
            "note_tr": "Sıralama, modelin CV dışı (out-of-fold) tahminlerine göre yapılır; model ilanı eğitimde görmeden tahmin etmiştir."}


@app.post("/api/predict")
def predict(p: Parcel): return _guard(state().predict, p.model_dump())


@app.post("/api/compare")
def compare(p: CompareReq): return _guard(state().compare, p.model_dump())


@app.post("/api/scenario")
def scenario(p: ScenarioReq): return _guard(state().scenario, p.model_dump())


@app.post("/api/scenario/area")
def scenario_area(p: AreaScenarioReq):
    if p.kind not in ("metro", "park"): raise HTTPException(400, "kind: metro|park")
    return _guard(state().scenario_area, p.model_dump())


# ---- harita katmanları ----
def _need_grid():
    st = state()
    if not st.grid.meta: raise HTTPException(409, detail={"tr": "Tahmin ızgarası henüz üretilmedi.", "en": "Prediction grid not generated yet."})
    return st.grid


@app.get("/api/grid/overlay")
def grid_overlay(mode: str = "value", classes: str | None = None, show_unreliable: bool = True):
    g = _need_grid()
    cl = [int(c) for c in (classes or "").split(",") if c.strip().isdigit()] or None
    png, bounds = g.overlay_png(mode, cl, show_unreliable)
    return Response(png, media_type="image/png", headers={"X-Bounds": json.dumps(bounds), "Access-Control-Expose-Headers": "X-Bounds", "Cache-Control": "no-cache"})


@app.get("/api/grid/heat")
def grid_heat():
    g = _need_grid(); return {"points": g.heat_points(state().s.cfg["grid"]["heat_max_points"])}


@app.get("/api/grid/legend")
def grid_legend(): return _need_grid().legend()


@app.get("/api/boundary")
def boundary():
    st = state()
    if not st.boundary.has_polygon: return {"type": "FeatureCollection", "features": []}
    return json.loads(st.boundary.gdf_geo.to_json())


@app.get("/api/spatial")
def spatial():
    st = state()
    if not st.model: raise HTTPException(409, detail={"tr": "Model yok.", "en": "No model."})
    p = st.model.dir / "spatial" / "moran_results.json"
    if not p.exists(): raise HTTPException(404, "Moran sonucu yok")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/model/figure/{name}")
def model_figure(name: str):
    st = state()
    if not st.model: raise HTTPException(409, "Model yok")
    allowed = {"actual_vs_predicted", "residuals", "feature_importance", "shap_summary", "shap_bar", "hyperparameter_comparison"}
    if name in ("moran_scatter", "lisa_map"):
        p = st.model.dir / "spatial" / f"{name}.png"
    elif name in allowed:
        p = st.model.dir / f"{name}.png"
    else:
        raise HTTPException(404)
    if not p.exists(): raise HTTPException(404, "Şekil yok")
    return FileResponse(p, media_type="image/png")


@app.get("/api/model/versions")
def versions(): return state().meta()["versions"]


@app.post("/api/model/activate/{version}")
def activate(version: str):
    from .modeling import set_current
    st = state()
    try: set_current(version, st.s)
    except KeyError: raise HTTPException(404, "Sürüm yok")
    with st.lock:
        st.reload()
        if st.model and st.boundary.has_polygon and not st.grid.meta:
            st.grid.generate(st.model, st.fb, st.boundary.poly)
    return st.meta()


# ---- yükleme / yeniden eğitim ----
@app.get("/api/template/{kind}")
def template(kind: str):
    cols = S.UPLOAD_COLUMNS
    if kind == "csv":
        return Response("\ufeff" + ",".join(cols) + "\n", media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=silivri_yukleme_sablonu.csv"})
    if kind == "geojson":
        gj = {"type": "FeatureCollection", "name": "silivri_yukleme_sablonu",
              "aciklama": "Her Feature bir parsel merkez noktasıdır (WGS84, [boylam, enlem]). properties içinde zorunlu: imar, area_m2, price_tl.",
              "properties_sablon": {c: None for c in cols if c not in ("latitude", "longitude")}, "features": []}
        return Response(json.dumps(gj, ensure_ascii=False, indent=2), media_type="application/geo+json", headers={"Content-Disposition": "attachment; filename=silivri_yukleme_sablonu.geojson"})
    if kind == "xlsx":
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Veri"; ws.append(cols)
        h = wb.create_sheet("Açıklama"); h.append(["Sütun", "Biçim", "Zorunluluk"])
        for c in cols: h.append([c, *S.UPLOAD_COLUMN_DOC[c]])
        b = io.BytesIO(); wb.save(b)
        return Response(b.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=silivri_yukleme_sablonu.xlsx"})
    raise HTTPException(404)


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(413, detail={"tr": "Dosya 25 MB sınırını aşıyor.", "en": "File exceeds the 25 MB limit."})
    try:
        return state().handle_upload(file.filename or "yukleme.csv", content)
    except UploadError as e:
        raise HTTPException(422, detail={"tr": e.tr, "en": e.en})


@app.post("/api/retrain")
def retrain(r: RetrainReq):
    st = state()
    if any(j["state"] == "running" for j in st.jobs.values()):
        raise HTTPException(409, detail={"tr": "Zaten çalışan bir eğitim var.", "en": "A training job is already running."})
    try: return st.start_retrain(r.token)
    except FileNotFoundError: raise HTTPException(404, detail={"tr": "Yükleme bulunamadı; dosyayı yeniden yükleyin.", "en": "Upload not found; upload the file again."})


@app.get("/api/retrain/{job_id}")
def retrain_status(job_id: str):
    j = state().jobs.get(job_id)
    if not j: raise HTTPException(404)
    return {k: v for k, v in j.items() if k != "trace"}


# ---- indirmeler ----
@app.get("/api/download/{what}")
def download(what: str):
    st = state()
    if what in ("listings_predictions.csv", "listings.geojson"):
        if st.table is None: raise HTTPException(409, detail={"tr": "Veri yok.", "en": "No data."})
        t = st._listing_frame()
        if what.endswith(".geojson"):
            return Response(json.dumps(st.listings_geojson({}), ensure_ascii=False), media_type="application/geo+json", headers={"Content-Disposition": f"attachment; filename={what}"})
        return Response(t.to_csv(index=False).encode("utf-8-sig"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f"attachment; filename={what}"})
    if what == "grid_rasters.zip":
        g = _need_grid(); b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(g.dir.glob("*.tif")) + [g.dir / "grid_meta.json"]: z.write(f, f.name)
        return Response(b.getvalue(), media_type="application/zip", headers={"Content-Disposition": "attachment; filename=silivri_grid_rasters.zip"})
    if what == "grid.csv.gz":
        g = _need_grid(); a, m = g.arrays, g.meta
        r, c = np.where(np.isfinite(a["pred"]))
        cell = m["cell_m"]; x = m["x0"] + (c + .5) * cell; y = m["ytop"] - (r + .5) * cell
        lon, lat = Transformer.from_crs(st.s.proj_crs, st.s.geo_crs, always_xy=True).transform(x, y)
        df = pd.DataFrame({"latitude": lat.round(6), "longitude": lon.round(6), "pred_tl_m2": a["pred"][r, c].round(1),
                           "price_index": a["index"][r, c].round(1), "value_class": a["cls"][r, c], "reliable": a["rel"][r, c]})
        b = io.BytesIO()
        with gzip.GzipFile(fileobj=b, mode="wb") as z: z.write(df.to_csv(index=False).encode())
        return Response(b.getvalue(), media_type="application/gzip", headers={"Content-Disposition": "attachment; filename=silivri_grid_predictions.csv.gz"})
    if what == "model_report.json":
        if not st.model: raise HTTPException(409, detail={"tr": "Model yok.", "en": "No model."})
        return Response(json.dumps(st.model.meta, ensure_ascii=False, indent=2, default=str), media_type="application/json", headers={"Content-Disposition": "attachment; filename=model_report.json"})
    raise HTTPException(404)


class ResultRows(BaseModel):
    rows: list[dict]


@app.post("/api/download/valuation.csv")
def download_valuation(r: ResultRows):
    if not r.rows: raise HTTPException(400, "Boş")
    keys = list(dict.fromkeys(k for row in r.rows for k in row))
    b = io.StringIO(); w = csv.DictWriter(b, fieldnames=keys); w.writeheader()
    for row in r.rows: w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    return Response("\ufeff" + b.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=degerleme_sonucu.csv"})


FRONT = ROOT / "frontend"
if FRONT.exists():
    app.mount("/", StaticFiles(directory=str(FRONT), html=True), name="frontend")
