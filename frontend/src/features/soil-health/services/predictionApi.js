const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "").replace(/\/api$/, "");

const API_URL = `${API_BASE}/api/soil-health`;

async function request(endpoint, data = null) {
  const response = await fetch(
    `${API_URL}${endpoint}`,
    {
      method: data === null ? "GET" : "POST",
      headers: {
        "Content-Type": "application/json",
      },
      ...(data !== null && {
        body: JSON.stringify(data),
      }),
    }
  );

  if (!response.ok) {
    throw new Error(
      `Prediction API failed: ${response.status}`
    );
  }

  return response.json();
}

// Fertility prediction
export function predictFertility(data) {
  return request("/predict/fertility", data);
}

// Irrigation prediction
export function predictIrrigation(data) {
  return request("/predict/irrigation", data);
}

// Combined prediction
export function predictCombined(data) {
  return request("/predict/combined", data);
}

// Global SHAP explanation
export function getGlobalExplanation() {
  return request("/explain/global");
}