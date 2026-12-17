# Live street cameras for CV street-activity analytics

Researched 2026-12-17. Goal: count pedestrians, cars, buses, motorcycles, bicycles and e-scooters.
Status key:
- **GREEN**: open data, or a licence that allows reuse.
- **YELLOW**: public stream URL that needs no token, but the terms are unclear.
- **RED**: embed-only (YouTube / SkylineWebcams / EarthCam), forbidden, or reachable only through auth or a session.

Live checks were run with curl from this PC (Israel). "Verified" means the HLS returned `#EXTM3U` with an advancing `MEDIA-SEQUENCE`, or a JPEG returned a fresh `Last-Modified`. No credentials, tokens, paywalls or private cameras were used.

---

## PART A: Bucharest, Romania

**Bottom line:** I found no GREEN or YELLOW machine-readable stream for any Bucharest street or square. Every public live view of Unirii, Victoriei, Obor, Old Town and Parliament is a YouTube live embed, some wrapped by aggregators. The city's traffic system (PMB "Centrul de Management al Traficului" / BTMS, ~85+ detection cameras) is internal: there is no public feed or open-data endpoint. CNAIR is only now installing ITS cameras on the A1/A2/A3 (Elektra contract, 2023–) and publishes no public webcam page. Poliția Rutieră does not publish cameras either.

| # | Location | Provider / page | Direct stream? | View | Status |
|---|---|---|---|---|---|
| A1 | Piața Unirii (Bucur fountain / Bd. Unirii, National Library) | SkylineWebcams https://www.skylinewebcams.com/en/webcam/romania/muntenia/bucharest/unirii-square.html | No. YouTube embed `youtube.com/embed/4eVi8X0FJRU`. Same ID is re-embedded by BalticLiveCam https://balticlivecam.com/cameras/romania/bucharest/unirii-square/ | Large square plus a 6-lane boulevard: cars and buses, few pedestrians | RED |
| A2 | Piața Unirii, musical fountains | Jurnalul.ro https://jurnalul.ro/webcam/piata-unirii-fantani-muzicale-536.html | No. YouTube embed `JbDs24AgrJs`. The `/pictures/cam/536.jpg` thumbnail is static (Last-Modified 2020) | Square | RED |
| A3 | Piața Victoriei (Calea Victoriei / Bd. Aviatorilor) | SkylineWebcams https://www.skylinewebcams.com/en/webcam/romania/muntenia/bucharest/piata-victoriei.html | No. YouTube embed `BHuBE_NmLM8` | Major roundabout with heavy cars and buses | RED |
| A4 | Piața Obor | SkylineWebcams https://www.skylinewebcams.com/en/webcam/romania/muntenia/bucharest/obor-square.html | No. YouTube embed `mrkFPymkXXM` | Intersection plus market: mixed scene | RED |
| A5 | Bd. Unirii (second Skyline page) | https://www.skylinewebcams.com/en/webcam/romania/muntenia/bucharest/bulevardul-unirii.html | Player marked "off" (offline) | Boulevard | RED / offline |
| A6 | Palace of the Parliament | https://www.skylinewebcams.com/en/webcam/romania/muntenia/bucharest/parliament-palace.html | Offline ("player off") | Landmark, distant | RED / offline |
| A7 | Old Town (Lipscani) | Skyline https://www.skylinewebcams.com/en/webcam/romania/muntenia/bucharest/old-historic-centre.html and earthTV https://prod.earthtv.com/en/webcam/bucharest-old-town | Skyline offline. earthTV is a licensed commercial player with no public stream URL | Pedestrian streets | RED |
| A8 | Windy listings ("Piața Unirii – Bd. Unirii", "ASE – Piața Romană – Bd. Magheru", Gara de Nord) | https://www.windy.com/webcams/1793902097, …/1793909045, …/1231539044 | Windy serves signed image URLs. The API (api.windy.com/webcams) needs a registered key, which I did not create. Images are 1 frame per 5–15 min, so useless for counting | Mixed | RED (for analytics) |
| A9 | Gara de Nord | CFR live departures-board feed (Romania Insider article) | Board only, not a street view | n/a | n/a |

