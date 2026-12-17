# Meerada Live World — public camera sources catalog

Researched 2026-12-17. Every "VERIFIED" line was checked by curl from our network the same day (HTTP status + bytes). Counts are from the live responses where verified, otherwise marked "~est." (estimate from memory / public statements, not checked).

Hard rules applied: only official / open-data / published-for-reuse feeds, or commercial licensing. No Insecam-style private cameras, no default-password devices, no auth bypass. Feeds that are only the internal backend of a public map (not documented as an API) are marked **"terms unclear / map backend"** — they are public and keyless, but reuse permission is not explicit; read the site terms or e-mail the agency before shipping at scale.

Already integrated (not re-researched): Caltrans CA, TfL JamCams, DriveBC, Finland Digitraffic, Iceland Vegagerdin, Hong Kong TD, NZTA, Singapore. Already coded, waiting for keys: Windy Webcams v3, YouTube live search.

Legend — Media: **HLS** = live video (.m3u8), **still** = JPEG refreshed every N min. Access: **none** = no key, **free key** = signup, **paid**, **partner**.

---

## 1. United States

### 1.1 Big win: Castle Rock "CARS program" camera API (7 states, one schema) — VERIFIED

The 511 sites run by Castle Rock ITS (cotrip.org, 511mn.org, 511ia.org, 511in.org, kandrive.gov, 511.nebraska.gov, mass511.com, sd511.org) all expose the same keyless JSON:

`https://{xx}tg.carsprogram.org/cameras_v1/api/cameras`

Response: JSON array; each camera has `id, name, location{latitude, longitude, routeId, cityReference}, cameraOwner, active, views[] {type, url, videoPreviewUrl, imageTimestamp}`. When `type` is `WMP`, `url` is an HLS `.m3u8` (e.g. `https://publicstreamer1.cotrip.org/rtplive/225S01010CAM1RP2/playlist.m3u8`); `videoPreviewUrl` is a PNG snapshot (verified 200, 92 KB).

| State | xx | Cameras (live count) | Views | Views with video/HLS | Status |
|---|---|---|---|---|---|
| Colorado (COtrip) | co | 993 | 1,223 | 820 | VERIFIED 200 |
| Minnesota (511mn) | mn | 1,542 | 1,963 | 1,265 | VERIFIED 200 |
| Iowa (511ia) | ia | 839 | 1,238 | 677 | VERIFIED 200 |
| Indiana (511in) | in | 787 | 787 | 787 | VERIFIED 200 |
| Kansas (KanDrive) | ks | 614 | 614 | 241 | VERIFIED 200 |
| Nebraska (511) | ne | 355 | 1,106 | 0 (stills) | VERIFIED 200 |
| Massachusetts (Mass511) | ma | 311 | 313 | 287 | VERIFIED 200 |
| South Dakota (SD511) | sd | 130 | — | — | VERIFIED 200 |
| **Total** | | **~5,570** | | **~4,000 live** | |

- Other prefixes (ak, nh, or, and the other 40 states) do not resolve — no CARS deployment there.
- Note: CO HLS stream timed out from our network (snapshot worked); test HLS playback from a phone before relying on video. Streams may require a Referer.
- Terms: **terms unclear / map backend**. Colorado also has an official keyed API (`data.cotrip.org`, free key) — use that for CO if strict terms are needed.
- Work: ~2–3 h for all 8 states (one adapter, loop over prefixes).

### 1.2 Other keyless US feeds — VERIFIED

