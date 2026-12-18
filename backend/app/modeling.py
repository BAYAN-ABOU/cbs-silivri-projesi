"""RF / XGBoost / LightGBM: iç içe mekânsal blok CV, hiperparametre ayarı, SHAP, model kaydı."""
from __future__ import annotations
import json, platform, time, itertools
from datetime import datetime, timezone
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from scipy.spatial import cKDTree
from .config import settings
from .features import LISTING_NUMERIC, LISTING_CATEGORICAL, CAT_SPATIAL
from .spatial import spatial_groups, run_spatial_analysis

MODEL_NAMES = ["RandomForest", "XGBoost", "LightGBM"]


def _estimator(name, params, seed):
    if name == "RandomForest":
        return RandomForestRegressor(random_state=seed, n_jobs=-1, **params)
    if name == "XGBoost":
        from xgboost import XGBRegressor
        return XGBRegressor(random_state=seed, n_jobs=-1, tree_method="hist", verbosity=0, **params)
    from lightgbm import LGBMRegressor
    return LGBMRegressor(random_state=seed, n_jobs=-1, verbose=-1, subsample_freq=1, **params)


SPACES = {
    "RandomForest": dict(n_estimators=[200, 400, 600], max_depth=[None, 6, 10, 16], min_samples_leaf=[1, 2, 4, 8], max_features=[0.3, 0.5, 0.8, 1.0]),
    "XGBoost": dict(n_estimators=[200, 400, 700], learning_rate=[0.02, 0.05, 0.1], max_depth=[3, 4, 6], subsample=[0.7, 0.9, 1.0],
                    colsample_bytree=[0.6, 0.8, 1.0], min_child_weight=[1, 3, 5], reg_lambda=[1, 5, 10]),
    "LightGBM": dict(n_estimators=[200, 400, 700], learning_rate=[0.02, 0.05, 0.1], num_leaves=[7, 15, 31], min_child_samples=[5, 10, 20],
                     subsample=[0.7, 0.9, 1.0], colsample_bytree=[0.6, 0.8, 1.0], reg_lambda=[0, 1, 5]),
}


def candidates(name, n_iter, seed):
    space = SPACES[name]; keys = list(space)
    rng = np.random.default_rng(seed)
    out = [{k: space[k][0] for k in keys}]   # ilk eleman: varsayılana yakın taban kombinasyon
    total = int(np.prod([len(v) for v in space.values()]))
    seen = {json.dumps(out[0], sort_keys=True, default=str)}
    while len(out) < min(n_iter, total):
        c = {k: space[k][rng.integers(len(space[k]))] for k in keys}
        s = json.dumps(c, sort_keys=True, default=str)
        if s not in seen: seen.add(s); out.append(c)
    return out


def make_pipeline(name, params, num_cols, cat_cols, seed):
    pre = ColumnTransformer([
        ("num", SimpleImputer(strategy="median", add_indicator=True), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols)],
        remainder="drop", verbose_feature_names_out=False)
    reg = TransformedTargetRegressor(regressor=_estimator(name, params, seed), func=np.log1p, inverse_func=np.expm1)
    return Pipeline([("prep", pre), ("model", reg)])


def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    return {"r2": float(r2_score(y, p)), "rmse_tl_m2": float(np.sqrt(mean_squared_error(y, p))),
            "mae_tl_m2": float(mean_absolute_error(y, p)), "r2_log": float(r2_score(np.log(y), np.log(np.maximum(p, 1)))),
            "mape_pct": float(np.mean(np.abs(y - p) / y) * 100)}


def _splits(groups, k, seed):
    k = min(k, len(np.unique(groups)))
    try:
        return GroupKFold(n_splits=k, shuffle=True, random_state=seed)
    except TypeError:
        return GroupKFold(n_splits=k)


def _cv_pred(name, params, X, y, groups, num, cat, k, seed):
    oof = np.full(len(y), np.nan)
    for tr, te in _splits(groups, k, seed).split(X, y, groups):
        m = make_pipeline(name, params, num, cat, seed).fit(X.iloc[tr], y[tr])
        oof[te] = m.predict(X.iloc[te])
    return oof


