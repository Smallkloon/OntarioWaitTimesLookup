// Serves the web version against a mock of the Ontario Health API built from tests/fixtures,
// so the page can be exercised and timed without sending Ontario Health any traffic.
//
//   node tests/web/serve.mjs [docsDir] [port] [latencyMs | live]
//
// "live" serves the page untouched, so it talks to the real API; use it sparingly.
// Otherwise index.html is served with its API base pointed at /api on this server. Every API response
// is delayed by latencyMs. GET /__log returns the API requests seen so far; /__reset clears it.
// To time the page and digest its output, run this in the page's console:
//   (0, eval)(await (await fetch("/__bench.js")).text())
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const docs = path.resolve(process.argv[2] || path.join(here, "../../docs"));
const port = Number(process.argv[3] || 8765);
const live = process.argv[4] === "live";
const latency = live ? 0 : Number(process.argv[4] || 180);
const fixture = name => JSON.parse(fs.readFileSync(path.join(here, "../fixtures", name), "utf8"));

const LIVE_BASE = "https://or.hqontario.ca";
const ED_BASE = "https://drivepublic.hqontario.ca/Report/GetWaitTimesEDData";
const PROVINCE = -354;
const lists = {
	imaging: [fixture("wtdata-ct-page1.json"), fixture("wtdata-page2.json")],
	surgery: [fixture("surgical-list-knee-wait2-page1.json"), fixture("wtdata-page2.json")],
};
const charts = {
	imaging: [fixture("wtchartdata-ct-4985.json"), fixture("wtchartdata-ct-1358-ri.json")],
	surgery: [fixture("surgical-chart-knee-wait2-3742.json")],
};
const provinceChart = { imaging: fixture("wtchartdata-ct-ontario.json"), surgery: fixture("surgical-chart-knee-wait2-ontario.json") };

// Pages 1 and 2 are fixtures. Later pages repeat page 2 with new ids, 25 km further out each time.
function listPage(kind, page) {
	if (page <= 2) return lists[kind][page - 1];
	if (page > 12) return [];
	return lists[kind][1].map((r, i) => ({ ...r, Id: 900000 + page * 100 + i, Name: `${r.Name} (page ${page})`,
		Distance: (Number(r.Distance) + 25 * (page - 2)).toFixed(2) }));
}
function chart(kind, id) {
	if (id === PROVINCE) return provinceChart[kind];
	return charts[kind][Math.abs(id) % charts[kind].length];
}
function api(url, query) {
	if (url === "/api/emergency") {
		const id = Number(query.get("org_ID"));
		return fixture("emergency-1359.json").map(r => r.Org_ID === PROVINCE ? r : {...r, Org_ID: id});
	}
	const p = url.split("/").filter(Boolean).slice(1);  // drop "api"
	const area = `${p[0]}/${p[1]}`.toLowerCase();
	if (area.startsWith("city/postalcode")) return fixture("postalcode-m5h2n2.json");
	if (area.startsWith("surgery/getsurgeriesbyname")) return fixture("procedures-adult.json");
	if (area === "diagnosticimaging/wtdata") return listPage("imaging", Number(p[6]));
	if (area === "surgical/wtsurgicaldata") return listPage("surgery", Number(p[6]));
	if (area === "diagnosticimaging/wtchartdata") return chart("imaging", Number(p[6]));
	if (area === "surgical/wtsurgicalchartdata") return chart("surgery", Number(p[7]));
	return null;
}

const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json" };
let log = [], active = 0;
http.createServer((req, res) => {
	const url = decodeURIComponent(req.url.split("?")[0]);
	const json = (code, body) => { res.writeHead(code, { "Content-Type": "application/json", "Cache-Control": "no-store" }); res.end(JSON.stringify(body)); };
	if (url === "/__log") return json(200, log);
	if (url === "/__bench.js") { res.writeHead(200, { "Content-Type": TYPES[".js"], "Cache-Control": "no-store" }); return res.end(fs.readFileSync(path.join(here, "bench.js"))); }
	if (url === "/__reset") { log = []; return json(200, []); }
	if (url.startsWith("/api/")) {
		const entry = { url: url.slice(4), start: Date.now(), concurrent: ++active };
		log.push(entry);
		const body = api(url, new URL(req.url, "http://localhost").searchParams);
		return setTimeout(() => { active--; entry.end = Date.now(); json(body ? 200 : 404, body || { error: "no mock" }); }, latency);
	}
	const file = path.join(docs, url === "/" ? "index.html" : url);
	if (!file.startsWith(docs) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end("not found"); }
	let body = fs.readFileSync(file);
	if (file.endsWith("index.html") && !live) {
		const text = body.toString("utf8");
		// Every mention of the live host is redirected, so a mock run can never reach Ontario Health.
		if (!text.includes(`const BASE = "${LIVE_BASE}"`)) { res.writeHead(500); return res.end("index.html no longer declares the live API base; update tests/web/serve.mjs"); }
		body = text.replaceAll(LIVE_BASE, "/api").replaceAll(ED_BASE, "/api/emergency");
	}
	res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream", "Cache-Control": "no-store" });
	res.end(body);
}).listen(port, () => console.log(`docs ${docs} with ${live ? "the live API" : `mock API (${latency} ms)`} on http://localhost:${port}`));