| Source | Cams | Media | Endpoint | Format | Terms | Verified |
|---|---|---|---|---|---|---|
| **Missouri MoDOT Traveler** | 1,132 | **HLS** (streamlock.net) | `https://traveler.modot.org/timconfig/feed/desktop/StreamingCams2.json` | JSON array `{location, x, y, html: m3u8}` | map backend, terms unclear | 200, 28 KB; sample HLS 200 |
| **Delaware DelDOT** | 377 | **HLS** (+RTMP, Smooth) | `https://tmc.deldot.gov/json/videocamera.json` | JSON `{videoCameras:[{id,title,lat,lon,urls{m3u8s}}]}` | published JSON, terms unclear | 200; HLS 200 |
| **Oregon TripCheck** | 1,176 | still (~5 min) | `https://tripcheck.com/Scripts/map/data/cctvinventory.js` | Esri JSON (cameraId, filename, lat/lon, route) | map backend; official TripCheck API needs free key (`apiportal.odot.state.or.us`) | 200, 65 KB |
| **Kentucky KYTC (GoKY)** | 256 | still | `https://services2.arcgis.com/CcI36Pduqd0OR4W9/arcgis/rest/services/trafficCamerasCur_Prd/FeatureServer/0/query?where=1%3D1&outFields=*&f=json` | ArcGIS FeatureServer | public ArcGIS layer | 200 (count 256) |
| **Austin TX open data** | 1,011 | still (`screenshot_address`) | `https://datahub.austintexas.gov/resource/b4k4-adkb.json` | Socrata JSON | City of Austin open data (public domain style) | 200; image 200 |
| **Maryland CHART (open data)** | 451 | **live video** (iframe player) | `https://opendata.maryland.gov/resource/hua3-qc8n.json` | Socrata JSON with `url`/`iframe` | Maryland Open Data portal | dataset 200; video page 403 from our IP (WAF) — test from device. Old `chart.maryland.gov/DataFeeds/GetCamerasJson` = 403 |
| **Seattle SDOT** | ~650 | still | `https://web.seattle.gov/Travelers/api/Map/Data?zoomId=13&type=2` → images `https://www.seattle.gov/trafficcams/images/{ImageUrl}` | JSON | map backend, terms unclear | 200; image 200 |
| Baton Rouge (data.brla.gov) | 118 | links to 511LA | `https://data.brla.gov/resource/6z6u-ts44.json` | Socrata | open data | 200 (low value — links only) |
| **US NPS webcams** | 286 | stills / some streaming | `https://developer.nps.gov/api/v1/webcams?api_key=DEMO_KEY` | JSON (`relatedParks`, `images`, `isStreaming`, `url`) | free key (DEMO_KEY works, rate-limited); NPS content mostly public domain | 200 (total 286) |
| **USGS volcano cams (HVO etc.)** | ~50–80 | still (1–10 min) | e.g. `https://volcanoes.usgs.gov/observatories/hvo/cams/KWcam/images/M.jpg` | JPEG at fixed URLs (no index API; hand-curate list) | US Gov public domain | 200, 152 KB |

### 1.3 US — free key (Iteris "511 v2" platform)

All return `400 <Error><Message>Invalid Key</Message></Error>` without a key — i.e. API is live, key is a free web-form signup. Same schema everywhere: `https://{host}/api/v2/get/cameras?key=KEY&format=json` → `[{Id, Latitude, Longitude, Roadway, Location, Url (still), VideoUrl (HLS on many), Status}]`. Limit typically 10 calls / 60 s — fetch whole list once, cache.

| Host | State | ~est. cams | Video |
|---|---|---|---|
| 511ga.org | Georgia | ~3,500 | many HLS |
| fl511.com | Florida | ~4,000 | many HLS |
| 511ny.org | New York (incl. NYC DOT) | ~2,800 | partial HLS |
| www.511pa.com | Pennsylvania | ~1,400 | partial |
| www.udottraffic.utah.gov | Utah | ~1,900 | stills (403 to bare GET) |
| az511.gov | Arizona | ~700 | partial |
| www.nvroads.com | Nevada | ~800 | partial |
| 511wi.gov | Wisconsin | ~450 (403 to bare GET) | stills |
| 511.idaho.gov | Idaho | ~350 | stills |
| 511la.org | Louisiana | ~400 | partial |
| 511.alaska.gov | Alaska | ~300 | stills |
| ctroads.org | Connecticut | ~350 | stills |
| newengland511.org | NH / VT / ME | ~600 | stills |

All VERIFIED live (400 Invalid Key) except 511ny (200 HTML), UDOT/WI (403 HTML to bare call). Terms: each portal's developer terms (generally free reuse with attribution, no resale). Work per state once the first adapter exists: ~15 min + key signup.

