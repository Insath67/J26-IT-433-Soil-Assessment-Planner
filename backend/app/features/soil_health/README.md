# Soil Health API

The router is mounted at `/api/soil-health`. Sample records are stored in
MongoDB; set `MONGODB_URI` (and optionally `MONGODB_DB`) in `backend/.env`.
`SensorData` fields are optional so estimates and partial sensor records do not
silently acquire invented readings.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/status` | Reports the module status |
| GET | `/samples` | Lists saved samples, newest first |
| GET | `/samples/latest` | Retrieves the newest saved sample |
| GET | `/samples/{sample_id}` | Retrieves one saved sample |
| POST | `/samples` | Saves or updates a sample by ID |
| DELETE | `/samples/{sample_id}` | Deletes a sample; returns 404 if missing |
| GET/POST | `/analysis/{sample_id}` | Returns prototype nutrient status and score |
| GET | `/device/status` | Reports `unconfigured` until real device telemetry is integrated |
| GET | `/sensors/latest` | Returns the latest recorded sensor values; 404 if absent |
| POST | `/predict/fertility` | Returns model prediction and SHAP explanation |
| POST | `/predict/irrigation` | Returns model prediction and SHAP explanation |
| POST | `/predict/combined` | Returns both model predictions |
| GET | `/explain/global` | Returns global SHAP reports |

Prototype analysis uses placeholder reference rules and does not issue
fertilizer or crop recommendations. Class mappings and field validation status
must remain explicit; do not infer class meaning from numeric model labels.

The storage/API tests use an in-memory collection substitute. They verify the
API contract and persistence calls, not connectivity to a deployed MongoDB
instance, ESP32 device, Member 1 service, or agricultural field site.
