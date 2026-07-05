# Speed Safety Score: Finding Where Limits No Longer Fit the Road

Methodology and results for the ADB "AI for Safer Roads" challenge, structured to
the five published evaluation criteria. Sections 1-5 describe the method as
built and tested on synthetic archetypes; "Validation and results" reports the
real run on the challenge datasets for two jurisdictions (Maharashtra and
Thailand), including the adaptation to the delivered data and the
per-jurisdiction calibration. Raw operating-speed values are excluded under the
data agreement; see docs/DATA.md.

---

## Executive summary

We built an interpretable analytical model that flags road segments where the
posted speed limit is misaligned with the road's function and its vulnerable
road user (VRU) exposure, and ranks them by a single 0-100 Speed Safety Score.
The model answers the challenge question directly: it does not measure whether
drivers speed, it measures whether the limit itself is appropriate for the road.
Every output is a transparent, auditable composition of named, source-cited
factors rather than a black-box prediction, so a transport official can read
exactly why a segment was flagged. The pipeline runs from a 13-field segment
table that mirrors the provided GPS-probe, road-network, and contextual layers,
and degrades gracefully where any of those layers are missing - the core
property that lets it transfer across Asia-Pacific countries with very different
data environments.

The model is then sharpened by a vision-in-the-loop layer: the speed-and-context
score triages the network to a worklist, and a vision model reads street-level
imagery only for those flagged segments to recover the one thing the speed data
cannot supply - whether the road is structurally divided or grade-separated. On
the real Thailand data this removed about 40 percent of the top-ranked
segments as false positives (divided highways where a high limit is
appropriate) while confirming the rest as genuine surface streets, several with
visible pedestrians and riders. The result is not a heat-map of risk but a
prescriptive, ground-truthed worklist a ministry can act on.

## Problem framing

The brief is explicit: "This is not about measuring whether drivers are
speeding. It is about determining whether the current speed limit itself is
appropriate for the road." Many limits in the region were set decades ago under
old road classifications and never revisited, while the surrounding land use -
schools, markets, informal roadside activity, high powered-two-wheeler shares -
changed underneath them. Our model operationalizes the Safe System principle
that a limit is appropriate only when a person who makes a mistake at that speed
can still survive the resulting crash. It anchors every judgement in the
survivability evidence in ADB's own guidelines: a struck pedestrian has about a
95% chance of survival up to 32 km/h, falling to roughly 55% by 48 km/h and 15%
by 65 km/h (Road Safety Guidelines for the Asian and Pacific Region, RETA 5620,
p. 4.5-6) - which modern Safe System practice rounds to the 30 / 50 / 70 km/h
context thresholds we adopt, with occupant deaths rising sharply in side-impacts
above 50 km/h and head-on crashes above 70 km/h. We cross these thresholds with
who is actually exposed on each segment.

## 1. Methodological robustness and technical soundness (25%)

The model is a deterministic, fully reproducible pipeline of small,
independently testable stages. Each stage adds named columns to a validated
segment table; nothing is hidden.

**Input schema.** A 13-field segment record (segment_id, posted and operating
speeds, 85th-percentile speed, traffic intensity, functional class, urban/rural
flag, intersection density, length, school and market proximity, population
density, powered-two-wheeler share) chosen to map one-to-one onto the provided
data: GPS-probe layers supply the speed and intensity fields, road-network
layers supply class/urban/intersection/length, and the optional contextual
layers supply proximity, density, and P2W share. A validation function rejects
malformed input up front (missing or mistyped columns, negative speeds or
lengths, 85th percentile below the mean, P2W share outside [0, 1], unknown
functional class) so every downstream stage can assume clean data.

**Capability 1 - Safe Speed Assessment.** Each segment is assigned a street
context by an ordered, first-match-wins rule: motorway class (structural
separation) outranks proximity signals; otherwise proximity to a school
(<=200 m) or market (<=150 m), or dense urban land use (>=5000 persons/km2),
marks a pedestrian-priority context; otherwise urban segments are mixed-urban
and the rest rural-undivided. Each context carries a Safe System reference speed
(pedestrian-priority 30, mixed-urban 50, rural-undivided 70, motorway 100 km/h).
We then compute two interpretable mismatch measures: `limit_excess` = posted
limit minus reference speed (how far the posted limit sits above what the
context can survive) and `operating_gap` = 85th-percentile speed minus posted
limit (positive = a non-credible limit drivers ignore; strongly negative = an
environment that already suppresses speed far below the limit, the
"low operating speed despite a high posted limit" pattern the organizers
describe).

