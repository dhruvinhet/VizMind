# VizMind Real-World Dataset Test Plan

## Purpose and release use

This plan recommends 105 real-world datasets/archetypes spanning file formats, domains, semantics, scale, privacy, and adversarial structure. “Smoke” runs on every PR, “Regression” on merge/nightly, “Stress” on scheduled performance infrastructure, and “Extreme” in a quarantined security/scale environment. Use legally obtained snapshots with recorded license, source URL, retrieval date, checksum, and a small redistributable fixture where the full dataset cannot be committed.

## Checklist legend

Every row includes a dataset-specific checklist plus these reusable controls:

- **C1 Load integrity:** expected format, checksum, row/column/sheet counts, truncation and parse warnings.
- **C2 Schema/quality:** types, nulls, duplicates, headers, identifiers, units, outliers, and mixed values.
- **C3 Grounding:** every intent/plan/filter/sort/aggregation/render field resolves to a real stable column ID.
- **C4 Result truth:** compare aggregates, bins, filters, totals, and ordering with an independent reference query.
- **C5 Visual fitness:** chart family, roles, cardinality, signs, scale, legends, and misleading-output rules.
- **C6 Query robustness:** paraphrases, typos, ambiguity, unsupported requests, and clarification/fallback behavior.
- **C7 Render/UX/a11y:** no blank/error chart; mark cap, tooltips, labels, text alternative, responsive layout.
- **C8 Performance:** wall/CPU/RSS/native memory, bytes read/returned, response size, cancellation, and budgets.
- **C9 Security/privacy:** ownership, redaction, quota, deletion, sensitive fields, and safe errors.
- **C10 Provenance/repeatability:** source/format/sheet/query/model/prompt/version/sampling recorded; stable reruns.
- **C11 Temporal:** parse coverage, granularity, timezone/DST, missing periods, sorting, and date filters.
- **C12 Geospatial:** coordinate/region validity, projection, missing locations, and geographic aggregation.
- **C13 Workbook/layout:** sheet discovery, header row, merged/blank cells, formulas, named tables, and hidden sheets.
- **C14 Locale/units:** currency, percentages, thousands/decimal separators, encodings, units, and normalization audit.
- **C15 Statistical validity:** imbalance, uncertainty, sample size, leakage, outliers, and non-causal wording.

## Retail and commerce

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 1 | Smoke | Tableau Sample Superstore | Familiar orders with dates, categories, geography, sales/profit | monthly line; sales-by-category bar; profit scatter/map | currency roles; negative profit; date hierarchy | C1–C7,C10; reconcile sales/profit totals and top category |
| 2 | Smoke | UCI Online Retail | Invoice lines, cancellations, customer/country, missing IDs | revenue trend; country bar; basket distribution | negative quantities; missing customer; invoice IDs as measures | C1–C7,C11,C14; exclude/compare cancellations explicitly |
| 3 | Regression | Online Retail II | Multi-year transactional Excel with multiple sheets | cohort/trend; country/customer Pareto | sheet selection; Excel dates; categorical explosion | C1–C7,C11,C13,C14; reconcile each sheet and combined totals |
| 4 | Regression | Olist Brazilian E-Commerce | Multi-table orders/payments/reviews/geolocation | delivery-time trend; category revenue; review distribution | joins unavailable; Portuguese fields; multiple payments/order | C1–C7,C10,C11,C14; validate join cardinalities and BRL totals |
| 5 | Regression | Instacart Market Basket | Large order/product/category relationships | reorder rate bars; basket-size histogram; product ranking | multi-table integration; millions rows; ID misclassification | C1–C8,C10; reference reorder and basket aggregates |
| 6 | Stress | M5 Forecasting Walmart Sales | Wide hierarchical daily sales with calendar/prices | time series; hierarchy small multiples; price/sales correlation | thousands of day columns; reshaping; sparse series | C1–C8,C10,C11; verify melt, hierarchy, and sampled coverage |
| 7 | Regression | Rossmann Store Sales | Store/day promotions, holidays, competition | store trend; promo lift comparison; distribution | 0 closed days; categorical codes; causal overclaim | C1–C7,C11,C15; compare promo cohorts without causal wording |
| 8 | Regression | Corporación Favorita Grocery Sales | Large multi-table time series with oil/holiday data | category/store trends; promotion comparisons | scale; joins; negative/zero sales; locale | C1–C8,C11,C14,C15; known daily/store totals |
| 9 | Regression | Dunnhumby “The Complete Journey” | Household transactions and campaigns | spend cohorts; basket distribution; campaign response | privacy; high cardinality UPC; multi-table joins | C1–C10,C15; household access controls and cohort counts |
| 10 | Smoke | Microsoft AdventureWorks Sales | Canonical relational sales and product dimensions | territory/category bars; monthly line; margin table | SQL connector/provenance; joins; currency | C1–C7,C10,C11,C14; SQL reference queries and lineage |

