# Dağıtım
Gerekli: yerel katmanlar (`data/layers`), `data/boundary`, eğitilmiş model (`models/`), `data/derived/model_table.csv`.
**Docker (Hugging Face Spaces / Render / Railway / Fly.io):** `docker build -t silivri . && docker run -p 7860:7860 silivri`
- Hugging Face Spaces: SDK=Docker, `app_port: 7860`; büyük dosyalar Git LFS ile.
- Render: `render.yaml`. 30 m ızgara ≈ 1 milyon hücre; **≥1–2 GB RAM** önerilir. Bellek azsa `GRID_CELL_M=60` veya `100`.
- İlk açılışta ızgara önbelleği (`data/derived/grid_features.npz`) oluşur; `outputs/grid/<sürüm>` kaydedilmişse yeniden hesaplanmaz.
- Barındırıcı diski kalıcı değilse yüklenen/yeniden eğitilen sürümler kaybolabilir; kalıcı disk bağlayın.
- Herkese açık yazma uçları (`/api/upload`, `/api/retrain`) için kimlik doğrulama eklemeyi değerlendirin.
