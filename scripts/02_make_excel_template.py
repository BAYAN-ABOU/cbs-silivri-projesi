"""Silivri ilan veri şablonunu (Excel + CSV) üretir: data/templates/ ve proje kökü. Gerçek ilan İÇERMEZ."""
import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter as L
from _common import ROOT

F = "Arial"; FIRST, LAST = 5, 504
hdr_fill = PatternFill("solid", fgColor="1F3864"); calc_fill = PatternFill("solid", fgColor="E7E6E6"); gis_fill = PatternFill("solid", fgColor="FFF2CC")
thin = Side(style="thin", color="BFBFBF"); bd = Border(left=thin, right=thin, top=thin, bottom=thin)
cols = [("İlan No", "in"), ("İlan Tarihi", "in"), ("Veri Toplama Tarihi", "in"), ("İlan URL", "in"), ("İl", "in"), ("İlçe", "in"), ("Mahalle", "in"),
        ("Ada No", "in"), ("Parsel No", "in"), ("İmar Durumu", "in"), ("Yüzölçümü (m²)", "in"), ("Fiyat (TL)", "in"), ("Birim Fiyat (TL/m²)", "f"),
        ("KAKS (Emsal)", "in"), ("Gabari", "in"), ("Tapu Durumu", "in"), ("Kimden", "in"), ("Latitude", "in"), ("Longitude", "in"),
        ("Konum Kalitesi", "in"), ("Projected X (EPSG:32635)", "gis"), ("Projected Y (EPSG:32635)", "gis"), ("Eksik Bilgi Notu", "in"), ("Mükerrer Kontrolü", "f")]
n = len(cols); wb = Workbook()
a = wb.active; a.title = "Açıklama"
rows = [("Silivri (İstanbul) Arsa İlanı Veri Şablonu – BSM419 Coğrafi Bilgi Sistemleri, Karabük Üniversitesi", True),
        ("Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab", False), ("", False),
        ("DURUM: ŞABLON – gerçek ilan kaydı içermez. En az 300 doğrulanmış kayıt tamamlanana dek veri seti 'tamamlandı' sayılmaz.", True), ("", False),
        ("Kurallar", True),
        ("1. Yalnızca Silivri ilçesi sınırları içindeki ilanlar kaydedilir; başka ilçeden veri kullanılmaz.", False),
        ("2. İlanlar elle, herkese açık sayfalardan kaydedilir. Bot/otomatik veri çekme yok; sitenin kullanım koşullarına uyulur.", False),
        ("3. Satıcı adı ve telefon numarası KAYDEDİLMEZ.", False),
        ("4. İlan No ve URL yalnızca özel rapor ekinde kalır; herkese açık GitHub/Zenodo'da yayımlanmaz (yazılım bunları kamuya açık çıktılardan çıkarır).", False),
        ("5. Bilgi yoksa hücre BOŞ bırakılır, 'Eksik Bilgi Notu'na yazılır. Değer uydurulmaz.", False),
        ("6. Fiyat ve Yüzölçümü yalnızca sayı (birim/nokta/metin eklemeyin). Tarihler gg.aa.yyyy.", False),
        ("7. Koordinat: parsel merkezi, ondalık derece (WGS84). Konum Kalitesi: Doğrulanmış / Yaklaşık / Eksik. Koordinatı olmayan satırlar modele alınmaz.", False),
        ("8. Sarı sütunlar GIS betiğiyle sonradan hesaplanır; gri sütunlar formüldür. İkisine de elle yazmayın.", False),
        ("9. Yeni ilan eklerken İlan No veya URL'si aynı olan satır 'MÜKERRER' olarak işaretlenir; mükerrerleri silin.", False),
        ("10. İmar Durumu: Konut İmarlı, Ticari, Ticari+Konut (Karma), Sanayi, Tarla, Bağ-Bahçe, Zeytinlik, İmarsız vb. (yazılım bunları sınıflara çevirir).", False)]
for i, (t, b) in enumerate(rows, 1):
    c = a.cell(i, 1, t); c.font = Font(name=F, bold=b, size=12 if i == 1 else 10); c.alignment = Alignment(wrap_text=True, vertical="top")
a.column_dimensions["A"].width = 130
v = wb.create_sheet("Veri")
v["A1"] = "Silivri satılık arsa ilanları – elle toplanan veri"; v["A1"].font = Font(name=F, bold=True, size=13)
v["A2"] = "Gri = formül · Sarı = GIS betiği doldurur · Bilgi yoksa boş bırakın"; v["A2"].font = Font(name=F, size=9, italic=True)
for j, (h, t) in enumerate(cols, 1):
    c = v.cell(4, j, h); c.font = Font(name=F, bold=True, color="FFFFFF", size=10); c.fill = hdr_fill
    c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center"); c.border = bd
v.row_dimensions[4].height = 42
for r in range(FIRST, LAST + 1):
    for j, (h, t) in enumerate(cols, 1):
        c = v.cell(r, j); c.font = Font(name=F, size=10); c.border = bd
        if t == "f": c.fill = calc_fill
        if t == "gis": c.fill = gis_fill
    v.cell(r, 5, "İstanbul"); v.cell(r, 6, "Silivri")
    v.cell(r, 13, f'=IF(AND(ISNUMBER(L{r}),ISNUMBER(K{r}),K{r}>0),L{r}/K{r},"")').number_format = "#,##0.00"
    v.cell(r, 24, f'=IF(AND(A{r}="",D{r}=""),"",IF(OR(AND(A{r}<>"",COUNTIF($A${FIRST}:$A${LAST},A{r})>1),AND(D{r}<>"",COUNTIF($D${FIRST}:$D${LAST},D{r})>1)),"MÜKERRER","Tekil"))')
    v.cell(r, 2).number_format = v.cell(r, 3).number_format = "dd.mm.yyyy"
    v.cell(r, 11).number_format = "#,##0.00"; v.cell(r, 12).number_format = "#,##0"; v.cell(r, 14).number_format = "0.00"
    v.cell(r, 18).number_format = v.cell(r, 19).number_format = "0.000000"; v.cell(r, 21).number_format = v.cell(r, 22).number_format = "#,##0.00"