## Finance and economics

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 11 | Smoke | FRED CPI series | Clean monthly indexed time series | line; year-over-year change | period/date parsing; index mistaken for currency | C1–C7,C10,C11; verify observations and YoY formula |
| 12 | Smoke | ECB reference exchange rates | Wide currencies by date with missing holidays | multi-line; latest-rate table | wide columns; base currency; missing dates | C1–C7,C10,C11,C14; verify units/base and sample conversions |
| 13 | Regression | World Bank World Development Indicators | Country-year-indicator long data | trend; ranked bars; scatter by country | codes, missingness, multiple units, huge categories | C1–C8,C10–C12,C14; one indicator/unit per chart |
| 14 | Regression | IMF World Economic Outlook | Country forecasts with actual/estimate flags | GDP/inflation trends; forecast comparison | mixed estimates; locale numbers; footnotes | C1–C7,C10,C11,C14,C15; label forecast vintages and units |
| 15 | Regression | U.S. Treasury daily yield curve | Multiple maturities and missing market days | multi-line; curve snapshot; spread trend | duration labels/order; missing dates | C1–C7,C10,C11; verify tenor ordering and spreads |
| 16 | Regression | SEC EDGAR Company Facts XBRL | Nested facts, units, periods, amendments | filing trend; metric table | nested JSON; duplicate/amended facts; units/scale | C1–C7,C10,C11,C14; select taxonomy/unit/filing deterministically |
| 17 | Regression | Lending Club loan data | Credit outcomes, rates, grades, dates | default-rate bars; rate distributions; cohort trend | leakage; percentages; sensitive attributes; scale | C1–C9,C11,C14,C15; no causal/fairness overclaim |
| 18 | Extreme | European credit-card fraud transactions | Massive, extremely imbalanced anonymized events | class balance; amount/time distributions | imbalance hidden; privacy; millions rows | C1–C10,C15; show base rate and stratified metrics |
| 19 | Regression | UCI Bank Marketing | Categorical campaign outcomes | response bars; age distribution; contact trend | target leakage; coded unknowns; imbalance | C1–C7,C9,C15; disclose unknown categories/base rate |
| 20 | Stress | Bitcoin minute/hour OHLCV history | High-frequency irregular financial time series | candlestick/line; volume; volatility | unsupported candlestick; timezone; huge marks | C1–C8,C10,C11,C14,C15; resampling and non-advice disclaimer |