Other free-key US APIs:
- **WSDOT** Traveler API — ~1,600 stills. `https://www.wsdot.wa.gov/Traffic/api/HighwayCameras/HighwayCamerasREST.svc/GetCamerasAsJson?AccessCode=…` (VERIFIED 401 without code). Free AccessCode by e-mail form.
- **Ohio OHGO** — ~1,000+ stills. `https://publicapi.ohgo.com/api/v1/cameras?api-key=…` (VERIFIED 401 "API key required"). Free registration at publicapi.ohgo.com.
- **Virginia 511 / SmarterRoads** — ~1,300 (stills + HLS), free registration at smarterroads.org (old map endpoint 404).
- **Tennessee TDOT SmartWay** — ~650 HLS, `https://www.tdot.tn.gov/opendata/api/public/RoadwayCameras` (VERIFIED 401 — ApiKey header, request from TDOT).
- **North Carolina DriveNC** — old API retired 2026-05-27; new docs at `https://drivenc.gov/help/endpoint/event`, ~750 cams (not checked further).
- **Colorado** official `data.cotrip.org` (free key) — alternative to CARS backend.
- **FAA WeatherCams** — ~230 sites / ~900 cameras, mostly Alaska + mountain US; `https://weathercams.faa.gov/api/...` VERIFIED 401 — no public key program; would need FAA agreement.
- Not available / failing: NYC `webcams.nyctmc.org` (timeout, use 511ny instead); Michigan MiDrive (403); Texas TxDOT (no open API — DriveTexas/ITS sites only, scraping); Houston TranStar (HTML only).

---

## 2. Canada

| Source | Cams | Media | Endpoint | Access | Verified |
|---|---|---|---|---|---|
| **Ottawa (City)** | 432 | still | list `https://traffic.ottawa.ca/service/camera` → image `https://traffic.ottawa.ca/beta/camera?id={id}` | none; City of Ottawa open data licence | 200 / image 200 |
| **Toronto (City) open data** | 336 | still (+ N/S/E/W reference) | `https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/a3309088-5fd4-4d34-8297-77c8301840ac/resource/4a568300-c7f8-496d-b150-dff6f5dc6d4f/download/traffic-camera-list-4326.geojson` (`IMAGEURL`) | none; Open Government Licence – Toronto | 200 / image 200 |
| **Calgary (City) open data** | 219 | still | `https://data.calgary.ca/resource/k7p9-kppz.json` (`camera_url.url`) | none; Open Government Licence – Calgary | 200 / image 200 |
| Ontario 511 | ~900 | still | `https://511on.ca/api/v2/get/cameras?key=` | free key (Iteris) | 400 Invalid Key = live |
| Alberta 511 | ~400 | still | `https://511.alberta.ca/api/v2/get/cameras?key=` | free key | 400 = live |
| Nova Scotia 511 | ~80 | still | `https://511.novascotia.ca/api/v2/get/cameras?key=` | free key | 400 = live |
| New Brunswick 511 | ~80 | still | `https://511.gnb.ca/api/v2/get/cameras?key=` | free key | 400 = live |
| Yukon 511 | ~30 | still | `https://511yukon.ca/api/v2/get/cameras?key=` | free key | 400 = live |
| Québec 511 | ~600 | still | Données Québec has the dataset (search API 200); the Québec 511 map endpoint returned 403 | open data (CC-BY) | partial |
| Montréal | ~500 | still | `donnees.montreal.ca` dataset "caméras d'observation routière" (CKAN returned 403/404 to us — WAF) | open data CC-BY | not verified |
| Saskatchewan / Manitoba | ~100 each | still | Highway Hotline / Manitoba 511 (Castle Rock / Iteris backends) | unclear | not checked |

---

## 3. Europe

