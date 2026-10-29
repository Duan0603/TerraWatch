# Training data contract

CSV, one assessment unit and UTC issue time per row. Run `python train.py --help`.
No dataset is fabricated when the file is absent. The training loader rejects NaNs.

- `sample_id`: unique text; `unit_id`: versioned assessment unit.
- `storm_id`: genuine storm/event group shared across all correlated windows.
- `spatial_block`: coarse geographic block grouping nearby correlated units.
- `issue_time`: UTC ISO timestamp, e.g. `2025-09-01T00:00:00Z`.
- `available_at`: latest availability time of ALL observed rainfall in this row.
- `forecast_available_at`: actual availability time of the selected archived forecast run.
- `split`: exactly train, val or test. Chronological periods, disjoint storms AND
  geographic blocks AND units. More than 192h embargo between partitions (168h
  rain + 24h target). This is deliberately strict; excluded data remain excluded.
- `label`: 1 for an independently verified rainfall-triggered event within
  `[issue_time, issue_time+24h)`, 0 only for sufficiently monitored non-event windows.
  Unreported/uncertain is unknown, NOT zero. Exclude unclear time/location windows.
- `rain_h001` ... `rain_h168`: 168 complete hourly rainfall amounts in mm,
  OLDEST to NEWEST. Intervals end before issue time and are actually available then.
- `forecast_24h_mm`: sum for `[issue_time, issue_time+24h)` from an archived weather
  forecast available before issue time, NOT future observed rain or reanalysis.
- `slope_deg`, `elevation_m`: DEM features at unit; compute slope in metric projection.
- `clay_pct`, `sand_pct`, `bulk_density_g_cm3`: SoilGrids 0-5cm baseline properties.
  They do NOT describe depth to failure or full geotechnical properties.

Build steps after downloads:
1. Audit country boundary/islands and NASA source records; deduplicate events.
2. Retain occurrence intervals, spatial uncertainty and original citations separately.
3. Create a versioned assessment-unit layer for Vietnam; do not use 30m pixels as
   millions of independent labels. Coarse rainfall resolution remains ~11km.
4. Sample terrain and soil separately at their effective scales; never claim soil
   gains spatial information by upsampling to 30m.
5. Extract hourly rain ending before issue_time, with completeness and availability.
6. Obtain archived weather forecast runs; align run availability and valid intervals.
7. Label only audited event and monitored non-event windows, assign storm IDs and
   spatial blocks, choose chronological split periods and purge overlaps.
8. Export CSV; validate with `python -c "import pandas as pd; from train import validate; validate(pd.read_csv('data/processed/train.csv'))"`.

IMPORTANT: The national raster exports are retrospective research inputs. Their
current revision cannot establish what data existed historically at issue time.
Availability timestamps must be substantiated, never copied from observation time.
The supplied kit does not yet automate this scientifically dependent label/join stage.
Without archived forecasts/availability, evaluate a retrospective susceptibility/
nowcast experiment separately; do not claim 24h operational forecast skill.

Outputs are experimental scores, not calibrated probabilities. Window recall/AP
are not event-level recall or lead time. Independent event evaluation and calibration
remain necessary before any operational warning use.
