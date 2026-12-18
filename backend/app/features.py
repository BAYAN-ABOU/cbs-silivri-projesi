"""Öznitelik üretimi: tüm uzaktan algılama ve erişilebilirlik öznitelikleri YEREL katmanlardan hesaplanır
(çalışma zamanında Google Earth Engine / Google Maps / başka dış servis çağrılmaz)."""
from __future__ import annotations
import logging
import numpy as np
import pandas as pd
from pyproj import Transformer
from .config import settings
from .rasters import RasterLayer
from .vectors import VectorLayer

log = logging.getLogger("features")
RASTER_ORDER = ["ndvi_mean", "ndbi_mean", "mndwi_mean", "ntl_mean", "elev_m", "slope_deg", "lc_mode", "builtup_pct", "ndbi_change"]
VECTOR_ORDER = ["dist_center_m", "dist_road_m", "dist_transit_m", "dist_metro_m", "dist_school_m", "dist_hospital_m",
                "dist_park_m", "dist_coast_m"]
LISTING_NUMERIC = ["area_m2", "emsal", "gabari"]
LISTING_CATEGORICAL = ["imar", "tapu"]
CAT_SPATIAL = ["lc_mode"]
# senaryo anahtarı -> öznitelik
SCENARIO_FEATURE = {"metro": "dist_metro_m", "park": "dist_park_m", "transit": "dist_transit_m"}


class FeatureBuilder:
    def __init__(self, s=None):
        self.s = s or settings()
        cfg = self.s.cfg
        self.radius = cfg["features"]["raster_buffer_m"]
        self.to_utm = Transformer.from_crs(self.s.geo_crs, self.s.proj_crs, always_xy=True)
        self.to_geo = Transformer.from_crs(self.s.proj_crs, self.s.geo_crs, always_xy=True)
        self.rasters: dict[str, RasterLayer] = {}
        self.vectors: dict[str, VectorLayer] = {}
        self.layer_status: list[dict] = []
        for spec in cfg["features"]["rasters"]:
            p = self.s.data_dir / spec["file"]
            st = {"layer": spec["name"], "file": spec["file"], "type": "raster", "available": False, "note": ""}
            if p.exists():
                try:
                    self.rasters[spec["name"]] = RasterLayer(p, spec["kind"], self.s.proj_crs)
                    st["available"] = True
                except Exception as e:  # noqa
                    st["note"] = f"okunamadı: {e}"
            else:
                st["note"] = "dosya yok"
            self.layer_status.append(st)
        for spec in cfg["features"]["vectors"]:
            p = self.s.data_dir / spec["file"]
            st = {"layer": spec["name"], "file": spec["file"], "type": "vector", "available": False, "note": ""}
            if p.exists():
                try:
                    lay = VectorLayer(p, self.s.proj_crs)
                    if len(lay):
                        self.vectors[spec["name"]] = lay
                        st["available"] = True
                    else:
                        st["note"] = "katman boş"
                except Exception as e:  # noqa
                    st["note"] = f"okunamadı: {e}"
            else:
                st["note"] = "dosya yok"
            self.layer_status.append(st)
        self._vfeat = {v["feature"]: v["name"] for v in cfg["features"]["vectors"]}
        self._rfeat = {f: r["name"] for r in cfg["features"]["rasters"] for f in r["features"]}

    @property
    def spatial_features(self) -> list[str]:
        r = [f for f in RASTER_ORDER if self._rfeat.get(f) in self.rasters]
        v = [f for f in VECTOR_ORDER if self._vfeat.get(f) in self.vectors]
        return r + v

    def to_xy(self, lon, lat):
        x, y = self.to_utm.transform(np.asarray(lon, dtype="float64"), np.asarray(lat, dtype="float64"))
        return np.asarray(x), np.asarray(y)

    def spatial_xy(self, xs, ys, extra: dict | None = None) -> pd.DataFrame:
        """xs, ys: projeksiyonlu koordinatlar. extra: {'metro': [(lon,lat),..], 'park': [...]} senaryo tesisleri."""
        xs = np.atleast_1d(np.asarray(xs, dtype="float64")); ys = np.atleast_1d(np.asarray(ys, dtype="float64"))
        out = {}
        R = self.radius
        for f in RASTER_ORDER:
            name = self._rfeat.get(f)
            if name not in self.rasters:
                continue
            lay = self.rasters[name]
            if f == "lc_mode": out[f] = lay.buffer_mode(xs, ys, R)
            elif f == "builtup_pct": out[f] = lay.class_fraction(xs, ys, R, 50) * 100.0
            else: out[f] = lay.buffer_mean(xs, ys, R)
        for f in VECTOR_ORDER:
            name = self._vfeat.get(f)
            if name in self.vectors:
                out[f] = self.vectors[name].distance(xs, ys)
        df = pd.DataFrame(out)
        for key_, pts in (extra or {}).items():
            f = SCENARIO_FEATURE.get(key_)
            if f is None or f not in df.columns or not pts:
                continue
            px, py = self.to_xy([p[0] for p in pts], [p[1] for p in pts])
            for a, b in zip(np.atleast_1d(px), np.atleast_1d(py)):
                df[f] = np.minimum(df[f].to_numpy(), np.hypot(xs - a, ys - b)).astype("float32")
        return df

    def spatial(self, lon, lat, extra=None) -> pd.DataFrame:
        x, y = self.to_xy(lon, lat)
        return self.spatial_xy(x, y, extra)
