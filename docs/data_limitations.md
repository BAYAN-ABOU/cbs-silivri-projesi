# Veri Sınırlılıkları (rapora dürüstçe yazılmalı)
Model v001, `data/private/silivri_arsa_ilanlari.xlsx` içindeki 410 satırdan doğrulamayı geçen **375 kayıtla** eğitildi (35 satır hatalı).

| Konu | Durum |
|---|---|
| Konum | 375 kaydın tamamı `Yaklaşık`; **yalnızca 31 benzersiz koordinat** (mahalle merkezi). Parsel merkezi değildir. |
| Öznitelik çeşitliliği | NDVI, mesafe vb. 31 farklı değer alır; aynı mahalledeki ilanlar aynı öznitelikleri paylaşır. |
| İmar | 276/375 `bilinmiyor`; yalnızca 3 `konut`. |
| Emsal / Gabari | 1/375 dolu (modelden otomatik düşer). |
| Tapu | 29/375 dolu. |
| Tarih aralığı | 2026-11-29 → 2026-12-15 (yaklaşık 2 hafta; PDF ~2 ay önerir). |
| Model başarımı | Mekânsal CV: baseline R² −0,10; en iyi model (LightGBM) R² 0,026, RMSE ≈ 12 831 TL/m². Yani model, medyan tahmininden neredeyse hiç iyi değil. |
| Moran's I (0,43) | Aynı koordinatta yığılmış noktalar nedeniyle **yapay olarak yüksektir**; gerçek parsel konumlarıyla yeniden hesaplanmalıdır. |
| Veri toplama yöntemi | Rapor, veri kaynağını **gerçekte kullanılan yöntemle** anlatmalıdır. PDF: ilanlar elle toplanır, otomatik çekme/bot yasaktır. Veri listesi sitenin sayfa verisinden (JSON) toplu alındıysa bu yöntem raporda gizlenmemeli ve danışmandan yazılı onay alınmalıdır. |

## Gerçek iyileştirme için gerekenler
1. Her ilan için parsel konumu (ada/parsel → TKGM Parsel Sorgu veya haritadan elle) – benzersiz koordinat sayısı kayıt sayısına yaklaşmalı.
2. İmar, emsal, gabari, tapu bilgilerinin ilan sayfasından elle tamamlanması.
3. Daha geniş tarih aralığı (≈2 ay).
Sonra: `python scripts/run_all.py` ile yeniden eğitim.