rng = lambda col: f"{col}{FIRST}:{col}{LAST}"


def dv(col, kind="list", f1=None, f2=None, op=None, msg="", warn=False):
    d = DataValidation(type=kind, formula1=f1, formula2=f2, operator=op, allow_blank=True, showErrorMessage=True, errorTitle="Geçersiz değer", error=msg)
    if warn: d.errorStyle = "warning"
    d.add(rng(col)); v.add_data_validation(d)


dv("T", f1='"Doğrulanmış,Yaklaşık,Eksik"', msg="Doğrulanmış, Yaklaşık veya Eksik seçin.")
dv("J", f1='"Konut İmarlı,Ticari İmarlı,Ticari+Konut (Karma),Sanayi İmarlı,Tarla,Bağ-Bahçe,Zeytinlik,Villa İmarlı,Turizm İmarlı,İmarsız,Diğer"', msg="Listede yok; yine de devam edilebilir.", warn=True)
dv("P", f1='"Müstakil Parselli,Hisseli Tapu,Kat Mülkiyeti,Kat İrtifakı,Kooperatif Hisseli,Tapusuz / Zilliyet,Diğer"', msg="Listede yok; yine de devam edilebilir.", warn=True)
dv("Q", f1='"Sahibinden,Emlak Ofisinden,İnşaat Firmasından,Banka/Kurumdan"', msg="Listeden seçin.", warn=True)
dv("K", "decimal", "0", op="greaterThan", msg="Yüzölçümü pozitif sayı olmalı."); dv("L", "decimal", "0", op="greaterThan", msg="Fiyat pozitif sayı olmalı.")
dv("R", "decimal", "40.95", "41.35", "between", "Silivri için Latitude yaklaşık 40,95–41,35 olmalı."); dv("S", "decimal", "27.95", "28.65", "between", "Silivri için Longitude yaklaşık 27,95–28,65 olmalı.")
for j, w in enumerate([14, 13, 15, 40, 10, 10, 22, 9, 9, 22, 14, 16, 16, 12, 10, 22, 22, 12, 12, 16, 16, 16, 36, 16], 1): v.column_dimensions[L(j)].width = w
v.freeze_panes = "E5"; v.auto_filter.ref = f"A4:{L(n)}{LAST}"
k = wb.create_sheet("Kontrol"); k["A1"] = "Veri seti kontrol paneli (formüllerle otomatik)"; k["A1"].font = Font(name=F, bold=True, size=13)
V = "Veri!"
items = [("Hedef kayıt sayısı (min.)", 300),
         ("Girilen kayıt (İlan No veya URL dolu)", f'=SUMPRODUCT(--((({V}A{FIRST}:A{LAST}<>"")+({V}D{FIRST}:D{LAST}<>""))>0))'),
         ("URL'si olan kayıt", f"=COUNTA({V}D{FIRST}:D{LAST})"), ("Mükerrer işaretli satır", f'=COUNTIF({V}X{FIRST}:X{LAST},"MÜKERRER")'),
         ("Fiyatı sayısal olan", f"=COUNT({V}L{FIRST}:L{LAST})"), ("Yüzölçümü sayısal olan", f"=COUNT({V}K{FIRST}:K{LAST})"),
         ("Birim fiyatı hesaplanan", f"=COUNT({V}M{FIRST}:M{LAST})"), ("Konumu 'Doğrulanmış' olan", f'=COUNTIF({V}T{FIRST}:T{LAST},"Doğrulanmış")'),
         ("Konumu 'Yaklaşık' olan", f'=COUNTIF({V}T{FIRST}:T{LAST},"Yaklaşık")'), ("Koordinatı eksik olan (girilen kayıtlar)", "=B4-COUNT(Veri!R5:R504)"),
         ("İlerleme (hedefe göre)", "=MIN(1,B4/B3)"),
         ("Veri seti durumu", '=IF(AND(B4>=B3,B6=0,B10>=B3,B7>=B3,B8>=B3),"Hedef sayıya ulaşıldı – manuel doğrulama gerekir","TAMAMLANMADI")')]
for i, (t, f) in enumerate(items, 3):
    k.cell(i, 1, t).font = Font(name=F, size=10); c = k.cell(i, 2, f); c.font = Font(name=F, size=10, bold=True, color="0000FF" if i == 3 else "000000")
k["B13"].number_format = "0%"; k.column_dimensions["A"].width = 44; k.column_dimensions["B"].width = 55
dest = ROOT / "data" / "templates"; dest.mkdir(parents=True, exist_ok=True)
wb.save(dest / "silivri_arsa_ilan_veri_sablonu.xlsx")
with open(dest / "silivri_arsa_ilan_veri_sablonu.csv", "w", newline="", encoding="utf-8-sig") as f:
    csv.writer(f, delimiter=";").writerow([c[0] for c in cols if c[0] != "Mükerrer Kontrolü"])
print("Şablon yazıldı:", dest)