| Source | Cams | Media | Endpoint | Access / terms | Verified |
|---|---|---|---|---|---|
| **Spain DGT (national)** | **~1,980** | still (~5 min) | DATEX II v3 `https://nap.dgt.es/datex2/v3/dgt/DevicePublication/camaras_datex2_v36.xml` → images `https://etraffic.dgt.es/camarasEtraffic/{id}.jpg` | none; DGT National Access Point (open reuse, attribution) | 200, 97 KB XML; image 200 (earlier 502 was transient) |
| **Lithuania eismoinfo (LAKD)** | 323 | still | `https://eismoinfo.lt/eismoinfo-backend/layer-static-features?layerId=WEBCAM` → layer `VKR` (Vaizdo kameros) with points; per-camera detail via `layer-dynamic-features` | none; map backend, terms unclear | 200 (323 VKR features) |
| Madrid (city) | 357 | still | `https://datos.madrid.es/egob/catalogo/202088-0-trafico-camaras.kml` → `https://informo.madrid.es/cameras/CameraNNNNN.jpg` | open data portal; **images 403 hot-link** (need proxy/server fetch) | KML 200; image 403 |
| Sweden Trafikverket | ~2,000 (est.) | still | `POST https://api.trafikinfo.trafikverket.se/v2/data.json` objecttype `Camera` | free key (api.trafikinfo.trafikverket.se), CC0-style open data | live (400 "use POST") |
| Norway Statens vegvesen | ~900 (est.) | still | DATEX `https://datex-server-get-v3-1.atlas.vegvesen.no/datexapi/GetCCTVSiteTable/pullsnapshotdata` | free registration (basic auth), NLOD licence | 401 = live |
| Germany Autobahn API | **0** | — | `https://verkehr.autobahn.de/o/autobahn/{A}/services/webcam` | none | 200 but `{"webcam":[]}` for A1, A8 — webcams were withdrawn; **dead** |
| Austria ASFINAG | ~1,900 | still + video | webcam licensing (ASFINAG / partners) | **paid** licence | not public |
| Switzerland | — | — | no national open cams; Roundshot / Feratel commercial | paid | — |
| Netherlands (RWS/NDW) | — | — | no public cameras (privacy policy) | — | — |
| UK National Highways / Traffic England | ~1,500 | still | no open API (Traffic England site backend only) | scraping — terms unclear | 404 on guessed endpoint |
| Traffic Scotland | ~400 | still | RSS/feeds 403 to us | terms restrict | 403 |
| Ireland TII | ~70 | still | tiitraffic.ie (site only) | unclear | site 200 only |
| France, Italy, Portugal, Belgium, Poland, Czech, Croatia, Romania, Estonia, Latvia, Slovenia | — | — | no open camera API found / not reachable (Slovenia promet.si and Estonia/Latvia guesses timed out) | — | not verified |
| City open data (Paris, Berlin, Vienna, Barcelona) | — | — | none publish camera images (EU privacy practice) | — | — |

Europe reality: Spain DGT + Sweden + Norway + Lithuania + Madrid are the open ones; the rest of Europe is best covered by Windy (strong EU coverage: ski / tourist / Feratel / Roundshot cams).

---

## 4. Asia-Pacific

| Source | Cams | Media | Endpoint | Access | Verified |
|---|---|---|---|---|---|
| **NSW Live Traffic (Australia)** | 252 | still (~1 min) | `https://www.livetraffic.com/datajson/all-feeds-web.json` → features with `eventType=liveCams`, `properties.href` jpeg | keyless JSON (site backend); official `https://api.transport.nsw.gov.au/v1/live/cameras` = free key (Open Data Hub, CC-BY) | JSON 200; **image host returned 307-byte HTML to curl** — use the official API |
| QLDTraffic (Queensland) | ~200 | still | `https://api.qldtraffic.qld.gov.au/v1/webcams?apikey=` | free key by e-mail (public demo key is over quota) | 429 = live |
| Victoria, WA, SA, Tasmania | — | — | no open camera API (SA/WA/TAS probes 403/404/timeout) | — | — |
| **South Korea ITS** | ~4,000+ (est.) | **HLS live** | `https://openapi.its.go.kr:9443/cctvInfo?apiKey=…&type=ex|its&cctvType=1&minX..&getType=json` | free key (its.go.kr), Korean open data licence | timed out from our network (likely geo-filter); test from server in KR / device |
| **Taiwan TDX** | ~3,000+ (est.) | HLS / MJPEG | `https://tdx.transportdata.tw/api/basic/v2/Road/Traffic/CCTV/Freeway` (+ `/Highway`, `/City/{City}`) | free key (OAuth client credentials), Taiwan Open Gov Data licence | "Valid API Key Required" = live |
| Japan | — | — | MLIT river/road cams are web pages only | scraping, terms unclear | — |
| Thailand / Malaysia / Philippines / India | — | — | no open camera APIs found | — | — |
| **Israel** (Netivei Israel / Ayalon) | — | — | **no open feed.** Netivei Israel shows cams on its site/app only; no data.gov.il camera dataset. Only route: partnership request, or Windy / YouTube streams | partner | — |

