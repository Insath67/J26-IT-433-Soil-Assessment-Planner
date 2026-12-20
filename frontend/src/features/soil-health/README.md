# Soil Health frontend

The soil-health pages use the shared FastAPI service under `/api/soil-health`.
Dashboard, history, sample detail, and PDF export consume saved backend records;
the selected sample ID is the only soil-health value kept in local storage.
`VITE_API_URL` may be a backend origin or a full `/api/soil-health` URL.
`VITE_API_BASE_URL` may be a backend origin or an `/api` URL.

New Analysis saves dataset-based nutrient estimates as estimates, not sensor
readings. Measurements that were not supplied remain unavailable. The UI
labels prototype rules and model outputs separately; model class names are
shown only when metadata provides a mapping, and unverified mappings are
identified as such.

Live device telemetry is not configured in this repository. Device status must
not be presented as online or calibrated until an actual device integration
reports those values. Fertility and irrigation outputs remain research
prototypes pending agricultural field validation.
