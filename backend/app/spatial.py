"""Global Moran's I, Moran serpme grafiği, LISA ve mekânsal çapraz doğrulama grupları."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.spatial import cKDTree


def spatial_groups(x, y, block_m, dup_radius_m):
    """Izgara blokları + birbirine dup_radius_m içindeki noktaları aynı gruba birleştirir (yakın/yinelenen parsel sızıntısını önler)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    bx = np.floor((x - x.min()) / block_m).astype(int); by = np.floor((y - y.min()) / block_m).astype(int)
    raw = bx * 100000 + by
    _, g = np.unique(raw, return_inverse=True)
    parent = np.arange(g.max() + 1)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i, j in cKDTree(np.c_[x, y]).query_pairs(dup_radius_m):
        a, b = find(g[i]), find(g[j])
        if a != b: parent[b] = a
    roots = np.array([find(a) for a in g])
    _, groups = np.unique(roots, return_inverse=True)
    return groups


def _weights(x, y, k):
    from libpysal.weights import KNN
    coords = np.c_[x, y]
    # yinelenen koordinatlar için çok küçük deterministik sapma
    rng = np.random.default_rng(0)
    coords = coords + rng.normal(0, 1e-3, coords.shape)
    w = KNN.from_array(coords, k=min(k, len(coords) - 1))
    w.transform = "r"
    return w


def run_spatial_analysis(df: pd.DataFrame, out_dir: Path, k=8, permutations=999, seed=42, boundary_gdf=None, alpha=0.05):
    """df: x, y (projeksiyonlu), unit_tl_m2 (+ record_id). Çıktılar out_dir'e yazılır, özet sözlük döner."""
    import esda
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    if len(df) < 15:
        raise ValueError("Moran's I için en az 15 nokta gerekir.")
    x, y = df["x"].to_numpy(float), df["y"].to_numpy(float)
    w = _weights(x, y, k)
    np.random.seed(seed)
    res = {"n": int(len(df)), "weights": f"KNN k={min(k, len(df) - 1)}, satır-standartlaştırılmış", "permutations": permutations, "alpha": alpha, "variables": {}}
    for name, v in (("unit_tl_m2", df["unit_tl_m2"].to_numpy(float)), ("log_unit_tl_m2", np.log(df["unit_tl_m2"].to_numpy(float)))):
        mi = esda.Moran(v, w, permutations=permutations)
        res["variables"][name] = {"I": float(mi.I), "expected_I": float(mi.EI), "z_sim": float(mi.z_sim),
                                  "p_sim": float(mi.p_sim), "z_norm": float(mi.z_norm), "p_norm": float(mi.p_norm),
                                  "significant": bool(mi.p_sim < alpha),
                                  "yorum_tr": ("Anlamlı pozitif mekânsal özilişki (benzer değerler kümeleniyor)." if mi.p_sim < alpha and mi.I > mi.EI else
                                               "Anlamlı negatif mekânsal özilişki." if mi.p_sim < alpha else "Anlamlı mekânsal özilişki saptanmadı.")}
    var = "log_unit_tl_m2"
    v = np.log(df["unit_tl_m2"].to_numpy(float))
    mi = esda.Moran(v, w, permutations=permutations)
    # Moran serpme grafiği
    z = (v - v.mean()) / v.std(); lag = np.asarray(__import__("libpysal").weights.lag_spatial(w, z))
    fig, ax = plt.subplots(figsize=(6, 5.5))
    ax.scatter(z, lag, s=18, alpha=.7, color="#1f77b4")
    b = np.polyfit(z, lag, 1); xx = np.array([z.min(), z.max()])
    ax.plot(xx, b[0] * xx + b[1], color="crimson", label=f"eğim ≈ Moran's I = {mi.I:.3f}")
    ax.axhline(0, color="gray", lw=.8); ax.axvline(0, color="gray", lw=.8)
    ax.set_xlabel("Standartlaştırılmış ln(birim fiyat)"); ax.set_ylabel("Komşuluk ortalaması (mekânsal gecikme)")
    ax.set_title(f"Moran serpme grafiği (p_sim={mi.p_sim:.4f}, n={len(df)})"); ax.legend()
    fig.tight_layout(); fig.savefig(out_dir / "moran_scatter.png", dpi=150); plt.close(fig)
    # LISA
    np.random.seed(seed)
    lm = esda.Moran_Local(v, w, permutations=permutations, seed=seed)
    labels = np.array(["Anlamsız", "HH (Yüksek-Yüksek)", "LH (Düşük-Yüksek)", "LL (Düşük-Düşük)", "HL (Yüksek-Düşük)"])
    cl = np.where(lm.p_sim < alpha, lm.q, 0)
    lisa = pd.DataFrame({"record_id": df["record_id"].values if "record_id" in df else np.arange(len(df)),
                         "x": x, "y": y, "local_I": lm.Is, "p_sim": lm.p_sim, "quadrant": lm.q, "cluster": labels[cl]})
    if "latitude" in df: lisa["latitude"] = df["latitude"].values; lisa["longitude"] = df["longitude"].values
    lisa.to_csv(out_dir / "lisa_results.csv", index=False, encoding="utf-8-sig")
    colors = {"Anlamsız": "#d9d9d9", "HH (Yüksek-Yüksek)": "#d7191c", "LH (Düşük-Yüksek)": "#abd9e9", "LL (Düşük-Düşük)": "#2c7bb6", "HL (Yüksek-Düşük)": "#fdae61"}
    fig, ax = plt.subplots(figsize=(8, 6))
    if boundary_gdf is not None:
        boundary_gdf.boundary.plot(ax=ax, color="black", lw=.8)
    for name_, c in colors.items():
        m = lisa["cluster"] == name_
        if m.any(): ax.scatter(lisa.x[m], lisa.y[m], s=26 if name_ != "Anlamsız" else 14, color=c, edgecolor="k" if name_ != "Anlamsız" else "none", linewidth=.3, label=f"{name_} ({m.sum()})")
    ax.set_aspect("equal"); ax.set_title(f"LISA küme haritası – ln(TL/m²), p<{alpha}, {permutations} permütasyon")
    ax.set_xlabel("X (EPSG:32635, m)"); ax.set_ylabel("Y (m)"); ax.legend(loc="best", fontsize=8)
    fig.tight_layout(); fig.savefig(out_dir / "lisa_map.png", dpi=150); plt.close(fig)
    res["lisa_counts"] = {n_: int((lisa["cluster"] == n_).sum()) for n_ in labels}
    res["note"] = "p değerleri koşullu permütasyon (p_sim) ile; birden çok test düzeltmesi uygulanmamıştır."
    (out_dir / "moran_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res