## 5. Latin America, Middle East, Africa

No national open camera APIs found. Coverage here = **Windy** (beach / city / ski cams in Brazil, Mexico, Chile, Argentina, UAE, South Africa, Kenya safari cams) + **YouTube live** (many official city / port / beach streams) + **explore.org** (Africa wildlife). Dubai RTA, Rio COR, São Paulo CET: site-only, not open.

## 6. Aggregators / commercial

| Provider | Size | API / licensing | Cost |
|---|---|---|---|
| **Windy Webcams API v3** | largest global set (tens of thousands; claims "largest repository worldwide") | `https://api.windy.com/webcams/api/v3/webcams` header `x-windy-api-key` (VERIFIED 403 "Missing Header") | **Free**: link/embed only, image URLs valid 15 min, small images, offset ≤1,000, ads in player. **Professional: €9,990 / year** — full-size images, URL valid 24 h, offset ≤10,000, full list call, ad-free (pricing page read 2026-12-17) |
| YouTube Data API (live search) | thousands of official live streams (EarthCam, explore.org, cities, ports) | free key, 10k units/day (search = 100 units) | free |
| **explore.org** | ~220 live nature cams (YouTube-hosted) | undocumented JSON `https://omega.explore.org/api/get_cam_group_info.json?id=79` (VERIFIED 200, 224 YouTube refs) — embed via YouTube is permitted; ask explore.org for API permission | free (non-profit) |
| EarthCam | ~1,000+ premium | no public API; content licensing / partner embeds | paid, quote-based |
| SkylineWebcams | ~2,000+ (IT/ES/GR heavy) | embed by agreement only, no public API | partner |
| Webcamtaxi | ~1,000 (mostly re-embeds of YouTube) | no API | — |
| Ozolio | ~3,000 owner-hosted | embed API for camera owners; public relay by agreement | partner |
| CamStreamer | Axis-camera streaming app | no directory API — owners push to YouTube | n/a |
| Feratel / Roundshot | thousands (Alps, ski, hotels) | B2B licensing | paid |
| Live Earth (liveearth.com) | aggregates US DOT cams | B2B licensing | paid |

## 7. Nature / mountain / weather

- **NPS** (286, free DEMO_KEY works) — see 1.2.
- **USGS volcano cams** — Hawaii (HVO), Alaska (AVO), Cascades (CVO), Yellowstone: fixed JPEG URLs, public domain; hand-curated list of ~60. VERIFIED HVO image 200.
- **FAA WeatherCams** — ~900 cams (Alaska, Colorado, Hawaii mountain passes); API exists but 401, needs FAA agreement.
- **HPWREN (UCSD)** — ~100 wildfire/mountain cams, page 200; terms = research/education use, ask permission.
- **ALERTCalifornia / ALERTWildfire** — ~1,000 fire cams; terms restrict redistribution, partner only.
- **Ski resorts** — almost all via Feratel/Roundshot/Windy; use Windy.
- Finland, Iceland, DriveBC already give mountain/weather road cams.

---

## (a) Ranked "add next" — cameras per hour of work