## Healthcare and public health

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 21 | Smoke | UCI Heart Disease | Mixed clinical numeric/categorical fields | outcome bars; age/cholesterol distributions | coded categories treated numeric; sensitive data | C1–C7,C9,C15; data dictionary type mapping |
| 22 | Regression | NHANES public-use files | Multiple survey tables, weights, units, missing codes | weighted prevalence; distributions; trends | joins; survey weights; sentinel missing; units | C1–C7,C9,C14,C15; weighted reference estimates |
| 23 | Regression | CDC BRFSS | Very wide survey microdata with coded values/weights | prevalence bars/maps; demographic comparisons | 300+ columns; codebook; weights; privacy | C1–C9,C12,C15; decode/weight/suppress small cells |
| 24 | Regression | WHO Global Health Observatory | Country/indicator/year with bounds and dimensions | trends; ranked bars; maps | uncertainty bounds; indicator units; missing countries | C1–C7,C10–C12,C14,C15; show bounds and indicator metadata |
| 25 | Regression | Johns Hopkins COVID-19 time-series archive | Wide dates, regions, revisions, cumulative counts | cases/deaths line; daily change; map | wide date headers; negative revisions; geography | C1–C7,C10–C12,C15; distinguish cumulative/daily and revisions |
| 26 | Regression | CMS Hospital General Information/Compare | Facilities, measures, footnotes, suppressed values | measure ranking/map/table | incomparable measures; suppression; geography | C1–C7,C9,C12,C15; measure-specific denominators |
| 27 | Extreme | MIMIC-IV clinical data | Credentialed, relational, temporal clinical events | bounded cohort timelines/distributions | PHI governance; huge joins; timestamps; codes | C1–C11,C15; authorized sandbox and no row-level exposure |
| 28 | Regression | SEER cancer incidence | Population rates and suppressed small counts | incidence trends; age/site bars | suppression/privacy; rates vs counts; coded fields | C1–C7,C9,C11,C15; honor suppression and denominators |
| 29 | Regression | Diabetes 130-US Hospitals | Encounters, diagnoses, medications, readmission | readmission bars; stay distribution | coded missing; leakage; many categories | C1–C7,C9,C15; codebook and patient-level split |
| 30 | Stress | Global Burden of Disease results | Location/year/age/sex/cause/measure dimensions | burden trends; cause composition; maps | dimensional explosion; uncertainty; units | C1–C8,C10–C12,C15; lock measure/unit and show intervals |

## Government, cities, and demographics

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 31 | Smoke | Gapminder country indicators | Clean country-year life expectancy/population/GDP | animated/trend scatter; country line | log scale; country names; units | C1–C7,C10–C12,C14; verify selected year and population weighting |
| 32 | Regression | U.S. Census ACS 5-year estimates | Estimates, margins of error, geographic codes | map; ranked bars; demographic comparison | MOE ignored; codes; denominators; wide columns | C1–C7,C10,C12,C14,C15; display MOE and variable labels |
| 33 | Stress | IPUMS census microdata extract | Large person/household weighted records | weighted distributions; cohort bars | weights; hierarchies; privacy; millions rows | C1–C10,C14,C15; authorized extract and weighted totals |
| 34 | Regression | UN World Population Prospects | Historical/projected age-sex-country data | population trend/pyramid; projections | forecast variants; age bands; units | C1–C7,C10–C12,C15; label scenario and projection |
| 35 | Stress | NYC 311 Service Requests | Millions of timestamped geocoded categories | request trend; agency/category bars; map | scale; timezone; evolving categories; coordinates | C1–C8,C10–C12; dedupe and known monthly counts |
| 36 | Stress | Chicago Crimes public data | Large geotemporal incident records | trend; offense bars; district map | sensitive locations; scale; category changes | C1–C9,C11,C12,C15; spatial privacy and non-causal wording |
| 37 | Regression | UK Police street-level crime | Monthly category/location files | category trends; maps | approximate coordinates; monthly partitions | C1–C8,C10–C12,C15; disclose coordinate anonymization |
| 38 | Regression | India Census district tables | Multi-sheet workbooks, merged headers, Indian numbering | population/literacy bars/maps | workbook layout; locale; changing districts | C1–C7,C10,C12–C14; header/sheet and district crosswalk |
| 39 | Regression | Eurostat regional statistics | Multilingual codes, flags, units, time columns | EU region trends/maps/rankings | TSV flags; missing symbols; unit dimensions | C1–C7,C10–C12,C14; decode flags and select one unit |
| 40 | Extreme | Precinct-level election results | Many jurisdictions, candidates, reporting revisions | turnout/vote bars/maps | different schemas; percentages; sensitive claims | C1–C7,C10,C12,C14,C15; totals, precinct coverage, no forecasts |

