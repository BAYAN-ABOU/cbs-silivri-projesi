"""Yerel vektör katmanları: en yakın nesneye uzaklık (projeksiyonlu metre)."""
from __future__ import annotations
import geopandas as gpd
import numpy as np
import shapely
from shapely import STRtree


class VectorLayer:
    def __init__(self, path, target_crs="EPSG:32635"):
        gdf = gpd.read_file(path)
        gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
        if len(gdf):
            if gdf.crs is None:
                raise ValueError(f"{path}: CRS tanımsız")
            gdf = gdf.to_crs(target_crs)
        self.geoms = np.asarray(gdf.geometry.values)
        self.tree = STRtree(self.geoms) if len(self.geoms) else None

    def __len__(self):
        return len(self.geoms)

    def distance(self, xs, ys, chunk=100_000):
        xs, ys = np.asarray(xs, dtype="float64"), np.asarray(ys, dtype="float64")
        out = np.full(len(xs), np.nan, dtype="float32")
        if self.tree is None:
            return out
        for s in range(0, len(xs), chunk):
            pts = shapely.points(xs[s:s + chunk], ys[s:s + chunk])
            idx, d = self.tree.query_nearest(pts, return_distance=True, all_matches=False)
            out[s + idx[0]] = d
        return out
