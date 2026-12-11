"""Build the data files the static web version (docs/) loads.

- docs/contacts.js: the researched hospital phone and fax table (src/contacts.json).
- docs/screening.js: a province-wide snapshot of Ontario Breast Screening Program
  sites. The breast screening API only answers pages on www.ontariohealth.ca, so a
  browser on another site cannot call it; this snapshot stands in for it.

The breast screening API returns only the 50 sites nearest the point it is
given. The snapshot starts from a spread of Ontario towns and then queries from
every site it finds, until no query turns up a new site.

The old snapshot is kept, and the run fails, if the crawl did not finish or
found far fewer sites than the snapshot already holds.

Run from the project root: python src/build_web_data.py (standard library only).
A scheduled GitHub Action (.github/workflows/refresh-web-data.yml) runs it daily.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OBSP_URL = "https://obspwaittimeapi.ontariohealth.ca/api/obsp"
PAGE_SIZE = 50  # the API returns the 50 sites nearest the origin, with no paging
ATTEMPTS = 4
TIMEOUT_S = 30
MAX_QUERIES = 2000
MIN_KEPT = 0.8  # a crawl that finds under 80% of the previous snapshot's sites is treated as an outage
SEEDS = [  # (lat, lng) of towns spread across Ontario
	(43.6532, -79.3832), (45.4215, -75.6972), (43.2557, -79.8711), (42.9849, -81.2453), (42.3149, -83.0364),
	(43.4516, -80.4925), (46.4917, -80.9930), (48.3809, -89.2477), (44.2312, -76.4860), (44.3894, -79.6903),
	(44.3091, -78.3197), (46.5136, -84.3358), (46.3091, -79.4608), (48.4758, -81.3305), (49.7670, -94.4894),
	(42.9745, -82.4066), (44.5690, -80.9406), (43.0896, -79.0849), (43.8971, -78.8658), (44.1628, -77.3832),
	(45.0213, -74.7303), (45.8263, -77.1167), (49.7833, -92.8333), (50.0975, -91.9213), (51.2734, -80.6438),
	(49.4155, -82.4334), (45.3269, -79.2167), (45.3435, -80.0352), (44.6082, -79.4197), (48.7639, -86.5937),
	(49.6833, -83.6667), (47.5081, -79.6828), (50.4167, -86.9333), (51.7333, -91.8167), (52.9333, -82.4167),
]
KEEP = ("id", "name", "waitTimeDays", "waitTime", "wtExcluded", "latitude", "longitude", "address", "phone1",
	"ext1", "tollFree", "hours", "accessibility", "languages", "lastUpdated")


def write_js(path: Path, var: str, data) -> None:
	text = f"window.{var} = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
	path.write_text(text, encoding="utf-8")
	print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")


def build_contacts() -> None:
	data = json.loads((ROOT / "src" / "contacts.json").read_text(encoding="utf-8"))
	write_js(DOCS / "contacts.js", "CT_CONTACTS", data)


def obsp_nearest(lat: float, lng: float) -> list[dict] | None:
	"""The breast screening sites nearest a point, or None if the API would not answer.
	It returns HTTP 500 under bursts of parallel requests, so failures back off and retry."""
	query = urllib.parse.urlencode({"originLatitude": lat, "originLongitude": lng, "start": 0,
		"itemsCount": PAGE_SIZE, "sortBy": "distance", "sortOrder": "asc", "LocationType": "PostalCode"})
	req = urllib.request.Request(f"{OBSP_URL}?{query}", headers={"User-Agent": "OntarioWaitTimesLookup", "Accept": "application/json"})
	for attempt in range(ATTEMPTS):
		try:
			with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
				rows = json.loads(r.read())
			if isinstance(rows, list):
				return rows
		except (urllib.error.URLError, OSError, ValueError):
			pass
		time.sleep(0.5 * (attempt + 1))
	return None


def previous_site_count() -> int:
	try:
		text = (DOCS / "screening.js").read_text(encoding="utf-8")
		return len(json.loads(text[text.index("{"):text.rindex("}") + 1])["sites"])
	except (OSError, ValueError, KeyError):
		return 0


def build_screening() -> None:
	found: dict[str, dict] = {}
	asked: set[tuple[float, float]] = set()
	todo = list(dict.fromkeys((round(a, 4), round(b, 4)) for a, b in SEEDS))
	failures = 0
	t0 = time.time()

	with ThreadPoolExecutor(max_workers=3) as ex:
		while todo and len(asked) < MAX_QUERIES:
			todo = todo[: MAX_QUERIES - len(asked)]
			asked.update(todo)
			nxt = []
			for rows in ex.map(lambda pt: obsp_nearest(*pt), todo):
				if rows is None:
					failures += 1
					continue
				for r in rows:
					sid = str(r.get("id"))
					if sid not in found:
						found[sid] = r
						pt = (round(float(r.get("latitude") or 0), 4), round(float(r.get("longitude") or 0), 4))
						if pt not in asked and pt != (0.0, 0.0):
							nxt.append(pt)
			todo = list(dict.fromkeys(nxt))
	complete = not todo
	if not complete or len(found) < MIN_KEPT * previous_site_count():
		raise SystemExit(f"Breast screening crawl looks degraded ({len(found)} sites, complete={complete}, "
			f"previous snapshot {previous_site_count()}); leaving the old snapshot in place.")
	sites = [{k: r.get(k) for k in KEEP} for r in sorted(found.values(), key=lambda r: str(r.get("name")))]
	print(f"breast screening: {len(sites)} sites from {len(asked)} queries ({failures} failed) "
		f"in {time.time() - t0:.0f}s, complete={complete}")
	write_js(DOCS / "screening.js", "CT_SCREENING", {
		"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
		"complete": complete,
		"sites": sites,
	})


if __name__ == "__main__":
	DOCS.mkdir(exist_ok=True)
	build_contacts()
	build_screening()