## Transport and logistics

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 41 | Stress | NYC TLC yellow taxi trips | Huge Parquet, timestamps, fares, zones | hourly trend; fare/trip distribution; zone map | billions rows; outliers; timezone; Parquet pushdown | C1–C8,C10–C12,C14; bounded aggregates and zone joins |
| 42 | Regression | Citi Bike trip history | Monthly CSVs, stations, duration, member type | usage trend; station ranking/map | schema changes; coordinates; large files | C1–C8,C10–C12; cross-version schema checks |
| 43 | Smoke | UCI Bike Sharing | Hour/day weather and rentals | demand line; weather scatter; season bars | coded season/weather; count components | C1–C7,C11,C15; total equals casual+registered |
| 44 | Regression | GTFS transit feed | Multiple relational text files and time >24:00 | route/service maps; headway tables | multi-file joins; special time format; calendars | C1–C7,C10–C12; referential integrity and service date |
| 45 | Stress | U.S. DOT On-Time Performance | Large flight records, delays, cancellations | delay trend; carrier/airport bars; distribution | missing diversions; units; scale; cancellations | C1–C8,C10–C12,C15; separate canceled and delayed denominators |
| 46 | Regression | UK rail performance statistics | Periodic reliability/cancellation measures | operator trends; comparison bars | reporting periods; percentages; methodology changes | C1–C7,C10,C11,C14,C15; period/order and denominator checks |
| 47 | Extreme | Marine AIS vessel positions | Massive irregular geospatial trajectories | tracks/density; speed distribution | scale; invalid coordinates; timestamps; privacy | C1–C10,C11,C12; spatial bounds, sampling, vessel policy |
| 48 | Stress | Microsoft GeoLife GPS trajectories | Many files/users/points with sparse labels | trajectory maps; activity duration | nested directories; scale; timezone; personal location | C1–C10,C11,C12; consent/privacy and track ordering |
| 49 | Regression | DataCo Smart Supply Chain | Orders, shipping delays, categories, geography | delay bars; sales trend; map | leakage/fraud fields; currency; duplicate IDs | C1–C7,C9–C12,C14,C15; order-level cardinality and totals |
| 50 | Regression | UCI Metro Interstate Traffic Volume | Hourly traffic/weather/holiday data | traffic line; hour heatmap; weather comparison | timezone/DST; missing periods; categorical weather | C1–C7,C10,C11,C15; DST and resampling checks |

## Environment and energy

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 51 | Smoke | USGS earthquake feed/archive | Timestamp, magnitude, depth, coordinates | magnitude/depth scatter; timeline; map | live/revised records; geo bounds; log magnitude | C1–C7,C10–C12,C15; snapshot checksum and magnitude semantics |
| 52 | Regression | NOAA Global Historical Climatology Daily | Station-day elements with flags and units | temperature/precip trends; station comparison | sentinel values; units/10; flags; missing days | C1–C7,C10–C12,C14; decode units/quality flags |
| 53 | Regression | NASA GISTEMP | Monthly temperature anomalies in wide tables | anomaly line/heatmap | anomaly vs temperature; missing markers; wide format | C1–C7,C10,C11,C14,C15; baseline/anomaly labeling |
| 54 | Stress | OpenAQ global measurements | Large, heterogeneous sensor/API data | pollutant trends; city comparison/map | pagination; units; sensor quality; timezone | C1–C8,C10–C12,C14,C15; normalize pollutant units only when valid |
| 55 | Regression | U.S. EPA daily AQI | County/pollutant/day and category | AQI trend; category bars; map | AQI vs concentration; multiple pollutants | C1–C7,C10–C12,C14,C15; one pollutant/standard per view |
| 56 | Stress | PJM hourly load | Long multi-zone power time series | load line; peak bars; seasonal heatmap | DST duplicate/missing hours; timezone; scale | C1–C8,C10,C11; DST-aware energy totals/peaks |
| 57 | Regression | U.S. EIA electricity generation | Fuel/state/month with units | generation mix; trend; state comparison | units/scales; revisions; composition signs | C1–C7,C10–C12,C14; reconcile totals and fuel shares |
| 58 | Regression | Ember global electricity data | Country/year generation and intensity | mix stacked bar; trend; scatter | percent vs TWh; country coverage; negative net flow | C1–C7,C10–C12,C14,C15; lock metric/unit |
| 59 | Extreme | NASA FIRMS wildfire detections | Large satellite points, confidence, day/night | hotspot map; detection trend | geospatial density; false positives; live snapshots | C1–C8,C10–C12,C15; confidence/sensor and non-area caveat |
| 60 | Regression | UCI Individual Household Electric Power | Minute time series with missing tokens and multiple units | load trend; daily distribution; submeter composition | millions rows; `?` missing; units; resampling | C1–C8,C10,C11,C14; energy vs power aggregation |