Other pages I checked are aggregators re-embedding the same YouTube IDs: liveworldwebcams, mylivestreams, camscape, webcamera24, openwebcamdb, vadernu/easeweather. Universitate, Calea Victoriei (other than Victoriei), Herăstrău and the major boulevards have no public live camera I could find.

**Options for Bucharest:**
1. Ask PMB / Administrația Străzilor for a data-sharing agreement for BTMS intersection video.
2. Put a camera on a partner's balcony or hotel window over Unirii, Universitate or Romană (GDPR: count-only, on-device, no storage).
3. License a feed directly from the SkylineWebcams camera owner. Skyline's own terms forbid re-streaming.

---

## PART B: World busy streets and squares

### B1. Machine-readable, verified live

| Location | Provider | Openable stream URL | Res. | View / typical load | Terms | Status |
|---|---|---|---|---|---|---|
| **Las Vegas Strip: Flamingo Rd & Las Vegas Blvd** | NDOT / RTC FAST via NV Roads https://www.nvroads.com | `https://d1wse3.its.nv.gov:443/vegasxcd03/c250fce9-1e47-479e-99eb-a28ba37fe962_lvflirxcd03_public.stream/playlist.m3u8` | 360x240 H.264, continuous video. Verified: EXTM3U, 10 s segments, MEDIA-SEQUENCE advancing | Strip intersection: dozens of cars, taxis, Deuce buses, many pedestrians on bridges and sidewalks at night | Public "traveler information" service. No explicit reuse licence found; the URL has `_public.stream` and needs no token | YELLOW |
| Las Vegas Blvd & Caesars Dr | NV Roads | `https://d1wse2.its.nv.gov:443/vegasxcd02/164d50b6-4c0c-44ca-bb80-8dae3666f214_lvflirxcd03_public.stream/playlist.m3u8` | 360x240 (verified) | Strip mid-block: heavy pedestrians plus traffic | as above | YELLOW |
| Tropicana Ave & Las Vegas Blvd (Arena) | NV Roads | `https://d1wse3.its.nv.gov:443/vegasxcd03/198fc527-1255-4c29-a318-7e111677d239_lvflirxcd03_public.stream/playlist.m3u8` | ~360x240 | Big Strip intersection | as above | YELLOW |
| Sahara Ave & Las Vegas Blvd | NV Roads | `https://d1wse2.its.nv.gov:443/vegasxcd02/a2a31b07-28af-43f5-a303-5c352b234062_lvflirxcd03_public.stream/playlist.m3u8` | ~360x240 | North Strip intersection | as above | YELLOW |
| Charleston Blvd & Fremont St (Downtown LV) | NV Roads | `https://d1wse2.its.nv.gov:443/vegasxcd02/4af1c23c-788a-46f2-b70b-31b713ba6281_lvflirxcd03_public.stream/playlist.m3u8` | ~360x240 | Urban intersection | as above | YELLOW |
| Charleston Blvd & Rancho Dr (LV) | NV Roads | `https://d1wse4.its.nv.gov:443/vegasxcd04/f0e42ab9-1282-4d78-b193-9ebf01b072b7_lvflirxcd06_public.stream/playlist.m3u8` | **960x540** | Arterial intersection: cars and buses, few pedestrians | as above | YELLOW |
| Pyramid Way @ N. McCarran (Reno/Sparks) | NV Roads | `https://d2wse1.its.nv.gov:443/renoxcd01/9af52b68-391f-42de-8cd6-781b6d221362_hspflirxcd01_public.stream/playlist.m3u8` | 960x540 | Suburban arterial | as above | YELLOW |
| Hong Kong: Hennessy Rd near Arsenal St (Wan Chai) | HK Transport Dept, DATA.GOV.HK | `https://tdcctv.data.one.gov.hk/H201F.JPG` | 320x240 JPEG, refreshes ~every 1–2 min (verified fresh Last-Modified) | Dense: trams, double-decker buses, taxis, minibuses, pedestrians | DATA.GOV.HK terms allow free reuse with attribution | GREEN |
| Hong Kong: Yee Wo St near Hennessy Rd (Causeway Bay) | same | `https://tdcctv.data.one.gov.hk/H203F.JPG` | 320x240 | Causeway Bay: among the busiest pedestrian and tram corridors in the world | same | GREEN |
| Hong Kong: Nathan Rd near Lai Chi Kok Rd (Mong Kok) | same | `https://tdcctv.data.one.gov.hk/K205F.JPG` | 320x240 | Nathan Rd buses and taxis | same | GREEN |
| Hong Kong: Queen's Rd Central near Ice House St | same | `https://tdcctv.data.one.gov.hk/H108F.JPG` | 320x240 | Central business district | same | GREEN |
| Hong Kong: full list (~1,000 cams) | same | `https://static.data.gov.hk/td/traffic-snapshot-images/code/Traffic_Camera_Locations_En.xml` | n/a | n/a | n/a | GREEN |
| Singapore (LTA) | data.gov.sg | `https://api.data.gov.sg/v1/transport/traffic-images` (JSON returns JPEG URLs) | **1920x1080**, ~1 min refresh | Expressways only, and only 8 cameras returned today. No pedestrians | Singapore Open Data Licence | GREEN, but wrong scene |
| London: Piccadilly / Oxford Circus (baseline) | TfL JamCams | `https://s3-eu-west-1.amazonaws.com/jamcams.tfl.gov.uk/<id>.mp4` | 352x288, ~10 s clip every few min | Busy mixed | TfL open data | GREEN (known fallback) |
| California (baseline) | Caltrans HLS | per district | various | Mostly freeways | public | GREEN (known fallback) |

