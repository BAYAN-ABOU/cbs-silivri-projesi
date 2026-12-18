"""Uygulama durumu ve iş mantığı (tahmin, karşılaştırma, öneri, senaryo, yeniden eğitim)."""
from __future__ import annotations
import json, threading, traceback, uuid
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from . import dataset as D, schema as S
from .config import settings
from .features import FeatureBuilder, SCENARIO_FEATURE
from .grid import GridStore, CLASS_NAMES
from .modeling import load_current, train_all, list_versions, set_current, metrics
from .validation import Boundary, read_upload, validate

DISCLAIMER_TR = ("Bu sistemin sonuçları yalnızca karar desteği ve yol göstermek amaçlıdır; lisanslı bir gayrimenkul değerleme uzmanının "
                 "hazırladığı resmî ekspertiz raporu değildir. Senaryo sonuçları model tabanlı tahminlerdir, nedensel etki garantisi vermez.")
DISCLAIMER_EN = ("Results are for decision support and guidance only and do not constitute an official valuation by a licensed real estate "
                 "valuation expert. Scenario results are model-based estimates, not guaranteed causal effects.")


def price_label(asking_total, predicted_total, tol=0.15):
    diff = round(asking_total / predicted_total - 1.0, 9)   # kayan nokta sınır hatalarını önler (tam ±%15 = MAKUL)
    if diff < -tol: lab = "UCUZ"
    elif diff > tol: lab = "PAHALI"
    else: lab = "MAKUL"
    return lab, diff


