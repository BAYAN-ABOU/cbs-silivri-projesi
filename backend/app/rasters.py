"""Yerel raster katmanları: bellekte okunur, tampon (daire) ortalaması/çoğunluğu hızlıca örneklenir."""
from __future__ import annotations
import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from scipy import ndimage


def _disk(r: int) -> np.ndarray:
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return (x * x + y * y <= r * r).astype("float32")


class RasterLayer:
    def __init__(self, path, kind="continuous", target_crs="EPSG:32635"):
        target = CRS.from_user_input(target_crs)
        with rasterio.open(path) as src:
            if src.crs is not None and src.crs != target:
                rs = Resampling.nearest if kind == "categorical" else Resampling.bilinear
                with WarpedVRT(src, crs=target, resampling=rs) as vrt:
                    arr = vrt.read(1, masked=True)
                    self.transform = vrt.transform
            else:
                arr = src.read(1, masked=True)
                self.transform = src.transform
        self.kind = kind
        self.arr = np.ma.filled(arr.astype("float32"), np.nan)
        self.res = abs(self.transform.a)
        self._cache: dict = {}

    @property
    def bounds(self):
        t, (h, w) = self.transform, self.arr.shape
        return (t.c, t.f + t.e * h, t.c + t.a * w, t.f)

    def _idx(self, xs, ys):
        t = self.transform
        col = np.floor((np.asarray(xs) - t.c) / t.a).astype(int)
        row = np.floor((np.asarray(ys) - t.f) / t.e).astype(int)
        ok = (row >= 0) & (row < self.arr.shape[0]) & (col >= 0) & (col < self.arr.shape[1])
        return row, col, ok

    def _sample(self, grid, xs, ys):
        row, col, ok = self._idx(xs, ys)
        out = np.full(len(row), np.nan, dtype="float32")
        out[ok] = grid[row[ok], col[ok]]
        return out

    def value(self, xs, ys):
        return self._sample(self.arr, xs, ys)

    def _r(self, radius_m):
        return max(1, int(round(radius_m / self.res)))

    def _conv(self, a, radius_m):
        return ndimage.convolve(a.astype("float32"), _disk(self._r(radius_m)), mode="constant", cval=0.0)

    def focal_mean(self, radius_m):
        k = ("mean", radius_m)
        if k not in self._cache:
            valid = np.isfinite(self.arr)
            s = self._conv(np.where(valid, self.arr, 0), radius_m)
            n = self._conv(valid, radius_m)
            with np.errstate(invalid="ignore", divide="ignore"):
                self._cache[k] = np.where(n > 0.5, s / np.maximum(n, 1e-6), np.nan).astype("float32")
        return self._cache[k]

    def buffer_mean(self, xs, ys, radius_m):
        return self._sample(self.focal_mean(radius_m), xs, ys)

    def _class_fracs(self, radius_m):
        k = ("fracs", radius_m)
        if k not in self._cache:
            valid = np.isfinite(self.arr)
            classes = np.unique(self.arr[valid]).astype(int)
            n = self._conv(valid, radius_m)
            fr = {}
            for c in classes:
                with np.errstate(invalid="ignore", divide="ignore"):
                    fr[int(c)] = (self._conv((self.arr == c) & valid, radius_m) / np.maximum(n, 1e-6)).astype("float32")
            self._cache[k] = (fr, n)
        return self._cache[k]

    def class_fraction(self, xs, ys, radius_m, cls):
        fr, n = self._class_fracs(radius_m)
        if cls not in fr:
            out = np.zeros(len(xs), dtype="float32")
            row, col, ok = self._idx(xs, ys)
            out[~ok] = np.nan
            return out
        out = self._sample(fr[cls], xs, ys)
        return out

    def buffer_mode(self, xs, ys, radius_m):
        fr, n = self._class_fracs(radius_m)
        if not fr:
            return np.full(len(xs), np.nan, dtype="float32")
        keys = sorted(fr)
        stack = np.stack([self._sample(fr[c], xs, ys) for c in keys], axis=0)
        res = np.array(keys, dtype="float32")[np.nanargmax(np.where(np.isnan(stack), -1, stack), axis=0)]
        res[np.all(np.isnan(stack), axis=0)] = np.nan
        return res