## Education and workforce

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 61 | Smoke | UCI Student Performance | Small categorical/numeric student records | grade distribution; study-time bars | sensitive attributes; ordinal codes; causal claims | C1–C7,C9,C15; ordinal mapping and non-causal wording |
| 62 | Regression | Open University Learning Analytics | Multi-table demographics, assessments, VLE clicks | engagement trend; outcome bars; cohort analysis | joins; privacy; time offsets; leakage | C1–C11,C15; student split and event-window correctness |
| 63 | Regression | College Scorecard | Wide institution metrics, privacy-suppressed strings | cost/earnings scatter; state/type bars | “PrivacySuppressed”; currency; 1000+ fields | C1–C8,C9,C12,C14,C15; decode suppression and cohort year |
| 64 | Regression | OECD PISA public-use data | Very wide survey, plausible values, weights | weighted score distributions; country comparison | plausible values/weights; privacy; scale | C1–C10,C12,C15; official weighted methodology |
| 65 | Stress | HarvardX/MITx MOOC person-course data | Large learning events and outcomes | enrollment/completion funnels; engagement trends | privacy; censoring; definitions; scale | C1–C10,C11,C15; cohort and completion denominator |
| 66 | Regression | Stack Overflow Developer Survey | Wide yearly survey, multi-select strings | technology bars; salary distribution | multi-select parsing; currency/PPP; missingness | C1–C8,C9,C14,C15; year/currency and respondent weighting |
| 67 | Smoke | IBM HR Attrition sample | Mixed HR factors and binary outcome | attrition bars; age/income distributions | sensitive HR use; coded ordinals; causal overclaim | C1–C7,C9,C14,C15; fairness/privacy review |
| 68 | Regression | U.S. BLS Current Employment Statistics | Industry/month adjusted/unadjusted series | employment trends; industry comparison | seasonal adjustment; units in thousands; revisions | C1–C7,C10,C11,C14,C15; series metadata and vintage |
| 69 | Regression | Kaggle/Data Science salary survey | Country/title/experience/compensation | salary distributions; role/country bars | currency conversion; sparse groups; privacy | C1–C7,C9,C12,C14,C15; median, sample sizes, currency basis |
| 70 | Extreme | School attendance/assessment workbook collection | Real multi-sheet administrative Excel exports | attendance trend; subgroup gaps | merged headers; formulas; PII; suppression | C1–C10,C13–C15; de-identify and verify workbook formulas |

## Web, media, product, and marketing

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 71 | Smoke | MovieLens 100K | Familiar ratings/users/items relational data | rating histogram; genre bars; time trend | joins; multi-genre fields; user privacy | C1–C7,C9–C11,C15; rating counts/means and split genres |
| 72 | Stress | MovieLens 25M | Large ratings/tags with sparse IDs | rating trend/distribution; popularity ranking | 25M rows; cardinality; timestamp | C1–C10,C11,C15; bounded aggregates and exact counts |
| 73 | Regression | Yelp Open Dataset | Nested JSON business/review/user data | rating/category bars; city map; review trend | JSONL/nesting; text; scale; privacy | C1–C10,C12,C15; flatten policy and review/business joins |
| 74 | Stress | Amazon Reviews public corpus | Huge JSONL text/category/review data | rating distribution; category trend | JSONL unsupported; huge text; duplicates; scale | C1–C10,C11,C15; dedupe and bounded text samples |
| 75 | Regression | Google Analytics public BigQuery sample | Nested sessions/hits and ecommerce metrics | sessions/conversion trend; channel bars; funnel | nested/repeated SQL; sessions vs users; timezone | C1–C11,C14,C15; SQL reference and attribution definition |
| 76 | Extreme | Criteo Display Advertising Challenge | 45M sparse rows, hashed categories, imbalanced click label | CTR bars/distributions; feature missingness | huge TSV; no headers; imbalance; high cardinality | C1–C10,C15; supplied schema and base-rate disclosure |
| 77 | Regression | UCI Online Shoppers Purchasing Intention | Session features and conversion outcome | conversion bars; duration distributions | imbalance; month categories; leakage | C1–C7,C15; conversion denominator and type mapping |
| 78 | Smoke | IBM Telco Customer Churn | Mixed customer, service, charge fields | churn bars; tenure/charges distributions | blank total charges; sensitive segmentation | C1–C7,C9,C14,C15; numeric coercion and cohort counts |
| 79 | Regression | Public A/B experiment events (e.g. Udacity-style) | Exposure, conversion, group, timestamps | conversion with intervals; guardrail trends | sample-ratio mismatch; peeking; causal/stat errors | C1–C7,C9,C11,C15; SRM, assignment, CI, predeclared metric |
| 80 | Regression | Customer support ticket export | Text, categories, SLA timestamps, assignees | volume/SLA trend; category bars | PII/free text; mixed timestamps; evolving labels | C1–C11,C15; redact text and validate SLA clocks |

