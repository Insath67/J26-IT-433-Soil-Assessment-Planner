# Shared FastAPI backend

Python 3.12. Run commands inside this folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs. Health: http://127.0.0.1:8000/api/health.

`app/main.py` creates one FastAPI app and registers each member's APIRouter. Features own their routes, business logic, model files and README. `app/shared` is reserved for common infrastructure. Do not create four separate FastAPI app instances.

The supplied Flask crop API was migrated to FastAPI. Its inference logic is in `app/features/crop_finder/service.py`, HTTP routes in `router.py`, model files in `models/`, and synthetic CSV in `data/`. The original pickle is kept for reference and is not deserialized by the API.

## Endpoints

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/api/health` | Shared health |
| GET | `/api/soil-scan/status` | Soil Scan model status |
| GET | `/api/soil-scan/sensor-data` | Clearly marked demo sensor readings |
| POST | `/api/soil-scan/predict` | Existing image-only EfficientNetB0 prediction |
| POST | `/api/soil-scan/predict-multimodal` | Image prediction + validated sensor inputs; fusion is not trained |
| GET | `/api/soil-health/status` | Explicit not-implemented status |
| GET | `/api/crop-finder/health` | Crop model/weather configuration |
| GET | `/api/crop-finder/metadata` | Features, samples, labels and ranges |
| POST | `/api/crop-finder/predict` | Prediction + SHAP |
| GET | `/api/fertilizer-guide/status` | Explicit not-implemented status |
| POST | `/api/auth/register` | Register a normal user account |
| POST | `/api/auth/login` | Sign in and issue an access token + refresh cookie |
| POST | `/api/auth/refresh` | Rotate the refresh token and issue a new access token |
| POST | `/api/auth/logout` | Revoke the refresh-token family and clear the cookie |
| GET | `/api/auth/me` | Return the authenticated user's profile |

Install requirements before starting, because the crop model loads when this app imports. MongoDB is required at startup for soil data and authentication.

## Live weather

Copy `.env.example` to `.env`, set `MONGODB_URI`, and generate a private `AUTH_JWT_SECRET` of at least 32 characters. Keep `AUTH_COOKIE_SECURE=true` in HTTPS deployments; set it to `false` only for local HTTP development. `AUTH_COOKIE_SAMESITE=lax` is recommended for same-site deployments; cross-site deployments require `none` together with `AUTH_COOKIE_SECURE=true`. `FRONTEND_ORIGINS` is a comma-separated allowlist for production or cross-origin browser requests. `.env` is ignored by Git. Never copy a real key into the frontend.

Authentication is optional. Existing feature endpoints and ESP32 soil-sample ingestion remain public and do not require a farmer account. Public registration always assigns the `user` role. The API includes reusable role dependencies for future account-specific endpoints.

## Tests

`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`

The tests use FastAPI TestClient, the real supplied model and mocked external weather. They check all five crops and SHAP additivity, input validation, range warnings, metadata, missing API key and member routes. A fresh environment is required on each machine; do not copy `.venv` between folders/computers.

For the leader's backend-only repo, copy this folder's contents into that clone, excluding .venv, .env and __pycache__. Keep the existing .git directory.
