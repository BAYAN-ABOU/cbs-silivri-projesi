"""Grup üyelerini ekler:  python scripts/set_members.py "Ad Soyad:20210001" "Ad Soyad:20210002" [--github URL --hosted URL --doi 10.5281/zenodo.X]"""
import argparse, json
from _common import ROOT
ap = argparse.ArgumentParser(); ap.add_argument("members", nargs="+"); ap.add_argument("--github"); ap.add_argument("--hosted"); ap.add_argument("--doi"); a = ap.parse_args()
p = ROOT / "config/project_info.json"; d = json.loads(p.read_text(encoding="utf-8"))
if len(a.members) > 4: raise SystemExit("Grup en fazla 4 üye olabilir.")
d["members"] = [{"name": m.rsplit(":", 1)[0].strip(), "student_no": m.rsplit(":", 1)[1].strip() if ":" in m else ""} for m in a.members]
for k, v in (("github_url", a.github), ("hosted_url", a.hosted), ("zenodo_doi", a.doi)):
    if v: d[k] = v
p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8"); print(json.dumps(d["members"], ensure_ascii=False))
