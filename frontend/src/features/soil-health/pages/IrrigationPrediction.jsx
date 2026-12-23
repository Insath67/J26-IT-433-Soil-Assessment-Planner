import { useState } from "react";

import { predictIrrigation } from "../services/predictionApi";

const trainingRanges = {
  moisture: "0–82%",
  temperature: "12–25 °C",
};

function IrrigationResult({ result }) {
  if (!result) return null;

  if (result.error || result.status === "error") {
    return (
      <div className="subpage-card" role="alert">
        <h2>Prediction failed</h2>
        <p>{result.error || result.message}</p>
      </div>
    );
  }

  if (result.status === "out_of_distribution") {
    return (
      <div
        className="subpage-card"
        role="status"
        style={{ borderColor: "#d97706" }}
      >
        <h2 style={{ color: "#d97706" }}>
          Outside model training range
        </h2>
        <p>
          The model withheld a prediction because one or more readings
          are outside its supported training range.
        </p>
        {result.warnings?.map((warning) => (
          <p key={warning}>{warning}</p>
        ))}
        <small>
          Validation status: {result.validation_status || "Research prototype"}
        </small>
      </div>
    );
  }

  if (result.predicted_class == null) {
    return (
      <div className="subpage-card" role="status">
        <h2>Prediction unavailable</h2>
        <p>{result.message || "The model did not return an irrigation status."}</p>
      </div>
    );
  }

  const isOn = String(result.predicted_class) === "1";
  const isOff = String(result.predicted_class) === "0";
  const label = isOn
    ? "Irrigation ON"
    : isOff
      ? "Irrigation OFF"
      : `Unknown model class ${result.predicted_class}`;
  const statusColor = isOn ? "#16a34a" : isOff ? "#d97706" : "inherit";

  return (
    <div className="subpage-card" role="status" aria-live="polite">
      <p className="site-eyebrow">IRRIGATION PREDICTION</p>
      <h2 style={{ color: statusColor }}>{label}</h2>
      {result.model && <p>Model: {result.model}</p>}
      {Number.isFinite(result.model_probability) && (
        <p>
          Model probability: {(result.model_probability * 100).toFixed(2)}%
        </p>
      )}
      <small role="note">
        Research prediction only. Labels use your requested mapping (0 = OFF,
        1 = ON); field performance is not validated, and this page does not
        control a pump.
      </small>
    </div>
  );
}

export default function IrrigationPrediction() {
  const [moisture, setMoisture] = useState("");
  const [temperature, setTemperature] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setResult(null);

    const soilMoisture = Number(moisture);
    const soilTemperature = Number(temperature);

    if (
      !Number.isFinite(soilMoisture) ||
      soilMoisture < 0 ||
      soilMoisture > 100 ||
      !Number.isFinite(soilTemperature)
    ) {
      setError("Enter a valid moisture percentage and soil temperature.");
      return;
    }

    setLoading(true);
    try {
      const prediction = await predictIrrigation({
        soil_moisture: soilMoisture,
        soil_temperature: soilTemperature,
      });
      setResult(prediction);
    } catch (predictionError) {
      setError(
        predictionError.message || "Could not get an irrigation prediction.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="subpage-container">
      <header className="subpage-header">
        <p className="site-eyebrow">SOIL HEALTH RESEARCH</p>
        <h1 className="page-title">Smart Irrigation Model</h1>
        <p className="page-subtitle">
          Enter soil sensor measurements to predict whether irrigation is ON
          or OFF.
        </p>
      </header>

      <form className="subpage-card" onSubmit={handleSubmit}>
        <h2>Sensor measurements</h2>
        <p>
          The model uses soil moisture and soil temperature. Training data
          ranges are {trainingRanges.moisture} moisture and{" "}
          {trainingRanges.temperature} temperature; readings outside those
          ranges will not receive a prediction.
        </p>

        <div className="form-grid">
          <div className="form-group">
            <label className="form-label" htmlFor="soil-moisture">
              Soil moisture (%)
            </label>
            <input
              className="form-input"
              id="soil-moisture"
              name="soil_moisture"
              type="number"
              min="0"
              max="100"
              step="any"
              required
              value={moisture}
              onChange={(event) => setMoisture(event.target.value)}
              placeholder="e.g. 46"
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="soil-temperature">
              Soil temperature (°C)
            </label>
            <input
              className="form-input"
              id="soil-temperature"
              name="soil_temperature"
              type="number"
              step="any"
              required
              value={temperature}
              onChange={(event) => setTemperature(event.target.value)}
              placeholder="e.g. 20"
            />
          </div>
        </div>

        {error && (
          <p role="alert" style={{ color: "#dc2626", marginTop: 16 }}>
            {error}
          </p>
        )}

        <button
          className="primary-btn"
          type="submit"
          disabled={loading}
          style={{ marginTop: 20 }}
        >
          {loading ? "Checking irrigation..." : "Check irrigation status"}
        </button>
      </form>

      {result && (
        <div style={{ marginTop: 24 }}>
          <IrrigationResult result={result} />
        </div>
      )}
    </div>
  );
}