### B2. Open data, but I could not reach it from here or it needs registration

| Location | Provider | Notes | Status |
|---|---|---|---|
| Madrid: Gran Vía/Callao (01314), Gran Vía–Alcalá (01317), Cibeles (01302), Plaza de España (09301), Atocha (01304/01305), Neptuno (01303) | Ayuntamiento de Madrid "Tráfico. Cámaras" (datos.madrid.es KML `https://datos.madrid.es/egob/catalogo/202088-0-trafico-camaras.kml`, 357 cams) | Image pattern `https://informo.madrid.es/cameras/Camara<NNNNN>.jpg`. The KML downloads fine, but the images returned **403** from this host (a WAF or geo block, which I did not try to bypass). Refresh ~5–10 min, so too slow for counting | GREEN licence, impractical |
| Times Square / Manhattan | NYC DOT `webcams.nyctmc.org` (JPEG ~352x240, ~1–2 s refresh) | Connection timed out from Israel (likely geo/IP-filtered). Try from a US host | GREEN-ish (NYC public), not verified |
| Taipei / New Taipei (scooter-heavy) | Taipei City Traffic Engineering Office CCTV | Needs a formal application plus a signed value-added-use agreement (data.gov.tw/dataset/131753). New Taipei open data lists camera locations only, with no stream URLs | GREEN after agreement |
| Seoul (Gangnam, Gwanghwamun) | Seoul TOPIS / national ITS (its.go.kr) | Streams are documented via an Open API that needs a registered key. Licence is KOGL (attribution, possibly non-commercial) | GREEN/YELLOW after key |
| Ho Chi Minh City (motorbikes) | giaothong.hochiminhcity.gov.vn | Snapshot handler `http://giaothong.hochiminhcity.gov.vn:8007/Render/CameraHandler.ashx?id=<CamId>`. The camera-list AJAX returned "User is not authenticated", so I stopped there | RED (as reachable) |
| Austin, TX | City open data (traffic cameras dataset; stills ~1/min) | Not checked in depth. Downtown streets, moderate pedestrians | GREEN, low priority |

### B3. Famous busy scenes: embed-only (RED for automated analysis)

These need YouTube / EarthCam / SkylineWebcams players. Pulling them with yt-dlp, or re-streaming them, violates YouTube's or the provider's terms.

