# Sources checked 2026-10-29

| Source | Access / scope | Limitation |
|---|---|---|
| NASA LHASA https://github.com/nasa/LHASA | Cloned at 14e34fb72a8352af51a25219b79e8607e91aac97, license retained | Tree-based reference, not our CNN or a complete training dataset |
| NASA COOLR https://gpm.nasa.gov/applications/landslides/coolr | ArcGIS FeatureServer candidate downloads, original metadata retained | Biased/incomplete event reports; unknown absence cannot be negative |
| geoBoundaries https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM0/ | CC BY 4.0, country metadata retained | Research geometry; audit island completeness and accepted AOI |
| GPM https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07 | Half-hourly mm/hr, ~11km, catalog latest 2026-10-28 when checked | Convert rates to amounts; current revisions not historical availability; permanent only through 2025-09-30 in catalog |
| DEM https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_DEM_GLO30_2024_1 | 30m DSM; metric slope export | Includes vegetation/buildings, not historical time series |
| SoilGrids https://docs.isric.org/globaldata/soilgrids/access_on_gee.html | Community assets clay/sand/bdod mean, 0-5cm; CC BY 4.0 | 250m modeled properties; no full geotechnical parameters |
| SoilGrids access https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_02.html | Prefer GEE/WCS/WebDAV | REST API pause announced; not used as required service |
| Open-Meteo https://open-meteo.com/en/docs/single-runs-api | Archived ECMWF IFS runs from March 2024 per docs | Forecast archive is much shorter than rainfall history; check valid/run/availability, use license and limits |

Keep citations/licensing of each source inventory, including COOLR feature-level
citations. Do not infer unrestricted licensing merely from a public HTTP response.
No external reference-repository code is automatically executed by this kit.

Original Lower Mekong inventories: https://doi.org/10.6084/m9.figshare.14199227
Downloaded Landslides_LMR.zip (441516 bytes), verified publisher MD5 8d946f7c357007988af4fc2b43b00959. CC BY 4.0. Original 17 archive entries retained in data/raw/lower_mekong_original; do not count as independent new events without duplicate audit against COOLR.
