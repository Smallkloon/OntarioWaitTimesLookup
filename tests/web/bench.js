// Served by tests/web/serve.mjs at /__bench.js; see the top of that file for how to run it.
// Runs each scenario from a cold cache and reports the time to results, the API requests made,
// and a digest of everything the search shows (table, open detail panel, lag table, CSV export).
// Two builds of the page behave the same when their digests match.
(async () => {
	const scenarios = [
		{name: "CT 5 km", kind: "imaging", imaging: "CT", radius: "5", priority: "4"},
		{name: "CT 40 km", kind: "imaging", imaging: "CT", radius: "40", priority: "4"},
		{name: "MRI 100 km P3", kind: "imaging", imaging: "MRI", radius: "100", priority: "3"},
		{name: "Knee 40 km", kind: "surgery", proc: /knee replacement/i, wait: "2", radius: "40", priority: "4"},
		{name: "Breast 40 km", kind: "imaging", imaging: "Breast screening", radius: "40", priority: "4"},
		{name: "Emergency 10 km", kind: "emergency", radius: "10"},
	];
	const $ = id => document.getElementById(id);
	const hash = s => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return (h >>> 0).toString(16); };
	const fire = (node, type) => node.dispatchEvent(new Event(type, {bubbles: true}));
	let csv = "";
	const realCreate = URL.createObjectURL;
	URL.createObjectURL = blob => { blob.text().then(t => { csv = t; }); return realCreate.call(URL, blob); };
	HTMLAnchorElement.prototype.click = function () {};  // no download prompts
	window.alert = m => { throw new Error("alert: " + m); };
	while ($("proc").disabled) await new Promise(r => setTimeout(r, 50));
	const out = [];
	for (const s of scenarios) {
		cache.clear();
		try { localStorage.clear(); } catch (e) { /* storage blocked */ }
		await fetch("/__reset");
		$("postal").value = "M5H 2N2"; fire($("postal"), "input");
		$("radius").value = s.radius;
		document.querySelector(`input[name=kind][value=${s.kind}]`).checked = true; fire(document.querySelector(`input[name=kind][value=${s.kind}]`), "change");
		if (s.imaging) { $("imaging").value = s.imaging; fire($("imaging"), "change"); }
		if (s.proc) { pick(state.procs.find(p => s.proc.test(p.name))); $("wait").value = s.wait; fire($("wait"), "change"); }
		$("priority").value = s.priority;
		await new Promise(r => setTimeout(r, 400));  // let any prefetch and the target lookup settle
		const before = (await (await fetch("/__log")).json()).length;
		const t0 = performance.now();
		await search();
		const ms = Math.round(performance.now() - t0);
		const log = (await (await fetch("/__log")).json());
		csv = ""; $("exportBtn").click(); await new Promise(r => setTimeout(r, 50));
		if (s.kind === "emergency") {
			if (!$("tree").querySelector('a[href^="https://unityhealth.to/"]') || !csv.includes("hospital_website,current_wait_url") ||
				!csv.includes("ED_wait_times.aspx") || $("resultsHint").textContent.includes("Historical") || csv.includes("\uFFFD"))
				throw new Error("Missing emergency links or unexpected label");
			const reports = log.filter(e => e.url === "/emergency");
			if (!reports.length || reports.some(e => e.concurrent > 3) || !csv.includes("latest_p90_wait_hours") ||
				!$("tree").innerText.includes("5h 36m")) throw new Error("Unexpected emergency results or concurrency");
			for (const measure of ["L", "NAH", "A"]) {
				$("measure").value = measure;
				await search();
				if (!$("tree").innerText.includes("hour target")) throw new Error("Missing target for " + measure);
			}
			if ((await (await fetch("/__log")).json()).length !== log.length) throw new Error("Measure change refetched data");
			$("measure").value = "PIA";
			await search();
		}
		const shown = [$("tree").innerText, $("lagBody").innerText, $("updated").textContent, csv].join("\n---\n");
		out.push({name: s.name, ms, requests: log.length - before, prefetched: before, peak: Math.max(0, ...log.map(e => e.concurrent)),
			rows: document.querySelectorAll("#tbody tr.row").length, digest: hash(shown)});
	}
	return out;
})()
