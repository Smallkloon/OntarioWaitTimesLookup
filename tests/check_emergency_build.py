"""Offline directory refresh checks. Run python tests/check_emergency_build.py."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import build_emergency as er

with tempfile.TemporaryDirectory() as folder:
	path = Path(folder) / "emergency.js"
	old = er.OUTPUT.read_text(encoding="utf-8")
	path.write_text(old, encoding="utf-8")
	sites = json.loads(old.removeprefix(er.PREFIX).strip().removesuffix(";"))
	links = json.loads((er.ROOT / "src/emergency_links.json").read_text(encoding="utf-8"))
	rows = [(s["id"], s["name"], s["postalCode"]) for s in sites]
	with patch.object(er, "get_json", side_effect=AssertionError("Unexpected request")):
		er.refresh(path, rows, links)
		assert path.read_text(encoding="utf-8") == old
		for bad in (rows[:5], rows + rows[:1], rows + [(9999, "New", "")]):
			try:
				er.refresh(path, bad, links)
			except ValueError:
				assert path.read_text(encoding="utf-8") == old
			else:
				raise AssertionError("Bad directory accepted")

	changed = [(rows[0][0], "Moved", "M5H2N2"), *rows[1:], (9999, "New", "M5H2N2")]
	with patch.object(er, "get_json", side_effect=TimeoutError):
		try:
			er.refresh(path, changed, links)
		except TimeoutError:
			assert path.read_text(encoding="utf-8") == old
		else:
			raise AssertionError("Geocoder failure ignored")
	with patch.object(er, "get_json", return_value={"Latitude": 43.65, "Longitude": -79.38, "InOntario": True}) as get:
		er.refresh(path, changed, links)
		get.assert_called_once_with("https://or.hqontario.ca/city/postalcode/M5H2N2")
		updated = json.loads(path.read_text(encoding="utf-8").removeprefix(er.PREFIX).strip().removesuffix(";"))
		assert updated[1:-1] == sites[1:]
		assert updated[0]["address"] == "" and updated[-1]["approximate"]
		assert updated[0]["website"] == sites[0]["website"]
	print("Emergency directory checks passed")