| # | Source | New cams | Video? | Work | Access |
|---|---|---|---|---|---|
| 1 | CARS program 8 states (CO, MN, IA, IN, KS, NE, MA, SD) | ~5,570 | ~4,000 HLS | 3 h | none (terms unclear) |
| 2 | Spain DGT DATEX II | ~1,980 | still | 2 h | none, open |
| 3 | Missouri MoDOT | 1,132 | HLS | 1 h | none (terms unclear) |
| 4 | Oregon TripCheck | 1,176 | still | 1 h | none (official API w/ free key) |
| 5 | Austin TX open data | 1,011 | still | 0.5 h | none, open data |
| 6 | Iteris 511 free-key network (GA, FL, NY, PA, UT, AZ, NV, WI, ID, LA, AK, CT, NE511, ON, AB, NS, NB, YT) | ~20,000 | many HLS | 4 h + 18 key signups | free key |
| 7 | Windy Webcams (free key, already coded) | tens of thousands, global | timelapse | 0 h code (key only) | free key |
| 8 | Delaware DelDOT | 377 | HLS | 0.5 h | none |
| 9 | Ottawa + Toronto + Calgary | 987 | still | 1.5 h | none, open data |
| 10 | Maryland CHART open data | 451 | live video (iframe) | 1 h | none, open data |
| 11 | Sweden Trafikverket | ~2,000 | still | 2 h | free key |
| 12 | WSDOT + OHGO + VA SmarterRoads | ~4,000 | some HLS | 3 h | free keys |
| 13 | Korea ITS + Taiwan TDX | ~7,000 | HLS | 4 h (geo test needed) | free keys |
| 14 | Kentucky KYTC + NSW + Lithuania + NPS | ~1,100 | still | 2.5 h | none / DEMO_KEY |
| 15 | Norway vegvesen DATEX | ~900 | still | 2 h | free registration |

Next tier: Seattle (650, terms unclear), Madrid (357, needs server image proxy), QLD (free key), USGS volcano curated list, explore.org (via YouTube).

## (b) Estimated reachable totals (new, beyond the ~9k already integrated)

- **Keyless, verified today:** ~13,800 (CARS 5,570 + DGT 1,980 + MoDOT 1,132 + TripCheck 1,176 + Austin 1,011 + Ottawa/Toronto/Calgary 987 + MD 451 + DelDOT 377 + Lithuania 323 + KY 256 + NSW 252 + NPS 286). Of which ~9,000 are open-data/clearly reusable and ~5,000+ are "map backend, terms unclear".
- **With free keys:** +~35,000–40,000 (Iteris 511 ~20k, Korea+Taiwan ~7k, WSDOT/OHGO/VA ~4k, Sweden+Norway ~3k, QLD/NSW API etc.) **plus Windy free tier** (global, tens of thousands, link/embed-only, 15-min image URLs).
- **Paid:** Windy Professional €9,990/yr (full images, full list — the single biggest global lever), plus quote-based EarthCam / Feratel / Roundshot / ASFINAG / Live Earth.
- Rough grand total: ~9k existing + ~14k keyless + ~37k free-key ≈ **60k road/weather cams**, plus Windy's global tourist set.

## (c) True live VIDEO vs stills

- **Live video (HLS):** CARS states (~4,000 of 5,570 views — CO, MN, IA, IN, MA mostly video; NE stills), MoDOT (1,132 all HLS), DelDOT (377 all HLS), Maryland CHART (451 live player), Caltrans (already), Iteris 511 states (GA, FL, NY, PA, NV, AZ partially HLS via `VideoUrl`), Tennessee (~650 HLS, key), Korea ITS (HLS), Taiwan TDX (HLS/MJPEG), YouTube live, explore.org, EarthCam/Skyline (partner).
- **Stills only:** Spain DGT, Oregon, Austin, Ottawa/Toronto/Calgary, Kentucky, NSW, QLD, Lithuania, Madrid, Sweden, Norway, WSDOT, OHGO, Utah, Nebraska, NPS (mostly), USGS, Windy (still + timelapse; live player only on some).
- Caveat: some HLS hosts timed out from our network (CO publicstreamer); always test playback on a real device and expect some streams to need a Referer header or be geo-limited.
