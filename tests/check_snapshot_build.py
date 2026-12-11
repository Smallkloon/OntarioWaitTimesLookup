"""Checks src/build_web_data.py offline: the breast screening API is replaced by a recorded
response, and docs/ is never written. Run: python tests/check_snapshot_build.py"""
import importlib.util, json, sys, tempfile
from pathlib import Path
root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bwd", root / "src" / "build_web_data.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
rows = json.loads((root / "tests/fixtures/obsp-m5h2n2.json").read_text(encoding="utf-8"))
real_docs = m.DOCS
m.DOCS = Path(tempfile.mkdtemp()); m.ROOT = m.DOCS.parent
m.time.sleep = lambda s: None
calls = []
m.obsp_nearest = lambda lat, lng: (calls.append((lat, lng)), rows)[1]
m.build_screening()
out = (m.DOCS / "screening.js").read_text(encoding="utf-8")
print("healthy crawl:", len(json.loads(out[out.index("{"):out.rindex("}") + 1])["sites"]), "sites,", len(calls), "queries")
# second run against a previous snapshot of 249 sites: 50 found is under 80%, so it must refuse
m.DOCS = real_docs
try:
	m.build_screening(); print("FAIL: degraded crawl was written")
except SystemExit as e:
	print("degraded crawl refused:", str(e)[:70])
m.obsp_nearest = lambda lat, lng: None
try:
	m.build_screening(); print("FAIL")
except SystemExit as e:
	print("outage refused:", str(e)[:50])
