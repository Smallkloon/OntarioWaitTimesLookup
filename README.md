# Ontario Wait Times Lookup

Ontario wait times near a postal code for emergency departments, CT, MRI, breast screening and every surgical procedure Ontario Health reports. It is one static web page, published with GitHub Pages at https://smallkloon.github.io/OntarioWaitTimesLookup/.

Data comes from Ontario Health's public wait-time APIs, the same ones behind [www.ontariohealth.ca](https://www.ontariohealth.ca/system/reporting/wait-times).

The main figure is the 90th percentile wait time in days for imaging and surgery or hours and minutes for emergency care. Nine in ten patients waited that long or less. CT, MRI and surgery figures are monthly by priority (P2 urgent, P3 semi-urgent, P4 non-urgent) and go back to January 2022, which is all the history the API holds.

## Layout

```
docs/index.html         the whole page: markup, styles and script, no build step
docs/contacts.js        hospital phone and fax numbers, generated from src/contacts.json
docs/emergency.js       local directory of emergency reporting sites and coordinates
docs/screening.js       daily province-wide snapshot of breast screening sites
src/build_emergency.py  refreshes reporting sites and merges src/emergency_links.json
src/build_web_data.py   rebuilds docs/contacts.js and docs/screening.js (Python standard library only)
src/contacts.json       researched hospital phone and fax numbers
.github/workflows/      refresh-web-data.yml runs src/build_web_data.py every morning
tests/web/              a mock of the API and a benchmark for the page (Node)
tests/fixtures/         recorded API responses the mock serves
tests/check_snapshot_build.py   offline check of the snapshot build
```

## Using the page

**Search form.** Enter a postal code (the last one searched is remembered in the browser) and a radius in km (default 40), then choose Imaging, Surgery or Emergency.

- Imaging: CT, MRI or breast screening.
- Surgery: type into the procedure box to search the procedure list, then pick one. Choose the wait: decision to surgery (Wait 2, the default) or referral to first appointment (Wait 1).
- Priority: 2, 3 or 4 (default 4). Hover over the (?) beside it for the priority targets: the CT and MRI targets, or for surgery the selected procedure's targets for the chosen wait. Breast screening has no priorities, so the box is disabled.

**Emergency** defaults to time from registration or triage to first assessment. The other measures include treatment time for low- or high-urgency patients discharged from emergency, or the entire stay before hospital admission. Results cover all ages and show historical performance. They cannot predict current waits or confirm whether a site is open. In an emergency call 911 or go to the nearest emergency department.

The table ranks sites by the median of their last 12 monthly 90th percentiles, omitting sites without figures in that window. The chart compares each site with Ontario. CSV values use decimal hours. Only stay measures have targets.

While a search runs, a progress bar takes the Search button's place.

**Search results.** Headings highlight on hover and sort on click (click again to reverse), and column boundaries can be dragged. For CT, MRI and surgery the columns are Site, km, Latest 90th percentile wait time (days), and 12-mo median. Rows are ranked by the 12-month median, then the latest month. The Ontario provincial average is its own tinted row, placed wherever its figures rank. Sites with no figures in the last 12 months stay at the bottom in grey, whatever the sort. Breast screening shows each site's estimated wait band, nearest first within each band.

**Details.** Click a row to open its details directly underneath it, indented; click it again to close them. The best-ranked site opens automatically after each search. For CT, MRI and surgery the panel shows a graph of every month since January 2022, with the Ontario line and the provincial target for comparison (hover for exact values), and then:

- the address
- contact and fax: the main line, the imaging booking line and the CT or MRI requisition fax, plus any regional intake fax that now takes outpatient requisitions for that site (for surgery: the surgical referral fax where one is published, and the hip and knee central intake fax for hip and knee procedures), with the source pages and the date they were checked
- the share of patients scanned (or treated, or seen) within the target time, on two lines: the latest month, and the last 12 months weighted by each month's patient count
- "Recording data since", the first month the site reported a figure for this priority, with how many months it has reported since

For breast screening the panel shows the address, phone and toll-free numbers, hours, accessibility, languages and the date Ontario Health last updated that site.

**Advanced.** Click "Show advanced" (the down-pointing triangle) to see how well one month's ranking predicts later months. Each lag (1, 3, 6 and 12 months) shows the mean Spearman rho, the share of months where the leader stayed in the top 3, and the chance baseline (3/n).

**Footer and export.** The footer links to www.ontariohealth.ca and shows when Ontario Health last updated the data: the latest reporting month for CT, MRI, surgery and emergency care, or the latest site update date for breast screening. Export CSV writes the results (and the persistence table) to one file. Errors appear in an alert.

## How the page gets its data

- **CT, MRI and surgery** come live from `or.hqontario.ca`, which allows requests from any website.
- **Breast screening** comes from `docs/screening.js`, a province-wide snapshot. The breast screening API only answers pages on www.ontariohealth.ca, so a page on github.io cannot call it. The snapshot is built by querying from every known clinic until no new clinic appears (249 clinics on 2026-10-01).
- **Contacts** come from `docs/contacts.js`, generated from `src/contacts.json`.

To publish it on GitHub Pages:

1. Push this folder to a GitHub repository (the `.gitignore` leaves out the venv and scratch files).
2. In the repository, open Settings > Pages and choose "Deploy from a branch", branch `main`, folder `/docs`.
3. The site appears at `https://<user>.github.io/<repository>/`.

