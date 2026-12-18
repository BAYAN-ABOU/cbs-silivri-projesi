"""Kök dizindeki data_dictionary.md dosyasını yapılandırmadan üretir (veri gerekmeden)."""
import pandas as pd
from _common import ROOT
from app.config import settings
from app.dataset import BASE_COLS, data_dictionary_md
from app.features import RASTER_ORDER, VECTOR_ORDER
s = settings()
cols = BASE_COLS + [f for f in RASTER_ORDER + VECTOR_ORDER]
(ROOT / "data_dictionary.md").write_text(data_dictionary_md(pd.DataFrame(columns=cols), s), encoding="utf-8"); print("data_dictionary.md yazıldı")