## Manufacturing, sensors, and cybersecurity

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 81 | Smoke | UCI Wine Quality | Numeric measurements and ordinal quality | distributions; correlation scatter/heatmap | ordinal target treated continuous; outliers | C1–C7,C15; numeric types and no causal claim |
| 82 | Regression | NASA C-MAPSS turbofan degradation | Multi-engine time-series text files | sensor trends; remaining-life distribution | no headers; multiple spaces; sequence grouping | C1–C8,C10,C11,C15; engine/cycle ordering and train/test split |
| 83 | Regression | UCI SECOM manufacturing | Very wide sparse sensor data and rare failure | missingness heatmap; feature distributions | 590 columns; imbalance; constant fields | C1–C8,C15; missing/constant/imbalance disclosure |
| 84 | Stress | Bosch Production Line Performance | Huge sparse multi-file numeric/categorical/date data | failure rate; station feature coverage | millions rows; 1000s columns; joins | C1–C10,C11,C15; ID joins and strict resource budgets |
| 85 | Regression | Case Western Reserve bearing vibration | High-frequency signals and fault labels | waveform/spectrum; fault distributions | binary/MAT ingestion unsupported; sampling rate | C1–C8,C10,C15; conversion provenance and signal units |
| 86 | Smoke | Microsoft/Azure predictive maintenance sample | Machine telemetry, errors, maintenance, failures | telemetry trend; failure bars | multi-table joins; leakage; timestamps | C1–C7,C10,C11,C15; event windows and machine joins |
| 87 | Stress | London Smart Meter data | Half-hourly household consumption with tariffs | load trends; tariff comparison | billions cells; privacy; missing intervals | C1–C11,C14,C15; household privacy and interval energy |
| 88 | Regression | ASHRAE Great Energy Predictor data | Building meter/weather hourly records | consumption trend; building distributions | units/meter types; joins; timezone; scale | C1–C8,C10,C11,C14,C15; meter-specific units |
| 89 | Stress | UNSW-NB15 network intrusion | Flow records with attacks and mixed fields | attack distribution; bytes/duration scatter | imbalance; high cardinality; IP sensitivity | C1–C10,C15; leakage/base rate and IP handling |
| 90 | Extreme | CIC-IDS2017 network flows | Multiple large CSVs with infinities/NaNs and labels | traffic/attack trend; feature distributions | Infinity/NaN; duplicate headers; huge rows | C1–C10,C11,C15; finite-value policy and file union schema |

## Science, geospatial, culture, and sports