| Location | Provider(s) | View | Status |
|---|---|---|---|
| Shibuya Scramble Crossing, Tokyo | YouTube (ANN/TV Asahi, Shibuya Crossing live channels) | Best pedestrian density in the world plus cars and buses | RED |
| Times Square, NYC | EarthCam | Plaza plus 7th Ave/Broadway traffic | RED |
| Abbey Road crossing, London | EarthCam (abbeyroad.com) | Zebra crossing: pedestrians plus cars and buses | RED |
| Piccadilly Circus / Oxford Circus | EarthCam / YouTube; TfL JamCams (GREEN, see above) | Mixed | RED (EarthCam) |
| Temple Bar, Dublin | EarthCam / webcamtaxi | Pedestrian street | RED |
| Dam Square, Amsterdam | YouTube / webcamtaxi / SkylineWebcams | Pedestrians, trams, bikes | RED |
| Prague Old Town Square / Wenceslas Sq. | SkylineWebcams / YouTube | Pedestrians | RED |
| Bourbon Street, New Orleans | EarthCam / YouTube | Pedestrians (night) | RED |
| Las Vegas Strip (tourist cams) | EarthCam | Use NV Roads HLS (YELLOW) instead | RED |
| Kyiv Maidan Nezalezhnosti | YouTube | Square plus Khreshchatyk traffic | RED |
| Istanbul (Taksim, Galata, Eminönü) | SkylineWebcams / YouTube. İBB traffic cams appear only in the CepTrafik app and the UYM site, with no open-data stream list found | Mixed | RED |
| Seoul (Gangnam, Myeongdong) | YouTube | Mixed | RED (TOPIS API is the legit path) |
| Hong Kong (Causeway Bay / TST) | YouTube | Mixed | RED (TD snapshots are GREEN) |
| Bangkok (Siam, Sukhumvit) | YouTube; BMA traffic CCTV (bmatraffic) is session-based | Mixed, motorbikes | RED |
| Ho Chi Minh City (Ben Thanh, Bui Vien) | YouTube | Motorbike-dominated | RED |
| Mumbai (Marine Drive, CST) | YouTube | Mixed | RED |
| Mexico City Zócalo | YouTube / webcams de México | Plaza | RED |
| Rio (Copacabana, Centro) | YouTube / SkylineWebcams | Beach avenue | RED |
| Amsterdam / Utrecht / Copenhagen bike streets | YouTube only (no municipal open video found) | Bike-heavy | RED |
| Jackson Hole Town Square, Key West Duval St | YouTube (SeeJH) / EarthCam | Small-town plazas | RED |

---

## Ranking for analytics (GREEN/YELLOW only)

1. **NV Roads, Flamingo Rd & Las Vegas Blvd**, continuous HLS: the only verified live *video* (not stills) of a world-famous busy street that has heavy pedestrian AND vehicle flow and no token. 360x240 limits detection of small far objects (bikes and scooters are marginal). YELLOW.
2. **NV Roads, Las Vegas Blvd & Caesars Dr**, HLS 360x240: heavy Strip pedestrian flow. YELLOW.
3. **HK TD H203F, Yee Wo St / Causeway Bay** JPEG 320x240, ~1–2 min: GREEN, extremely dense mixed scene with trams, buses, taxis and crowds. Good for density sampling, but you can't track motion through stills.
4. **TfL JamCam, Oxford/Piccadilly Circus** mp4 352x288: GREEN, short video clips. Still the best GREEN *video* in a busy pedestrian-plus-bus scene.
5. **NV Roads, Charleston Blvd & Rancho Dr** HLS **960x540**: YELLOW. The best resolution on an urban intersection, but light pedestrian traffic.

**Gaps.** No GREEN/YELLOW feed is both ≥720p and a busy mixed pedestrian-plus-two-wheeler street. Paths to one:
- Taipei CCTV (agreement needed)
- Seoul TOPIS (API key needed)
- NYC DOT (try from a US host)
- Your own or a partner's camera, e.g. in Bucharest