class AppState:
    def __init__(self):
        self.s = settings(); self.lock = threading.RLock()
        self.fb = FeatureBuilder(self.s); self.boundary = Boundary(self.s)
        self.grid = GridStore(self.s); self.jobs: dict = {}
        self.reload()

    def reload(self):
        with self.lock:
            self.table = D.load_table(self.s)
            self.model = load_current(self.s)
            self.oof = None
            if self.model is not None:
                self.oof = pd.read_csv(self.model.dir / "oof_predictions.csv").set_index("record_id")["oof_best"]
                self.grid.load(self.model.version)
            else:
                self.grid.load("none")

    # ---------- durum ----------
    def status(self):
        n_layers = sum(1 for l in self.fb.layer_status if l["available"])
        problems = []
        if n_layers == 0: problems.append({"tr": "Hiçbir raster/vektör katmanı yok (data/layers). GEE ve OSM betiklerini çalıştırın.", "en": "No raster/vector layers found (data/layers). Run the GEE and OSM scripts."})
        if self.table is None or len(self.table) == 0: problems.append({"tr": "Henüz ilan verisi yok. 'Veri & Model' sekmesinden şablona uygun veri yükleyin.", "en": "No listing data yet. Upload template-conformant data in the 'Data & Model' tab."})
        if self.model is None: problems.append({"tr": "Model henüz eğitilmedi. Veri yükleyip 'Yeniden eğit' düğmesini kullanın.", "en": "No model trained yet. Upload data and press 'Retrain'."})
        elif not self.grid.meta: problems.append({"tr": "Tahmin ızgarası üretilmedi (sınır dosyası eksik olabilir).", "en": "Prediction grid not generated (boundary file may be missing)."})
        n = 0 if self.table is None else len(self.table)
        return {"ready": self.model is not None, "has_grid": bool(self.grid.meta), "n_listings": n,
                "target_listings": self.s.cfg["data"]["min_listings_target"],
                "dataset_complete": n >= self.s.cfg["data"]["min_listings_target"],
                "layers": self.fb.layer_status, "n_layers_available": n_layers, "problems": problems,
                "boundary": "polygon" if self.boundary.has_polygon else "bbox"}

    def meta(self):
        m = self.model.meta if self.model else None
        reg = list_versions(self.s)
        return {"project": self.s.project_info(), "status": self.status(), "disclaimer": {"tr": DISCLAIMER_TR, "en": DISCLAIMER_EN},
                "model": None if m is None else {"version": m["version"], "trained_at": m["trained_at"], "best_model": m["best_model"],
                                                 "n_train": m["n_train"], "metrics": m["metrics_best"], "metrics_all": m["metrics_all"],
                                                 "cv": m["cv"], "features": m["features"], "moran": m.get("moran"), "best_params": m["best_params"]},
                "versions": reg["versions"], "current_version": reg["current"],
                "imar_labels": S.IMAR_LABELS, "tapu_labels": S.TAPU_LABELS, "tolerance": self.s.cfg["comparison"]["tolerance"],
                "grid": self.grid.meta, "reference_parcel": None if not self.model else self.model.cfg["reference_parcel"]}

    # ---------- tahmin ----------
    def _need_model(self):
        if self.model is None:
            raise RuntimeError("model_yok")

    def _frame(self, lon, lat, area, imar, emsal, gabari, tapu, extra=None):
        ref = self.model.cfg["reference_parcel"]; assumptions = []
        row = self.fb.spatial(lon, lat, extra)
        x, y = self.fb.to_xy(lon, lat)
        def pick(v, key_, label):
            if v is None or (isinstance(v, float) and np.isnan(v)):
                assumptions.append({"field": label, "value": ref.get(key_)}); return ref.get(key_)
            return v
        row["area_m2"] = pick(area, "area_m2", "area_m2")
        row["imar"] = S.normalize_imar(imar) if imar else pick(None, "imar", "imar")
        row["emsal"] = pick(emsal, "emsal", "emsal"); row["gabari"] = pick(gabari, "gabari", "gabari")
        row["tapu"] = S.normalize_tapu(tapu) if tapu else pick(None, "tapu", "tapu")
        return row, float(np.ravel(x)[0]), float(np.ravel(y)[0]), assumptions

    def _predict_row(self, lon, lat, area, imar, emsal, gabari, tapu, extra=None):
        df, x, y, ass = self._frame(lon, lat, area, imar, emsal, gabari, tapu, extra)
        unit = float(self.model.predict(df)[0])
        rel, d, nout, miss = self.model.coverage(df, [x], [y], self.s)
        return unit, df, {"reliable": bool(rel[0]), "nearest_training_m": float(d[0]), "features_out_of_range": int(nout[0]),
                          "features_missing": int(miss[0])}, ass

    def predict(self, p):
        self._need_model()
        unit, df, cov, ass = self._predict_row(p["longitude"], p["latitude"], p.get("area_m2"), p.get("imar"), p.get("emsal"), p.get("gabari"), p.get("tapu"))
        area = float(df["area_m2"].iloc[0]); q10, q90 = self.model.meta["residual_ratio_q10_q90"]
        x, y = self.fb.to_xy(p["longitude"], p["latitude"]); g = self.grid.value_at(float(np.ravel(x)[0]), float(np.ravel(y)[0]))
        inside = bool(np.ravel(self.boundary.inside(p["longitude"], p["latitude"]))[0])
        return {"unit_tl_m2": unit, "area_m2": area, "total_tl": unit * area, "range_unit_tl_m2": [unit * q10, unit * q90],
                "range_total_tl": [unit * q10 * area, unit * q90 * area], "inside_study_area": inside, "coverage": cov,
                "assumptions": ass, "price_index": (unit / self.grid.meta["median_tl_m2"] * 100) if self.grid.meta else None,
                "grid_cell": g, "model_version": self.model.version,
                "range_note_tr": "Aralık, mekânsal CV artıklarının %10–%90 oranlarına dayanır (tipik hata aralığı; garanti değildir).",
                "warning_tr": None if (cov["reliable"] and inside) else "Konum model kapsamı dışında veya yeterince eğitim verisi yok; tahmin GÜVENİLİR DEĞİLDİR."}

    def compare(self, p):
        r = self.predict(p)
        asking = float(p["asking_price_tl"]); tol = self.s.cfg["comparison"]["tolerance"]
        lab, diff = price_label(asking, r["total_tl"], tol)
        r.update({"asking_price_tl": asking, "asking_unit_tl_m2": asking / r["area_m2"], "diff_pct": diff * 100, "label": lab,
                  "label_tr": {"UCUZ": "UCUZ (tahminin %15'ten fazla altında)", "MAKUL": "MAKUL (tahmin ±%15 içinde)", "PAHALI": "PAHALI (tahminin %15'ten fazla üstünde)"}[lab]})
        return r

    def scenario(self, p):
        self._need_model()
        base, df0, cov0, ass = self._predict_row(p["longitude"], p["latitude"], p.get("area_m2"), p.get("imar"), p.get("emsal"), p.get("gabari"), p.get("tapu"))
        extra = {}; notes = []
        for k in ("metro", "park"):
            pts = p.get(f"new_{k}") or []
            if pts:
                f = SCENARIO_FEATURE[k]
                if f not in self.model.cfg["spatial_features"]:
                    notes.append({"tr": f"Modelde '{f}' özniteliği yok (katman eksik); {k} senaryosu uygulanamadı.", "en": f"Model has no '{f}' feature (layer missing); {k} scenario not applied."})
                else:
                    extra[k] = [(q["longitude"], q["latitude"]) for q in pts]
        emsal = p.get("scenario_emsal") if p.get("scenario_emsal") is not None else p.get("emsal")
        new, df1, cov1, _ = self._predict_row(p["longitude"], p["latitude"], p.get("area_m2"), p.get("imar"), emsal, p.get("gabari"), p.get("tapu"), extra)
        area = float(df0["area_m2"].iloc[0])
        changed = {c: [float(df0[c].iloc[0]), float(df1[c].iloc[0])] for c in df1.columns if c in df0 and pd.api.types.is_numeric_dtype(df0[c]) and not pd.isna(df0[c].iloc[0]) and abs(float(df0[c].iloc[0]) - float(df1[c].iloc[0])) > 1e-6}
        return {"base_unit_tl_m2": base, "scenario_unit_tl_m2": new, "delta_unit_tl_m2": new - base, "delta_pct": (new / base - 1) * 100,
                "base_total_tl": base * area, "scenario_total_tl": new * area, "changed_inputs": changed, "notes": notes, "reliable": cov0["reliable"],
                "disclaimer_tr": "Bu sonuç model tabanlı bir tahmindir; gözlemlenen verilerdeki ilişkiyi yansıtır, nedensel etki garantisi vermez."}

    def scenario_area(self, p):
        """Yeni park/metro tesisinin çevredeki ilan noktalarında model tabanlı fiyat değişimi."""
        self._need_model()
        if self.table is None: return {"affected": []}
        key_ = p["kind"]; f = SCENARIO_FEATURE[key_]
        if f not in self.model.cfg["spatial_features"]:
            return {"affected": [], "note": {"tr": f"Modelde '{f}' yok.", "en": f"Model has no '{f}'."}}
        t = self.table.copy(); X0 = t.copy()
        ex = self.fb.to_xy(p["longitude"], p["latitude"]); dist = np.hypot(t["x"] - float(ex[0]), t["y"] - float(ex[1]))
        t = t[dist <= p.get("radius_m", 3000)].copy()
        if t.empty: return {"affected": []}
        t1 = t.copy(); px, py = float(np.ravel(ex[0])[0]), float(np.ravel(ex[1])[0])
        t1[f] = np.minimum(t1[f], np.hypot(t1["x"] - px, t1["y"] - py))
        a, b = self.model.predict(t), self.model.predict(t1)
        out = [{"record_id": r, "base": float(u), "scenario": float(v), "delta_pct": float((v / u - 1) * 100)} for r, u, v in zip(t["record_id"], a, b)]
        return {"affected": out, "mean_delta_pct": float(np.mean([o["delta_pct"] for o in out])), "n": len(out)}

    # ---------- ilanlar ----------
    def _listing_frame(self):
        t = self.table.copy()
        if self.oof is not None: t["pred_unit"] = t["record_id"].map(self.oof)
        else: t["pred_unit"] = np.nan
        if self.grid.meta:
            t["value_class"] = pd.Series(np.digitize(t["pred_unit"].fillna(0), self.grid.meta["breaks_tl_m2"]) + 1, index=t.index).where(t["pred_unit"].notna())
        else:
            t["value_class"] = np.nan
        tol = self.s.cfg["comparison"]["tolerance"]
        t["label"] = [price_label(a, b * ar, tol)[0] if pd.notna(b) else None for a, b, ar in zip(t["price_tl"], t["pred_unit"], t["area_m2"])]
        t["ratio"] = t["unit_tl_m2"] / t["pred_unit"]
        return t

    def filter_listings(self, f):
        if self.table is None: return pd.DataFrame()
        t = self._listing_frame()
        if f.get("budget_min") is not None: t = t[t.price_tl >= f["budget_min"]]
        if f.get("budget_max") is not None: t = t[t.price_tl <= f["budget_max"]]
        if f.get("area_min") is not None: t = t[t.area_m2 >= f["area_min"]]
        if f.get("area_max") is not None: t = t[t.area_m2 <= f["area_max"]]
        if f.get("imar"): t = t[t.imar.isin(f["imar"])]
        if f.get("classes"): t = t[t.value_class.isin(f["classes"])]
        return t

    def listings_geojson(self, f):
        t = self.filter_listings(f)
        feats = []
        for r in t.to_dict(orient="records"):
            clean = lambda v: None if (isinstance(v, float) and np.isnan(v)) else v
            props = {k: clean(r.get(k)) for k in ("record_id", "ilan_tarihi", "mahalle", "imar", "area_m2", "price_tl", "unit_tl_m2", "emsal", "gabari", "tapu", "konum_kalitesi", "pred_unit", "value_class", "label", "ratio")}
            props["imar_label"] = S.IMAR_LABELS.get(props["imar"], props["imar"]); props["tapu_label"] = S.TAPU_LABELS.get(props["tapu"], props["tapu"])
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]}, "properties": props})
        return {"type": "FeatureCollection", "features": feats}

    def recommend(self, f, n=10):
        t = self.filter_listings(f)
        if t.empty or "pred_unit" not in t: return []
        t = t[t.pred_unit.notna()].sort_values("ratio").head(n)
        return [{"record_id": r.record_id, "mahalle": r.mahalle, "imar": r.imar, "area_m2": r.area_m2, "price_tl": r.price_tl, "unit_tl_m2": r.unit_tl_m2,
                 "pred_unit_tl_m2": r.pred_unit, "diff_pct": (r.ratio - 1) * 100, "label": r.label, "latitude": r.latitude, "longitude": r.longitude,
                 "value_class": None if pd.isna(r.value_class) else int(r.value_class)} for r in t.itertuples()]

    # ---------- yükleme / yeniden eğitim ----------
    def handle_upload(self, filename, content):
        clean, rep = validate(read_upload(filename, content), self.boundary)
        token = uuid.uuid4().hex[:10]
        self.s.uploads_dir.mkdir(parents=True, exist_ok=True)
        clean = clean.drop(columns=[c for c in D.PRIVATE_COLS if c in clean.columns])   # URL / İlan No sunucuda saklanmaz
        clean.to_csv(self.s.uploads_dir / f"{token}.csv", index=False)
        rep["token"] = token; rep["can_retrain"] = bool(len(clean) > 0)
        return rep

    def start_retrain(self, token):
        path = self.s.uploads_dir / f"{token}.csv"
        if not path.exists(): raise FileNotFoundError(token)
        job = {"id": uuid.uuid4().hex[:8], "state": "running", "progress": 0.0, "message": "Başladı", "result": None, "error": None}
        self.jobs[job["id"]] = job
        threading.Thread(target=self._retrain, args=(job, token), daemon=True).start()
        return job

    def _retrain(self, job, token):
        def prog(msg, frac): job.update(message=msg, progress=round(float(frac), 3))
        try:
            with self.lock:
                new_clean = pd.read_csv(self.s.uploads_dir / f"{token}.csv")
                for c in ("imar", "tapu", "kimden"):
                    pass
                prog("Öznitelikler yerel katmanlardan hesaplanıyor", 0.02)
                existing = self.table
                start = 1 if existing is None else len(existing) + 1
                new = D.build_rows(new_clean, self.fb, f"upload:{token}", "U", start)
                merged, skipped = D.merge_tables(existing, new)
                before = None
                if self.model is not None:
                    before = {"version": self.model.version, "trained_at": self.model.meta["trained_at"], "n_train": self.model.meta["n_train"],
                              "cv": self.model.meta["metrics_best"], "model": self.model.meta["best_model"]}
                    added = merged[merged["source"] == f"upload:{token}"]
                    if len(added) >= 5:
                        try:
                            m = metrics(added["unit_tl_m2"], self.model.predict(added)); before["old_model_on_new_rows"] = {**m, "n": int(len(added))}
                        except Exception as e:  # noqa
                            before["old_model_on_new_rows"] = {"error": str(e)}
                meta = train_all(merged, self.fb.spatial_features, self.s, progress=lambda m, f: prog(m, 0.05 + 0.8 * f), note=f"upload:{token}")
                D.save_table(merged, self.s); D.export_public(merged, self.s)
                self.reload()
                grid_meta = None
                if self.boundary.has_polygon:
                    prog("Tahmin haritaları yeniden üretiliyor", 0.88)
                    grid_meta = self.grid.generate(self.model, self.fb, self.boundary.poly, lambda m, f: prog(m, 0.88 + 0.12 * f))
                job["result"] = {"before": before, "after": {"version": meta["version"], "trained_at": meta["trained_at"], "n_train": meta["n_train"],
                                                                "cv": meta["metrics_best"], "model": meta["best_model"]},
                                 "added": int(len(merged) - (0 if existing is None else len(existing))), "skipped_duplicates": skipped,
                                 "grid_regenerated": grid_meta is not None}
                job.update(state="done", progress=1.0, message="Tamamlandı")
        except Exception as e:  # noqa
            job.update(state="error", error=f"{type(e).__name__}: {e}", message="Hata", trace=traceback.format_exc())
