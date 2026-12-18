"""Merkezi ayarlar. Yollar ortam değişkenleriyle değiştirilebilir (testler ve barındırma için)."""
from __future__ import annotations
import json, os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    root: Path
    cfg: dict
    data_dir: Path
    models_dir: Path
    out_dir: Path
    info_path: Path

    @property
    def layers_dir(self): return self.data_dir
    @property
    def derived_dir(self): return self.data_dir / "derived"
    @property
    def public_dir(self): return self.data_dir / "public"
    @property
    def private_dir(self): return self.data_dir / "private"
    @property
    def uploads_dir(self): return self.data_dir / "uploads"
    @property
    def boundary_path(self): return self.data_dir / self.cfg["study_area"]["boundary_file"]
    @property
    def geo_crs(self): return self.cfg["crs"]["geographic"]
    @property
    def proj_crs(self): return self.cfg["crs"]["projected"]
    @property
    def table_path(self): return self.derived_dir / "model_table.csv"

    def ensure_dirs(self):
        for d in (self.derived_dir, self.public_dir, self.private_dir, self.uploads_dir, self.models_dir, self.out_dir):
            d.mkdir(parents=True, exist_ok=True)

    def project_info(self) -> dict:
        return json.loads(self.info_path.read_text(encoding="utf-8"))


@lru_cache(maxsize=16)
def _load(cfg_path, data_dir, models_dir, out_dir, info_path) -> Settings:
    cfg = yaml.safe_load(Path(cfg_path).read_text(encoding="utf-8"))
    if os.environ.get("GRID_CELL_M"):
        cfg["grid"]["cell_m"] = float(os.environ["GRID_CELL_M"])
    return Settings(ROOT, cfg, Path(data_dir), Path(models_dir), Path(out_dir), Path(info_path))


def settings() -> Settings:
    e = os.environ.get
    return _load(e("APP_CONFIG", str(ROOT / "config" / "config.yaml")),
                 e("APP_DATA_DIR", str(ROOT / "data")),
                 e("APP_MODELS_DIR", str(ROOT / "models")),
                 e("APP_OUTPUT_DIR", str(ROOT / "outputs")),
                 e("APP_PROJECT_INFO", str(ROOT / "config" / "project_info.json")))