**Capability 2 - Risk Identification (our focus).** The emphasis on pedestrians
and riders is not arbitrary: ADB's guidelines record that vulnerable road users
dominate regional fatalities - motorcyclists in the more-motorized economies and
pedestrians and non-motorized users in the less-motorized ones (RETA 5620,
p. 2-10..2-12). Exposure is a 0-1 index composed of three transparent subindices,
weighted by that share of regional VRU fatalities: pedestrian activity (0.4),
powered-two-wheeler exposure (0.4), and intersection conflict density (0.2). A segment is flagged only when both an
over-posted limit (`limit_excess` > 0) and meaningful exposure
(index >= 0.25) are present - excess speed on an empty road and high exposure
under an already-survivable limit are each, by design, not flagged. This
two-condition rule is the heart of the risk-identification capability: it
isolates the segments where an inappropriate limit and real human exposure
coincide.

**Capability 3 - Speed Safety Score.** The headline 0-100 score is an additive
composition of three components - misalignment (weight 0.5, the core signal),
exposure (0.3), and observed speeding (0.2) - each saturating at a documented
cap. The three contributions are emitted as separate columns that sum exactly to
the total, so the score is never a number without an explanation. Higher score =
higher intervention priority. This follows the classical severity-weighted
points ranking method that ADB's own road safety guidelines (RETA 5620,
p. 4.5-3) endorse as the interpretable alternative to opaque prediction.

**Reproducibility.** Every threshold is a named constant with a source comment;
all randomness takes an explicit seed; the entire pipeline is covered by more
than 100 automated tests and passes a security and quality gate on every
change, and each module was reviewed against a fixed written contract before
merge.
The exact commands to install, test, and regenerate the outputs are listed under
"Reproducing the analysis" below and have been run end to end.

## 2. Innovation and scalability across countries (25%)

### Vision-in-the-loop: triage with data, adjudicate with imagery

The central innovation closes the loop between mobility data and street-level
imagery. Operating-speed data is excellent at telling us a posted limit is
high for its context, but it is blind to road structure - it cannot tell a
pedestrian high-street from a grade-separated expressway, and the provided
data carries no median, junction, or pedestrian layer. So the model works in
two stages. First, the interpretable Speed Safety Score triages the whole
network to a worklist (the top action bands), cheaply and without imagery.
Second, a vision model reads one street-level image per flagged segment and
extracts the missing signal - is the carriageway divided or grade-separated?
A divided road inherits the motorway Safe System reference (structural
separation removes the at-grade conflict), which corrects its score and, where
appropriate, removes it from the worklist.

