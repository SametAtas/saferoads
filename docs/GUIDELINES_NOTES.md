# GUIDELINES_NOTES.md

Distilled notes from "Road Safety Guidelines for the Asian and Pacific Region"
(ADB, RETA 5620). Page citations use the document's printed per-chapter page
numbers (e.g. p. 4.5-6). Source PDF: road-safety-guidelines.pdf (237 pages,
kept outside the repo).

VINTAGE WARNING: this document is from the late 1990s. Its frameworks and
methods are citable as the ADB-published foundation; its statistics (1984-1993
casualty data, fleet figures) are NOT current - cite modern sources for any
present-day numbers in the submission.

## For Task 2 (safe speed assessment)

- Road hierarchy principle: networks are classified into through-movement
  roads vs access roads "where low speeds are required"; cross-section design
  depends on hierarchy category (p. 4.4-3, 4.4-4).
- Explicit hierarchy-to-speed warrant: the highway authority categorizes the
  network by hierarchy and specifies "appropriate speed zones depending upon
  the function" of each road or section, including lower limits in residential
  areas and where rural roads pass through communities (p. 4.10-7).
- "Speed limits should always be appropriate to actual traffic conditions";
  signs alone do not achieve target speeds - physical measures are needed
  (p. 4.4-4).
- "Maximum speed limits should be set for urban and rural areas that allow for
  lower speed limits near schools, hospitals, or other areas" (p. 4.10-8).
- Land use: shops/workplaces/schools within walking distance generate
  pedestrian activity; direct frontage access onto major roads should be
  minimized; roadside selling handled with deep lay-bys (p. 4.4-3, 4.4-4,
  4.4-6).
- Nonmotorized vehicles and motorcyclists should have priority on local and
  residential roads (p. 4.4-3); NMVs can exceed 50% of traffic on city streets
  in developing countries (p. 4.4-7).
- Context-sensitive standards: design standards imported from developed
  countries do not guarantee safety where the user mix differs (high NMV
  share, street vendors, encroachment) (p. 4.4-1, 4.4-8/9).

## For Task 3 (risk identification)

- Pedestrian survival rates by impact speed - the document's own warrant for
  speed reduction near schools, markets, residential areas (p. 4.5-6):
  - up to 32 km/h: 95% survive
  - up to 48 km/h: 55% survive
  - up to 65 km/h: 15% survive
  (Modern Safe System sources round these to ~30/50 km/h thresholds; cite both.)
- Hazardous-location ranking methods (p. 4.5-3): (a) accident counts,
  (b) injury accident counts, (c) severity-weighted points scale, (d) estimated
  accident cost. A severity-weighted score is the classical analogue of our
  Speed Safety Score.
- Analysis unit consistency: same time period and same highway unit - e.g.
  200 m or 1 km segment lengths, or 50 m junction radius (p. 4.5-3). Supports
  our segment-based design.
- Blackspot thresholds are context-dependent (UK county: >=5 injury accidents
  in 3 years; Bangladesh city: >10 injury accidents/year) - thresholds must be
  calibrated per jurisdiction, not hardcoded (p. 4.5-3).
- Where accident data are limited, conflict studies (observed near-misses)
  substitute as a proxy (p. 4.5-4). Strong precedent for our approach: we use
  speed/exposure proxies where crash data are missing - directly supports the
  25% scalability criterion ("different data environments").
- Statistical testing distinguishes real risk increase from random fluctuation
  (p. 4.5-4/5) - our model should address regression-to-the-mean.
- Program types (p. 4.5-3/4): single-site, mass action (one remedy, many
  sites), route action, area-wide. An AI model that ranks the whole network
  generalizes the mass-action idea.
- VRU casualty patterns: in more-motorized countries of the region
  motorcyclists dominate fatalities (Malaysia/Singapore/Taipei,China: more
  than half of fatal accidents); in less-motorized ones pedestrians/NMVs
  dominate (Hong Kong: two thirds of fatal accidents involve pedestrians;
  Beijing: ~70% of accidents involve cyclists) (p. 2-10..2-12). Justifies
  p2w_share and pedestrian-activity terms in the exposure index.

## For Task 4 (Speed Safety Score) and Task 7 (submission document)

- Severity-weighted points ranking (p. 4.5-3) = precedent for an interpretable
  composite score over black-box prediction.
- Documented effectiveness once sites are found: well-defined common accident
  problems see 30-50% reductions from remedial treatment; concentrated
  problems (e.g. run-off-road at a bend) see 80-100% from low-cost
  signs/markings (p. 4.5-7). Use in the policy-impact narrative: finding the
  right segments unlocks proven, cheap fixes.
- Hazardous-location improvement is "one of the most cost-effective
  investments in the transport sector"; low-cost measures can pay for
  themselves within months, priority schemes within a year (p. 4.5-2, 4.5-7).
- Road accident losses historically estimated at 1-3% of GDP for the region
  (p. 2-12); the 2026 challenge brief says 3-5% - cite the modern figure,
  note the trend.
- Monitoring protocol: before/after periods of 2-3 years for valid evaluation
  (p. 4.5-6) - usable in the "how governments would deploy this" section.
- Traffic calming measure inventory for the recommendations layer (p. 4.5-6):
  speed humps, road narrowing, gateways, footway widening, crossings,
  landscaping, warning signs, reduced limits, mini-roundabouts, horizontal
  deflection, priority systems.
- Remedy pairing table (p. 4.5-5) maps accident situations to proven fixes
  (pedestrian conflicts -> segregation/crossings/fencing; loss of control ->
  signs/markings/speed controls; etc.) - lets the model attach a suggested
  intervention class to each flagged segment, strengthening the 20% policy
  actionability criterion.

## Safety audit and process context

- Road safety audit: independent review at feasibility/preliminary/final
  design and pre/post opening; mandatory in Australia, NZ, UK; spreading in
  the region (p. 4.4-8/9). Our tool is positioned as a network-scale,
  data-driven complement to site-level audits.
- Six-stage hazardous-location process (p. 4.5-1): database -> program ->
  analysis -> design -> implement -> monitor. Our model accelerates stages
  1-3 where crash databases are weak.
