"""Refresh the ER directory weekly. Keep existing locations unless the postal code changes."""
import html
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/emergency.js"
BASE = "https://pr.hqontario.ca/webservices/wsWaitTimesSP_WT.asmx/"
PREFIX = "window.CT_EMERGENCY = "


def get_json(url, body=None):
	request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "OntarioWaitTimesLookup"})
	if body is not None:
		request.add_header("Content-Type", "application/json")
		request.data = json.dumps(body).encode()
	with urllib.request.urlopen(request, timeout=30) as response:
		return json.load(response)


def directory():
	params = {"q": "", "language": "en", "modalityID": 999, "modalityTypeID": 999, "Data_Type_Id": "1"}
	names = get_json(BASE + "GetHospitalNames", params)["d"]
	# The postal directory includes non-ER sites. Join only the ER IDs returned above.
	table = json.loads(get_json(BASE + "getTableDataByName", params)["d"])
	codes = {}
	for row in table:
		match = re.search(r"displayIndividualHospitalInfo\((\d+)\)", row[0])
		if match:
			codes[int(match[1])] = row[-1]
	return [(int(r["ID"]), html.unescape(r["Name"]).strip(), codes[int(r["ID"])]) for r in names]


def locate(code):
	data = get_json("https://or.hqontario.ca/city/postalcode/" + code)
	lat, lng = float(data["Latitude"]), float(data["Longitude"])
	if not data["InOntario"] or not (41 < lat < 57 and -96 < lng < -74):
		raise ValueError(f"Invalid Ontario location for {code}")
	return {"latitude": lat, "longitude": lng, "address": "", "city": "", "approximate": True}


def refresh(path, entries, links):
	old = json.loads(path.read_text(encoding="utf-8").removeprefix(PREFIX).strip().removesuffix(";"))
	previous = {s["id"]: s for s in old}
	ids = {i for i, _, _ in entries}
	if not ids or len(ids) != len(entries) or len(ids.intersection(previous)) < 0.9 * len(previous):
		raise ValueError("Duplicate or incomplete ER directory. Keeping previous snapshot.")
	changed = set()
	for i, name, code in entries:
		if not name or i <= 0 or not re.fullmatch(r"[KLMNP][0-9][A-Z][0-9][A-Z][0-9]", code):
			raise ValueError(f"Invalid ER listing for {i}")
		if previous.get(i, {}).get("postalCode") != code:
			changed.add(code)
	if len(changed) > 15:
		raise ValueError("Unexpected number of postal code changes. Check directory before geocoding.")
	locations = {}
	for code in sorted(changed):
		if locations:
			time.sleep(2)
		locations[code] = locate(code)

	sites = []
	for i, name, code in entries:
		prior = previous.get(i, {})
		location = prior if prior.get("postalCode") == code else locations[code]
		site = {"id": i, "name": name}
		for field in ("address", "city", "latitude", "longitude"):
			site[field] = location[field]
		site["postalCode"] = code
		if location.get("approximate"):
			site["approximate"] = True
		info = links.get(str(i), {})
		for field in ("website", "live", "note"):
			if field in info:
				if field != "note" and not info[field].startswith("https://"):
					raise ValueError(f"Invalid hospital link for {i}")
				site[field] = info[field]
		if not site.get("website"):
			print(f"::warning::Hospital website needed for ER site {i}")
		sites.append(site)
	rows = [json.dumps(s, ensure_ascii=False, separators=(",", ":")) for s in sites]
	text = PREFIX + "[\n" + ",\n".join(rows) + "\n];\n"
	if text != path.read_text(encoding="utf-8"):
		temp = path.with_suffix(".tmp")
		temp.write_text(text, encoding="utf-8")
		temp.replace(path)
	print(f"{len(sites)} emergency sites, {len(locations)} postal lookups")


if __name__ == "__main__":
	links = json.loads((ROOT / "src/emergency_links.json").read_text(encoding="utf-8"))
	refresh(OUTPUT, directory(), links)