This triage-then-adjudicate design is what makes vision affordable at network
scale: imagery is fetched only for the small flagged subset, never the millions
of segments. On the real Thailand data, a vision review of the 100 top-ranked
critical segments found 41 were divided highways or expressways - false
positives the speed-only model could not see - and the pipeline unflagged every
one, leaving 59 genuine surface streets. Several genuine segments showed
pedestrians, motorcyclists, or roadside activity directly in the imagery,
grounding the Risk-Identification capability in what is actually on the road.
The output shifts from a risk heat-map to a prescriptive, photo-evidenced
worklist. The same approach runs on any country with street-level imagery
coverage (Google Street View or the challenge's Mapillary layer), and degrades
to the speed-only worklist where imagery is absent.

The model also assumes no two countries will hand us the same data, and is
built to lose layers without breaking:

- **Graceful degradation.** Any missing contextual field contributes zero to its
  subindex rather than raising an error; a segment with no mapped schools,
  markets, or density still receives a valid (lower) exposure score from
  whatever layers exist. This mirrors the ADB guidelines' own use of conflict
  studies as a proxy where crash data are absent (p. 4.5-4), and directly serves
  the "different data environments" scalability criterion.
- **Separable geometry.** Scoring is decoupled from coordinates: the segment
  table carries no geometry, and map/GeoJSON rendering takes geometry as a
  separate input. A new country's road geometry plugs in without touching a line
  of scoring logic.
- **Calibration, not rewriting.** Every threshold (zone distances, density and
  share caps, band cut-points, weights) is provisional and isolated as a named
  constant. ADB guidelines stress that blackspot thresholds are
  jurisdiction-dependent and must be set locally (p. 4.5-3); adapting to a new
  country is a calibration exercise on these constants, not a re-engineering of
  the model.
- **GIS-ready output.** Results export as standard GeoJSON feature layers with
  the full score breakdown as attributes - the format the September refine phase
  on ADB's Enterprise GIS (ArcGIS) consumes directly.

## 3. Accuracy, transparency, and interpretability (20%)

A non-technical official can read any flagged segment end to end. The score
breakdown columns sum exactly to the total, so a segment scoring 69 reads
literally as "50 points from a limit far above the safe reference, 19 from
pedestrian and rider exposure, 0 from observed speeding." Each street context,
reference speed, and weight is independently auditable and cited to a published
source. There is no learned weight, no opaque embedding, and no step a planner
cannot trace by hand. Trust comes from transparency rather than from a
goodness-of-fit statistic on data the user cannot see.

## 4. Policy relevance and practicality (20%)

The output is a prioritized worklist, not a research artifact. Segments are
ranked by Speed Safety Score and split into action bands (low / moderate /
high / critical), giving a ministry a defensible order of operations under a
fixed budget. Because the score decomposes, the dominant factor per segment
points to the remedy class: misalignment-driven segments call for a limit
review; exposure-driven segments call for protective treatment (crossings,
segregation, calming near schools and markets); speeding-driven segments call
for credibility and enforcement measures. ADB guidelines document that
well-defined common problems yield 30-50% casualty reductions from remedial
treatment, and concentrated problems 80-100% from low-cost signs and markings
(p. 4.5-7) - so correctly ranking segments unlocks proven, cheap fixes. The tool
positions itself as a network-scale, data-driven complement to site-level safety
audits, accelerating the first three stages (database, program, analysis) of the
standard six-stage hazardous-location process where crash databases are weak.

## 5. Visualization clarity and communication (10%)

Priority segments render on an interactive map styled for a policy audience:
color encodes the action band on a colorblind-considerate palette (with a fixed
legend), line weight reinforces the flag so the signal survives grayscale
printing, a title banner names the view, and each segment carries a
plain-language click-popup with its context, posted-vs-safe speed, score, and
its three-part breakdown. For vision-reviewed segments the popup also carries
the street-level image the classification was based on, so a planner sees the
road the model judged - the evidence and the verdict in one view. A companion
GeoJSON export carries the same attributes for any GIS tool. One command regenerates both artifacts from synthetic data,
and the same code renders them from the real datasets, so every visual in this
submission is reproducible from source.

The production run renders interactive priority maps from the real road
geometry, each coloured by the per-jurisdiction action bands with the worklist
(high and critical) emphasised in red and dark red. The rendered map is in
outputs/priority-risk-map.html, and a static Bangkok risk map in
outputs/bangkok-risk-map.png.

## Validation and results

### Real-data adaptation: the delivered datasets vs the advertised spec

The method above was designed to the challenge's full advertised data spec
(GPS-probe, road-network, and optional contextual layers). The datasets
provided under NDA were narrower: a simplified Overture road network for two
jurisdictions - Maharashtra (India) and Thailand - carrying TomTom-derived
speed indicators (posted limit, median and 85th-percentile operating speed,
traffic weight), an urban/rural land-use flag, and boundary-level helmet-use
indicators. They carry no per-segment school, market, population-density,
intersection-density, or powered-two-wheeler layer. Rather than drop the
exposure capability, we exercised the model's graceful-degradation property:
the eight supported fields map directly into the 13-field schema, and the
vulnerable-user exposure term is re-sourced from the signals the delivered
data does carry - urban presence as a pedestrian/cyclist proxy, and
boundary-level helmet non-use plus motorcycle prevalence as a
powered-two-wheeler vulnerability term. This is the "different data
environments" scalability criterion demonstrated on real data, not asserted.

### Coverage

15,120 real road sections were scored end to end with the unchanged scoring
pipeline - 3,576 in Maharashtra and 11,544 in Thailand (the subset of each
network carrying operating-speed analysis). The same code that scores the
synthetic archetypes scores both countries; only the data source differs.

### Results

The model exercises its full range on real data. Thailand posts major roads
well above the Safe System reference - the median posted limit exceeds the
contextual reference by about 30 km/h on urban sections and 20 on rural -
giving a score distribution centred near 41 with a populated high/critical
tail. Maharashtra, where posted limits are lower, scores milder (centred near
22). One unchanged model thus reflects two genuinely different speed-management
realities, which is precisely why the action bands are calibrated per
jurisdiction rather than globally.

### Calibrated action bands (per jurisdiction)

ADB guidance is explicit that intervention thresholds are local (RETA 5620,
p. 4.5-3). Each country's action bands are therefore set from its own score
distribution, yielding a fundable worklist of roughly the worst 20% of that
network: Maharashtra high >= 30.6 / critical >= 40.6 (a 1,120-section
worklist, 180 critical); Thailand high >= 59.5 / critical >= 69.0 (a
2,348-section worklist, 577 critical). The Safe System reference speeds are
unchanged; only the action bands are localised.

### Validation

Three independent checks support the results. First, internal consistency: our
operating-speed gap (85th-percentile minus posted limit) agrees with the
dataset's independently computed percent-over-limit at Spearman 0.93,
confirming the speed signal is read correctly. Second, the vision-in-the-loop
review (Section 2): for the 100 top-ranked critical Thailand segments we
fetched one Street View image each and classified road structure. About 59
percent were genuine undivided surface roads where the high limit is dangerous -
several with pedestrians, motorcyclists, or an animal visible in frame - and
about 40 percent were divided highways or expressways where the limit is
appropriate, which the pipeline corrected and unflagged. This both validates
the majority of the worklist and quantifies, then removes, its one systematic
failure mode. Third, on synthetic data the pipeline still reproduces its three
designed archetypes exactly (school zone 45 moderate, market corridor 69 high,
rural P2W 29 moderate), which remain the deterministic test oracles.

### Limitations (stated plainly)

This is a prioritisation, not a crash-validated danger map: no crash or
fatality data was available, so a high score means a posted limit misaligned
with the Safe System reference under vulnerable-user exposure - a place to look
first, to be confirmed on the ground, not a proven casualty record. The speed
data alone cannot separate an urban arterial (where a high limit is dangerous)
from a grade-separated expressway (where it is not); the vision-in-the-loop
layer is the systematic fix, and the figures above are from its first pass over
the 100 top-ranked Thailand segments - a full pass over both worklists, and the
heading-aligned re-fetch that lifted usable imagery from about 82 to 97
percent, are the immediate next step. Vision classification is itself imperfect
and is a decision-support filter, not an oracle. The posted limit is
provider-derived and "not validated" per the data guide, and is present on
roughly a quarter of sections. The exposure term is coarse, especially in
Maharashtra where helmet data exists for only four zones. Each is a
data-availability gap the separable design accommodates, not a structural flaw
in the model.

## Reproducing the analysis

From the repository root, on Python 3.10+ (verified end to end):

```bash
pip install -e .                 # install the package and its dependencies
pytest -q                        # full test suite; must be all green
python -c "from pathlib import Path; from saferoads.demo import run_demo; run_demo(Path('outputs'))"
```

The final command writes `outputs/priority_map.html` (the interactive priority
map) and `outputs/segments.geojson` (the GIS-ready feature layer). The GeoJSON is
byte-identical across runs for a fixed seed; the HTML differs only in folium's
internal element ids. No network access and no external data are required for the
synthetic demo. For the real-data run (Task 6), dataset paths are supplied
through configuration or environment variables - never hardcoded - and the same
scoring and rendering code is reused unchanged.

## Limitations and roadmap

The thresholds are calibrated per country but remain open to local refinement;
the vision-in-the-loop pass has been run over the top-ranked Thailand worklist
and is ready to extend to the full worklists of both countries; and the vision
classifier could be widened beyond divided-vs-undivided to read school, market,
and roadside-activity signals directly from imagery where contextual layers are
missing, strengthening the graceful-degradation story further. None of these
affect the model's structure - they are calibration and data-ingestion work the
separable design already accommodates.