def prepare_features(df: pd.DataFrame, spatial_feats: list[str]):
    num = [c for c in LISTING_NUMERIC + spatial_feats if c in df.columns and c not in CAT_SPATIAL]
    cat = [c for c in LISTING_CATEGORICAL + [c for c in CAT_SPATIAL if c in spatial_feats] if c in df.columns]
    num = [c for c in num if df[c].notna().mean() >= 0.5 and df[c].nunique(dropna=True) > 1]
    cat = [c for c in cat if df[c].notna().any()]
    return num, cat


def frame_for_model(df, num, cat):
    X = df[num + cat].copy()
    for c in cat:
        X[c] = X[c].map(lambda v: "bilinmiyor" if pd.isna(v) else (str(int(v)) if isinstance(v, (int, float, np.floating)) else str(v)))
    return X


def _next_version(models_dir: Path) -> str:
    reg = _read_registry(models_dir)
    return f"v{len(reg['versions']) + 1:03d}"


def _read_registry(models_dir: Path):
    p = Path(models_dir) / "registry.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"current": None, "versions": []}


def _write_registry(models_dir, reg):
    (Path(models_dir) / "registry.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")


def train_all(df: pd.DataFrame, spatial_feats: list[str], s=None, progress=None, models=None, activate=True, note="") -> dict:
    """df: record_id, x, y, latitude, longitude, unit_tl_m2 + öznitelikler. Yeni sürüm klasörü oluşturur ve kaydeder."""
    s = s or settings(); cfg = s.cfg["modeling"]; seed = cfg["seed"]
    models = models or MODEL_NAMES
    prog = progress or (lambda *_: None)
    df = df.dropna(subset=["unit_tl_m2", "x", "y"]).reset_index(drop=True)
    if len(df) < s.cfg["data"]["min_rows_to_train"]:
        raise ValueError(f"Eğitim için en az {s.cfg['data']['min_rows_to_train']} geçerli kayıt gerekir; mevcut: {len(df)}.")
    version = _next_version(s.models_dir)
    vdir = Path(s.models_dir) / version; vdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    num, cat = prepare_features(df, spatial_feats)
    X = frame_for_model(df, num, cat); y = df["unit_tl_m2"].to_numpy(float)
    groups = spatial_groups(df["x"], df["y"], cfg["spatial_block_m"], cfg["duplicate_radius_m"])
    n_groups = len(np.unique(groups))
    k_out, k_in, n_iter = cfg["cv_splits"], cfg["inner_cv_splits"], cfg["n_iter"]
    cv_note = ""
    if n_groups < k_out * 2:   # çok az blok: k-means mekânsal kümelere geç
        from sklearn.cluster import KMeans
        groups = KMeans(n_clusters=max(k_out * 2, 6), n_init=5, random_state=seed).fit_predict(df[["x", "y"]])
        n_groups = len(np.unique(groups)); cv_note = f"Blok sayısı az olduğundan k-means mekânsal kümeler kullanıldı ({n_groups} küme)."
    outer = list(_splits(groups, k_out, seed).split(X, y, groups))
    # leakage denetimi: eğitim/test arası dup_radius_m'den yakın nokta olmamalı
    xy = df[["x", "y"]].to_numpy(float); min_gap = []
    for tr, te in outer:
        d, _ = cKDTree(xy[tr]).query(xy[te]); min_gap.append(float(d.min()))
    # taban: eğitim medyanı
    base_oof = np.full(len(y), np.nan)
    for tr, te in outer: base_oof[te] = np.median(y[tr])
    rows = [{"model": "Baseline (medyan)", **metrics(y, base_oof), "r2_fold_mean": float(np.mean([r2_score(y[te], base_oof[te]) for _, te in outer])), "r2_fold_sd": float(np.std([r2_score(y[te], base_oof[te]) for _, te in outer]))}]
    hp_rows, best_params, oofs, nested_params = [], {}, {"Baseline (medyan)": base_oof}, {}
    step, total_steps = 0, len(models) * 2
    for name in models:
        cands = candidates(name, n_iter, seed)
        # 1) tüm veri üzerinde mekânsal CV ile hiperparametre karşılaştırması
        prog(f"{name}: hiperparametre arama ({len(cands)} kombinasyon)", step / total_steps); best, best_rmse = None, 1e18
        for ci, p in enumerate(cands):
            oof = _cv_pred(name, p, X, y, groups, num, cat, k_out, seed); m = metrics(y, oof)
            hp_rows.append({"model": name, "candidate": ci, **m, "params": json.dumps(p, default=str)})
            if m["rmse_tl_m2"] < best_rmse: best, best_rmse = p, m["rmse_tl_m2"]
        best_params[name] = best; step += 1
        # 2) iç içe (nested) değerlendirme: her dış katlamada ayar yalnızca eğitim kısmında yapılır
        prog(f"{name}: iç içe mekânsal CV", step / total_steps)
        oof = np.full(len(y), np.nan); picks = []
        for tr, te in outer:
            Xtr, ytr, gtr = X.iloc[tr].reset_index(drop=True), y[tr], groups[tr]
            bp, br = cands[0], 1e18
            for p in cands:
                o = _cv_pred(name, p, Xtr, ytr, gtr, num, cat, k_in, seed)
                r = float(np.sqrt(mean_squared_error(ytr, o)))
                if r < br: bp, br = p, r
            picks.append(bp)
            oof[te] = make_pipeline(name, bp, num, cat, seed).fit(Xtr, ytr).predict(X.iloc[te])
        oofs[name] = oof; nested_params[name] = picks
        fr2 = [r2_score(y[te], oof[te]) for _, te in outer]
        rows.append({"model": name, **metrics(y, oof), "r2_fold_mean": float(np.mean(fr2)), "r2_fold_sd": float(np.std(fr2))})
        step += 1
    comp = pd.DataFrame(rows)
    ml = comp[comp.model.isin(models)].sort_values(["rmse_tl_m2", "r2"], ascending=[True, False])
    best_name = ml.iloc[0]["model"]
    prog("En iyi model tüm veriyle eğitiliyor", 0.92)
    final = make_pipeline(best_name, best_params[best_name], num, cat, seed).fit(X, y)
    joblib.dump(final, vdir / "model.joblib")
    comp.to_csv(vdir / "model_comparison.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(hp_rows).to_csv(vdir / "hyperparameter_results.csv", index=False, encoding="utf-8-sig")
    oof_df = pd.DataFrame({"record_id": df["record_id"], "unit_tl_m2": y, **{f"oof_{k.split(' ')[0]}": v for k, v in oofs.items()}})
    oof_df["oof_best"] = oofs[best_name]; oof_df.to_csv(vdir / "oof_predictions.csv", index=False)
    rel = y / np.maximum(oofs[best_name], 1e-6)
    ref = {"area_m2": float(np.nanmedian(df["area_m2"])) if "area_m2" in df else None,
           "emsal": float(np.nanmedian(df["emsal"])) if df.get("emsal") is not None and df["emsal"].notna().any() else None,
           "gabari": float(np.nanmedian(df["gabari"])) if df.get("gabari") is not None and df["gabari"].notna().any() else None,
           "imar": (str(df.loc[df["imar"] != "bilinmiyor", "imar"].mode().iloc[0]) if (df["imar"].notna() & (df["imar"] != "bilinmiyor")).any() else None),
           "tapu": str(df["tapu"].mode().iloc[0]) if "tapu" in df and df["tapu"].notna().any() else None}
    ranges = {c: [float(df[c].quantile(.01)), float(df[c].quantile(.99))] for c in num}
    pd.DataFrame({"x": df.x, "y": df.y, "latitude": df.latitude, "longitude": df.longitude}).to_csv(vdir / "train_points.csv", index=False)
    feat_cfg = {"numeric": num, "categorical": cat, "spatial_features": spatial_feats, "reference_parcel": ref,
                "feature_ranges_p1_p99": ranges, "target": "unit_tl_m2", "target_transform": "log1p",
                "categories": {c: sorted(X[c].unique().tolist()) for c in cat}}
    (vdir / "feature_config.json").write_text(json.dumps(feat_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    _plots(vdir, y, oofs, best_name, comp, pd.DataFrame(hp_rows), final, X, models)
    prog("Moran's I / LISA", 0.97)
    spatial_res = None
    try:
        import geopandas as gpd
        bg = gpd.read_file(s.boundary_path).to_crs(s.proj_crs) if s.boundary_path.exists() else None
        spatial_res = run_spatial_analysis(df, vdir / "spatial", k=cfg["moran_k"], permutations=cfg["moran_permutations"], seed=seed, boundary_gdf=bg)
    except Exception as e:  # noqa
        spatial_res = {"error": str(e)}
    import sklearn, xgboost, lightgbm
    best_row = comp[comp.model == best_name].iloc[0].to_dict()
    meta = {"version": version, "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "best_model": best_name,
            "best_params": best_params[best_name], "n_train": int(len(df)), "n_spatial_groups": int(n_groups), "cv_note": cv_note,
            "cv": {"scheme": f"iç içe mekânsal blok CV (dış {len(outer)} kat, iç {k_in} kat), blok={cfg['spatial_block_m']} m, yakınlık birleştirme={cfg['duplicate_radius_m']} m",
                   "min_train_test_distance_m": min(min_gap), "n_iter_per_model": n_iter},
            "metrics_best": {k: best_row[k] for k in ("r2", "rmse_tl_m2", "mae_tl_m2", "r2_log", "mape_pct", "r2_fold_mean", "r2_fold_sd")},
            "metrics_all": comp.to_dict(orient="records"),
            "residual_ratio_q10_q90": [float(np.quantile(rel, .10)), float(np.quantile(rel, .90))],
            "n_features": len(num) + len(cat), "features": num + cat, "target_range": [float(y.min()), float(y.max())],
            "software": {"python": platform.python_version(), "sklearn": sklearn.__version__, "xgboost": xgboost.__version__, "lightgbm": lightgbm.__version__},
            "train_seconds": round(time.time() - t0, 1), "note": note, "moran": spatial_res and spatial_res.get("variables", {}).get("log_unit_tl_m2")}
    (vdir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    reg = _read_registry(s.models_dir)
    reg["versions"].append({"version": version, "trained_at": meta["trained_at"], "best_model": best_name, "n_train": meta["n_train"],
                            "r2": meta["metrics_best"]["r2"], "rmse_tl_m2": meta["metrics_best"]["rmse_tl_m2"], "note": note})
    if activate or reg["current"] is None: reg["current"] = version
    _write_registry(s.models_dir, reg)
    prog("Tamamlandı", 1.0)
    return meta


def _plots(vdir, y, oofs, best, comp, hp, final, X, models):
    fig, axes = plt.subplots(1, len(models), figsize=(5 * len(models), 4.6), squeeze=False)
    for ax, n in zip(axes[0], models):
        o = oofs[n]; ax.scatter(y, o, s=14, alpha=.6); lim = [0, max(y.max(), np.nanmax(o)) * 1.05]
        ax.plot(lim, lim, "r--", lw=1); m = metrics(y, o)
        ax.set_title(f"{n}\nR²={m['r2']:.3f}  RMSE={m['rmse_tl_m2']:,.0f} TL/m²", fontsize=10); ax.set_xlabel("Gerçek (TL/m²)"); ax.set_ylabel("Tahmin (TL/m²) – CV dışı")
    fig.tight_layout(); fig.savefig(vdir / "actual_vs_predicted.png", dpi=150); plt.close(fig)
    o = oofs[best]; res = y - o
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4))
    ax[0].scatter(o, res, s=14, alpha=.6); ax[0].axhline(0, color="r", lw=1); ax[0].set_xlabel("Tahmin (TL/m²)"); ax[0].set_ylabel("Artık (gerçek−tahmin)"); ax[0].set_title(f"Artık – tahmin ({best})")
    ax[1].hist(res, bins=30, color="#4c78a8"); ax[1].set_title("Artık dağılımı"); ax[1].set_xlabel("TL/m²")
    from scipy import stats
    stats.probplot(res, dist="norm", plot=ax[2]); ax[2].set_title("Q-Q grafiği")
    fig.tight_layout(); fig.savefig(vdir / "residuals.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for i, n in enumerate(models):
        h = hp[hp.model == n]; ax.scatter(np.full(len(h), i) + np.random.default_rng(0).uniform(-.12, .12, len(h)), h.rmse_tl_m2, alpha=.7, label=n)
    ax.set_xticks(range(len(models))); ax.set_xticklabels(models); ax.set_ylabel("Mekânsal CV RMSE (TL/m²)"); ax.set_title("Hiperparametre kombinasyonları karşılaştırması")
    fig.tight_layout(); fig.savefig(vdir / "hyperparameter_comparison.png", dpi=150); plt.close(fig)
    # özellik önemi + SHAP (en iyi model, log-hedef uzayında)
    prep, reg = final.named_steps["prep"], final.named_steps["model"].regressor_
    names = list(prep.get_feature_names_out()); Xt = prep.transform(X)
    imp = pd.Series(getattr(reg, "feature_importances_"), index=names).sort_values(ascending=False)
    imp.to_csv(vdir / "feature_importance.csv", header=["importance"])
    top = imp.head(20)[::-1]
    fig, ax = plt.subplots(figsize=(7, 6)); ax.barh(top.index, top.values, color="#2a9d8f"); ax.set_title(f"Öznitelik önemi – {best} (modelin yerleşik önemi)")
    fig.tight_layout(); fig.savefig(vdir / "feature_importance.png", dpi=150); plt.close(fig)
    try:
        import shap
        ex = shap.TreeExplainer(reg); sv = ex.shap_values(Xt)
        pd.DataFrame({"feature": names, "mean_abs_shap": np.abs(sv).mean(0)}).sort_values("mean_abs_shap", ascending=False).to_csv(vdir / "shap_importance.csv", index=False)
        plt.figure(); shap.summary_plot(sv, Xt, feature_names=names, show=False, max_display=15); plt.title("SHAP özeti (ln birim fiyat uzayında)")
        plt.tight_layout(); plt.savefig(vdir / "shap_summary.png", dpi=150, bbox_inches="tight"); plt.close()
        plt.figure(); shap.summary_plot(sv, Xt, feature_names=names, plot_type="bar", show=False, max_display=15)
        plt.tight_layout(); plt.savefig(vdir / "shap_bar.png", dpi=150, bbox_inches="tight"); plt.close()
    except Exception as e:  # noqa
        (vdir / "shap_error.txt").write_text(str(e))


class LoadedModel:
    def __init__(self, vdir: Path):
        self.dir = Path(vdir)
        self.pipeline = joblib.load(self.dir / "model.joblib")
        self.meta = json.loads((self.dir / "metadata.json").read_text(encoding="utf-8"))
        self.cfg = json.loads((self.dir / "feature_config.json").read_text(encoding="utf-8"))
        tp = pd.read_csv(self.dir / "train_points.csv")
        self.tree = cKDTree(tp[["x", "y"]].to_numpy())

    @property
    def version(self): return self.meta["version"]

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        X = frame_for_model(df.reindex(columns=self.cfg["numeric"] + self.cfg["categorical"]), self.cfg["numeric"], self.cfg["categorical"])
        return self.pipeline.predict(X)

    def coverage(self, df: pd.DataFrame, x, y, s=None):
        s = s or settings(); cm = s.cfg["modeling"]
        d, _ = self.tree.query(np.c_[x, y]); out = np.zeros(len(df), dtype=int)
        for c, (lo, hi) in self.cfg["feature_ranges_p1_p99"].items():
            if c in df and c in ("area_m2", "emsal", "gabari"): continue
            v = df[c].to_numpy(float); pad = 0.25 * (hi - lo)
            out += ((v < lo - pad) | (v > hi + pad)).astype(int)
        miss = df.reindex(columns=[c for c in self.cfg["spatial_features"] if c != "lc_mode"]).isna().sum(axis=1).to_numpy()
        reliable = (d <= cm["coverage_radius_m"]) & (out <= cm["max_out_of_range_features"]) & (miss == 0)
        return reliable, d, out, miss


def list_versions(s=None):
    return _read_registry((s or settings()).models_dir)


def load_current(s=None, version=None):
    s = s or settings(); reg = _read_registry(s.models_dir)
    v = version or reg["current"]
    return LoadedModel(Path(s.models_dir) / v) if v else None


def set_current(version, s=None):
    s = s or settings(); reg = _read_registry(s.models_dir)
    if version not in [v["version"] for v in reg["versions"]]: raise KeyError(version)
    reg["current"] = version; _write_registry(s.models_dir, reg)