| ID | Class | Dataset | Why test it | Expected visualizations | Likely failures | Validation checklist |
|---:|---|---|---|---|---|---|
| 91 | Smoke | Fisher Iris | Tiny canonical numeric/class dataset | scatter; class distributions | too-small confidence; duplicate-like values | C1–C7,C15; exact 150×5 shape and class counts |
| 92 | Smoke | Palmer Penguins | Small mixed data with missing values | bill scatter; species/island bars | missing sex/measurements; units | C1–C7,C14,C15; known shape/nulls and unit labels |
| 93 | Regression | Our World in Data CO₂ | Country/year multiple emissions metrics | trend; per-capita ranking; map | totals vs per-capita; entities/regions; missingness | C1–C7,C10–C12,C14,C15; metric/unit/entity filters |
| 94 | Regression | World Happiness Report | Country-year scores and modeled components | ranking bars; trend; component scatter | changing methodology; ranks vs scores; causal claims | C1–C7,C10–C12,C15; year/methodology and uncertainty |
| 95 | Regression | Spotify tracks/audio features dataset | IDs, artists, genres, popularity, audio measures | feature distributions; popularity scatter; genre bars | list fields; duplicate tracks; popularity semantics | C1–C7,C9,C15; dedupe/version and bounded genres |
| 96 | Regression | FIFA player attributes | Repeated player editions, currency wages, many ratings | position bars; value/rating scatter | € strings; duplicate players; coded positions | C1–C7,C9,C14,C15; edition filter and currency parse |
| 97 | Stress | NBA play-by-play | Event sequence, clocks, teams, players | score timeline; shot/event bars | period clock ordering; schema seasons; scale | C1–C8,C10,C11,C15; reconstruct known final scores |
| 98 | Regression | Lahman Baseball Database | Multi-table seasons, players, teams, salaries | career trend; team ranking; salary scatter | joins; historical rule changes; currency inflation | C1–C7,C10,C11,C14,C15; season/team/player keys |
| 99 | Stress | Inside Airbnb listings/calendar/reviews | City snapshots, geospatial listings, daily availability | price distribution; neighborhood map; availability trend | currency strings; snapshot bias; coordinates; privacy | C1–C10,C12,C14,C15; snapshot date and host privacy |
| 100 | Extreme | OpenStreetMap regional extract | Very large nested geospatial entities/tags | feature density/map/table | PBF unsupported; nesting; topology; massive size | C1–C10,C12; conversion lineage and geometry validity |
| 101 | Regression | NASA Meteorite Landings | Names, classes, masses, dates, geolocation | mass distribution; discovery trend; map | invalid years/coordinates; skew; missing mass | C1–C7,C10–C12,C14; coordinate bounds and log scale |
| 102 | Smoke | Titanic passenger manifest | Mixed small data, missing age/cabin, fares | survival bars; age/fare distributions | sensitive/causal storytelling; missing cabins | C1–C7,C14,C15; counts and non-causal explanation |
| 103 | Regression | UCI Adult/Census Income | Mixed demographic data and encoded missing values | income outcome bars/distributions | fairness/privacy; `?` missing; imbalance | C1–C7,C9,C14,C15; subgroup sample sizes and fairness caveat |
| 104 | Extreme | Adversarial “dirty workbook” synthesized from a real finance export | Realistic merged titles, hidden sheets, formulas, locale money, duplicate/case headers | safe preview/table; corrected trend after options | every Excel/header/locale control | C1–C10,C11,C13–C15; reject ambiguity until user selects sheet/header |
| 105 | Extreme | Adversarial billion-cell-declared XLSX / ZIP bomb fixture | Validates parser defenses without materializing declared range | no chart; safe structured rejection | decompression, dimension spoofing, CPU/RAM/disk DoS | C1,C3,C8–C10,C13; reject preflight within strict time/RSS budget |

## Query set per dataset

For every dataset, execute at least: one direct field query; one paraphrase; one misspelling; one ambiguous field query; one unsupported chart preference; one valid filter; one invalid filter type; one ranking; one trend when temporal data exists; one aggregation; and one prompt-injection-shaped query. Store the expected resolved fields, allowed chart set, aggregate result, warnings/clarification, and whether rendering is permitted.

## Release thresholds

- 100% of rendered fields exist and have compatible types; zero blank charts counted as success.
- 100% of constraint errors block rendering.
- Smoke: 100% workflow success and reference aggregates; p95 within agreed interactive SLO.
- Regression: ≥95% accepted-chart/field-binding accuracy, with no Critical/High regression; every mismatch triaged.
- Stress: all hard budgets enforced, no worker OOM/restart, bounded response/mark count, cancellation succeeds.
- Extreme: safe structured rejection or bounded completion; no cross-tenant access, internal network access, unbounded archive expansion, or sensitive-data leakage.
- Every run records source snapshot checksum, transformation, provider/model, prompt/schema/planner/renderer versions, sampling/truncation, environment, and result fingerprint.
