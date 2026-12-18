"""CITATION.cff ve .zenodo.json üretir. Üyeler config/project_info.json'a eklenmeden NİHAİ dosya yazılmaz (isim uydurulmaz)."""
import json
from _common import ROOT
p = json.loads((ROOT / "config/project_info.json").read_text(encoding="utf-8"))
if not p["members"]:
    print("UYARI: config/project_info.json içinde 'members' boş; CITATION.cff / .zenodo.json oluşturulmadı."); raise SystemExit(1)
names = [m["name"] for m in p["members"]]
def cff_name(n): parts = n.rsplit(" ", 1); return f'  - family-names: "{parts[-1]}"\n    given-names: "{parts[0] if len(parts) > 1 else ""}"'
cff = ("cff-version: 1.2.0\nmessage: \"Bu yazılımı kullanırsanız lütfen aşağıdaki gibi atıf yapın.\"\n"
       f"title: \"{p['title']}\"\nauthors:\n" + "\n".join(cff_name(n) for n in names) + "\n"
       "abstract: \"Silivri (İstanbul) için CBS ve makine öğrenmesi tabanlı arsa değerleme karar destek sistemi. Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab.\"\n"
       f"repository-code: \"{p['github_url']}\"\nlicense: MIT\n" + (f"doi: \"{p['zenodo_doi']}\"\n" if p["zenodo_doi"] else ""))
(ROOT / "CITATION.cff").write_text(cff, encoding="utf-8")
z = {"title": p["title"], "upload_type": "software", "creators": [{"name": n} for n in names],
     "description": f"{p['title']} – {p['study_area']}. Danışman: {p['supervisor']}. {p['university']}, {p['department']}, {p['course_code']} {p['course_name']}.",
     "keywords": ["GIS", "land valuation", "machine learning", "Silivri", "SHAP"], "contributors": [{"name": "Abujayyab, Sohaib K. M.", "type": "Supervisor"}],
     "license": "MIT", "access_right": "open"}
(ROOT / ".zenodo.json").write_text(json.dumps(z, ensure_ascii=False, indent=2), encoding="utf-8"); print("CITATION.cff ve .zenodo.json yazıldı")