The workflow in `.github/workflows/refresh-web-data.yml` refreshes the breast screening snapshot every morning and commits it, which redeploys the page. Run it once by hand from the Actions tab to confirm the breast screening API answers GitHub's servers. To refresh by hand instead:

```powershell
python src\build_web_data.py
```

To preview locally, open `docs/index.html` directly, or serve the folder:

```powershell
python -m http.server 8765 --directory docs
```

To test or time the page without sending Ontario Health any traffic, serve it against a mock of the API built from `tests/fixtures` (needs Node):

```powershell
node tests/web/serve.mjs
```

Then open http://localhost:8765 and run `(0, eval)(await (await fetch("/__bench.js")).text())` in the browser console. It runs five searches and prints, for each, the time, the request count and a digest of everything shown. Two versions of the page behave the same when their digests match.

## Data notes

- **Endpoints.** CT and MRI use `/DiagnosticImaging/wtdata/EN/adult/{lat}/{lng}/{page}/{CT|MRI}/1` for the site list and `/DiagnosticImaging/wtchartdata/EN/adult/{CT|MRI}/1/{site_id}` for history. Surgery uses `/Surgical/wtsurgicaldata/...` and `/Surgical/wtsurgicalchartdata/...` with the procedure's type and modality ids and the wait (1 or 2). The procedure list comes from `/surgery/getsurgeriesbyname/surgical/EN/adult/`. Breast screening uses `https://obspwaittimeapi.ontariohealth.ca/api/obsp`.
- **The original "MRI trap".** The site list endpoint takes the modality as its second-to-last path segment. Putting `1` there makes the API answer for MRI. The list is requested per modality, so MRI-only clinics do not appear in CT results. Wait numbers come only from the per-site history endpoints.
- **Missing values.** `RI` (reported insufficient), `LV` (too few cases to report), `NV` (no cases in the period), `NS` (not performed here), blanks and missing values all become null.
- **Provincial row.** The first row of every list is a provincial total (Id -354). It is dropped from the site list; the provincial history is fetched separately and shown as the Ontario provincial average.
- **Adult imaging and surgery.** CT, MRI and surgery use the adult series. The Hospital for Sick Children (Id 4824) appears in adult lists with no adult figures, so it is excluded.
- **Short series.** Some sites (University Health Network) have only a few months of history. They are ranked on what they have, and "Recording data since" shows when they started reporting.
- **Breast screening search.** The API returns only the 50 sites nearest the point it is given and ignores paging, and it only answers pages on www.ontariohealth.ca. The page therefore searches the daily snapshot. Distances are straight-line kilometres from the postal code. Breast screening has a current estimate only, so there is no history, priority or provincial figure.
- **Contact details.** Neither API publishes hospital phone or fax numbers, and Ontario's provincial service-location open data has addresses only. `src/contacts.json` holds numbers researched on 2026-10-01 from hospital websites and requisition forms for the 193 sites that report CT, MRI or surgery; 181 have at least one number. Each number was checked against the text of its cited page: 459 were found, 27 sit on pages that could not be re-read (the page says so), and 6 that were missing from their pages were dropped. Confirm a fax number before sending patient information. Breast screening phone numbers come from the API.
- **Regional intake faxes.** Several regions now route outpatient CT and MRI requisitions through one fax. Ontario Health West's central intake (365-317-9260) covers every hospital in the region; from November 2, 2026 it returns requisitions faxed straight to a hospital, though stat requests and OCEAN e-referrals still go direct. The Central Region hub, the North East hub, the Northwest CT intake and the Eastern Ontario MRI intake are shown for the sites whose own pages point to them. Hip and knee central intake faxes are shown only for hip and knee procedures, never as a general surgical fax.
- **Persistence lags** count steps along the observed series of months.
- **Caching.** The page keeps responses in memory until it is reloaded, and remembers the last postal code and its coordinates in the browser.

## Future work

A remote MCP connector, so Claude or ChatGPT can run these searches directly. An earlier local MCP server and a desktop app were removed; both are in the git history before this change.


## Emergency data

[Ontario Health](https://www.ontariohealth.ca/system/reporting/performance/time-spent-in-emergency-departments) supplies monthly histories through `drivepublic.hqontario.ca/Report/GetWaitTimesEDData`. Each site response includes Ontario and all four measures (PIA, L, NAH, A). The page filters by straight-line distance locally, requests at most three reports concurrently and reuses cached results across measures. No ER reports are fetched before Search.

The static directory in `docs/emergency.js` uses Ontario Health reporting IDs from `GetHospitalNames` for modality 999, postal codes from `getTableDataByName`, and locations matched to [Statistics Canada's Open Database of Healthcare Facilities](https://services.arcgis.com/wjcPoefzjpzCgffS/arcgis/rest/services/Open_Database_of_Healthcare_Facilities_/FeatureServer/0). Site 4802 uses approximate postal coordinates. The directory includes historical and urgent care locations.

The daily workflow also runs `python src/build_emergency.py` on Sundays and manual runs. Two directory requests refresh site membership and names. Existing sites retain their coordinates unless their postal code changes. New and relocated sites get approximate postal coordinates, with one lookup per distinct changed code. A failed request, duplicate IDs, loss of over 10% of existing IDs or more than 15 changed codes stops publication of that directory. A successful screening update can still be published.

The hospital and current estimate links in `src/emergency_links.json` are curated separately by reporting ID. Prefer official emergency department pages. Use the hospital website when there is no dedicated page. A new site without a link generates a workflow warning. The site does not scrape wait estimates. Run `python tests/check_emergency_build.py` to test refresh behaviour offline.
