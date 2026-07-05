# Data statement

This repository is public. It contains code and derived outputs only. The raw
operating-speed data provided under the challenge data agreement is never
included here.

## What is excluded

The per-segment operating-speed measurements provided for the challenge (the
85th-percentile speed field and the underlying probe sample counts) are covered
by a data agreement and are not redistributed. They are read at run time from
local files that are ignored by git and never committed.

The published score dataset (`data/bangkok-vru-risk.public.json`) has these
fields removed. It carries only derived and public fields:

- `ped`, `p2w`, `cyc`: the 0-100 danger scores for pedestrians, motorcyclists,
  and cyclists (derived output).
- `sev`, `band`: the overall severity score and its high / moderate / low band
  (derived output).
- `cls`: road functional class (public, from the open road network).
- `posted`: posted speed limit in km/h (public).
- `peds_seen`, `bikes_seen`, `cycs_seen`: counts of vulnerable users detected in
  street imagery for the segment.
- `why`: a plain-language reason that references only the band, road class,
  posted limit, and observed counts. It does not quote any measured speed.

The interactive map (`outputs/priority-risk-map.html`) likewise carries only
band, score, road class context, posted limit, and geometry. No measured speed
is embedded anywhere in this repository.

## Sources

- Operating speed: challenge-provided speed indicators (used to compute the
  scores; the raw values are not published here).
- Survival curves: ADB Road Safety Guidelines for the Asian and Pacific Region
  (RETA 5620).
- Road network and functional class: OpenStreetMap / Overture.
- Urban and rural extent: GRUMP.
- Street imagery for exposure detection: Mapillary.
- Population: WorldPop.
- Vulnerable-user detection: YOLOv8.

## Applying the method where speed data is scarce

The one input most likely to be missing in another country is measured operating
speed. Where it is unavailable, posted speed limits or road-class default speeds
substitute. The survival curves need no local data, since the relationship
between impact speed and survival is physical. The remaining layers (road
network, population) are global and open. The model gives a useful answer from
the data that exists and grows more precise as measured speed and imagery become
available, without any change to the method.
