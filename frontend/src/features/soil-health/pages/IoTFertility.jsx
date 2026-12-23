
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { assessFertility } from "../services/fertility";
import { mockSensorData } from "../services/mockSensorData";

import {
  predictFertility,
  predictIrrigation,
  getGlobalExplanation,
} from "../services/predictionApi";

const panel = {
  marginTop: 25,
  padding: 25,
  border: "1px solid #9ca3af",
  borderRadius: 12,
};

function PredictionResult({ result, isIrrigation = false }) {
  if (!result) return <p>No prediction available.</p>;

  if (result.error || result.status === "error") {
    return <p>{result.error || result.message}</p>;
  }

  if (result.status === "out_of_distribution") {
  return (
    <div
      style={{
        padding: 20,
        marginTop: 15,
        border: "1px solid #f59e0b",
        borderRadius: 10,
        background: "rgba(245, 158, 11, 0.08)",
      }}
    >
      <h3 style={{ color: "#f59e0b" }}>
        ⚠ Outside Model Training Range
      </h3>

      <p>
        Prediction withheld because the sensor readings
        are outside the model's supported training range.
      </p>

      {Array.isArray(result.warnings) &&
        result.warnings.map((warning, index) => (
          <p
            key={index}
            style={{
              color: "#f59e0b",
              marginTop: 10,
            }}
          >
            • {warning}
          </p>
        ))}

      <p style={{ marginTop: 15 }}>
        Additional representative training data and
        agricultural validation are required.
      </p>

      <small>
        Validation Status:{" "}
        {result.validation_status || "Research prototype"}
      </small>
    </div>
  );
}

if (result.predicted_class == null) {
  return <p>{result.message || "Prediction unavailable."}</p>;
}

const className = isIrrigation
  ? String(result.predicted_class) === "0"
    ? "Irrigation OFF"
    : String(result.predicted_class) === "1"
      ? "Irrigation ON"
      : `Unmapped model class ${result.predicted_class}`
  : result.predicted_class_name ||
    `Unmapped model class ${result.predicted_class}`;

  return (
    <>
      <p>Model: {result.model}</p>

    <h3 style={{ color: isIrrigation
      ? String(result.predicted_class) === "1" ? "#22c55e"
        : String(result.predicted_class) === "0" ? "#f59e0b" : undefined
      : undefined }}>
      {isIrrigation ? "Irrigation Status" : "Predicted Class"}: {className}
    </h3>
    {!result.class_mapping_verified && (
      <p role="note">
        The model class label has not been validated against its training data.
      </p>
    )}

      <p>
        Model Probability:{" "}
        {Number.isFinite(result.model_probability)
          ? `${(result.model_probability * 100).toFixed(2)}%`
          : "Unavailable"}
      </p>

      <p>
        SHAP Additivity:{" "}
        {result.additivity_verified === true
          ? "Verified"
          : "Not verified"}
      </p>

      <h3>Individual Prediction Explanation</h3>

      <small>
        Explanation scale: {result.explanation_scale}
      </small>

      {result.feature_contributions?.map((item) => (
        <div
          key={item.feature}
          style={{
            padding: 12,
            marginTop: 10,
            border: "1px solid #9ca3af",
            borderRadius: 8,
          }}
        >
          <strong>{item.name || item.feature}</strong>

          <p>Sensor Reading: {item.reading}</p>

          <p>
            SHAP Value:{" "}
            {Number(item.shap_value).toFixed(4)}
          </p>

          <p>{item.direction}</p>
        </div>
      ))}
    </>
  );
}

function GlobalImportance({ title, data }) {
  if (!data?.feature_importance) return null;

  return (
    <div style={panel}>
      <h2>{title}</h2>

      <p>
        Most Influential Feature:{" "}
        <strong>{data.most_influential_feature}</strong>
      </p>

      {data.feature_importance.map((item) => (
        <div
          key={item.feature}
          style={{ marginTop: 18 }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
            }}
          >
            <strong>{item.feature}</strong>

            <span>
              {Number(item.relative_importance_pct).toFixed(2)}%
            </span>
          </div>

          <div
            style={{
              background: "#d1d5db",
              height: 12,
              borderRadius: 8,
              marginTop: 6,
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${Math.min(
                  100,
                  Math.max(0, item.relative_importance_pct)
                )}%`,
                height: "100%",
                background: "#16a34a",
                borderRadius: 8,
              }}
            />
          </div>
        </div>
      ))}

      <p style={{ marginTop: 15 }}>
        <small>
          Global SHAP importance describes model behaviour
          across analysed samples, not causal effects.
        </small>
      </p>
    </div>
  );
}

export default function IoTFertility() {
  const location = useLocation();
  const navigate = useNavigate();

  const [mlFertility, setMlFertility] = useState(null);
  const [irrigation, setIrrigation] = useState(null);
  const [globalShap, setGlobalShap] = useState(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const isTestMode =
    import.meta.env.DEV &&
    new URLSearchParams(location.search).get("test") === "true";

  const sensorData =
    location.state?.sensorData ??
    (isTestMode ? mockSensorData : null);

  const isMock = sensorData?.source === "mock";

  const requiredFields = [
    "ph",
    "nitrogen",
    "phosphorus",
    "potassium",
  ];

  const validData =
    sensorData &&
    requiredFields.every(
      (key) =>
        typeof sensorData[key] === "number" &&
        Number.isFinite(sensorData[key]) &&
        sensorData[key] >= 0
    ) &&
    sensorData.ph <= 14 &&
    (
      (isMock && isTestMode) ||
      (
        sensorData.source === "esp32" &&
        sensorData.connected === true
      )
    );

  const validIrrigation =
    validData &&
    Number.isFinite(sensorData.moisture) &&
    sensorData.moisture >= 0 &&
    sensorData.moisture <= 100 &&
    Number.isFinite(sensorData.temperature);

  useEffect(() => {
    let active = true;

    if (!validData) return;

    async function loadPredictions() {
      setLoading(true);
      setError("");

      const tasks = [
        predictFertility({
          nitrogen: sensorData.nitrogen,
          phosphorus: sensorData.phosphorus,
          potassium: sensorData.potassium,
          ph: sensorData.ph,
        }),

        validIrrigation
          ? predictIrrigation({
              soil_moisture: sensorData.moisture,
              soil_temperature: sensorData.temperature,
            })
          : Promise.resolve(null),

        getGlobalExplanation(),
      ];

      const results = await Promise.allSettled(tasks);

      if (!active) return;

      const [fertilityResult, irrigationResult, globalResult] =
        results;

      if (fertilityResult.status === "fulfilled") {
        setMlFertility(fertilityResult.value);
      } else {
        setMlFertility({
          error: fertilityResult.reason?.message ||
            "Fertility prediction failed.",
        });
      }

      if (irrigationResult.status === "fulfilled") {
        setIrrigation(irrigationResult.value);
      } else {
        setIrrigation({
          error: irrigationResult.reason?.message ||
            "Irrigation prediction failed.",
        });
      }

      if (globalResult.status === "fulfilled") {
        setGlobalShap(globalResult.value);
      } else {
        setError("Global SHAP report could not be loaded.");
      }

      setLoading(false);
    }

    loadPredictions();

    return () => {
      active = false;
    };
  }, [sensorData, validData, validIrrigation]);

  if (!validData) {
    return (
      <div className="subpage-container">
        <h1>Soil Fertility Assessment</h1>

        <p>Waiting for valid IoT sensor readings.</p>

        <button onClick={() => navigate("/soil-scan")}>
          Go to Soil Scan
        </button>

        {import.meta.env.DEV && (
          <button
            onClick={() =>
              navigate("/soil-health/iot-analysis?test=true")
            }
          >
            Test with Sample Data
          </button>
        )}
      </div>
    );
  }

  const fertility = assessFertility({
    nitrogen: sensorData.nitrogen,
    phosphorus: sensorData.phosphorus,
    potassium: sensorData.potassium,
    ph: sensorData.ph,
  });

  const colors = {
    Low: "#dc2626",
    Medium: "#d97706",
    High: "#16a34a",
  };

  const readings = [
    ["Nitrogen (N)", sensorData.nitrogen, "mg/kg"],
    ["Phosphorus (P)", sensorData.phosphorus, "mg/kg"],
    ["Potassium (K)", sensorData.potassium, "mg/kg"],
    ["Soil pH", sensorData.ph, ""],
    ["Soil Moisture", sensorData.moisture, "%"],
    ["Soil Temperature", sensorData.temperature, "°C"],
  ];

  return (
    <div className="subpage-container">
      <h1>Intelligent Soil Health Assessment</h1>

      <p>
        IoT-based fertility assessment, machine learning
        predictions and explainable AI.
      </p>

      <div style={panel}>
        <strong>
          Data Source:{" "}
          {isMock ? "Simulated Test Data" : "ESP32 IoT Device"}
        </strong>

        {isMock && (
          <p style={{ color: "#d97706" }}>
            Development test mode — not live sensor readings.
          </p>
        )}
      </div>

      <div style={panel}>
        <h2>IoT Sensor Readings</h2>

        <div
          style={{
            display: "grid",
            gridTemplateColumns:
              "repeat(auto-fit, minmax(150px, 1fr))",
            gap: 15,
          }}
        >
          {readings.map(([name, value, unit]) => (
            <div
              key={name}
              style={{
                border: "1px solid #9ca3af",
                borderRadius: 10,
                padding: 18,
              }}
            >
              <p>{name}</p>

              <h3>
                {Number.isFinite(value)
                  ? `${value} ${unit}`
                  : "Unavailable"}
              </h3>
            </div>
          ))}
        </div>
      </div>

      <div style={panel}>
        <h2>01. Rule-Based Fertility Assessment</h2>

        <h2 style={{ color: colors[fertility.level] }}>
          {fertility.level}
        </h2>

        <h3>Fertility Score: {fertility.score}/100</h3>

        <p>{fertility.message}</p>

        <small>
          Prototype threshold rules only; these results are not field validated.
        </small>
      </div>

      <p role="note">
        The rule-based assessment uses prototype reference rules. The ML model predicts its own training labels.
        Because those labels and field performance are not yet verified, the two results are shown separately
        and should not be treated as interchangeable.
      </p>

      <div style={panel}>
        <h2>02. ML Fertility Prediction</h2>

        {loading ? (
          <p>Analysing soil fertility...</p>
        ) : (
          <PredictionResult result={mlFertility} />
        )}
      </div>

      <div style={panel}>
        <h2>03. Smart Irrigation Prediction</h2>

        {!validIrrigation ? (
          <p>Valid moisture and temperature readings required.</p>
        ) : loading ? (
          <p>Analysing irrigation requirements...</p>
        ) : (
          <PredictionResult result={irrigation} isIrrigation />
        )}

        <small>
          Research prediction only. Does not control the pump.
        </small>
      </div>

      <GlobalImportance
        title="04. Global SHAP – Soil Fertility"
        data={globalShap?.fertility}
      />

      <GlobalImportance
        title="05. Global SHAP – Smart Irrigation"
        data={globalShap?.irrigation_v2 ?? globalShap?.irrigation}
      />

      {error && <p style={{ color: "#dc2626" }}>{error}</p>}

      <button
        style={{ marginTop: 20 }}
        onClick={() => navigate("/soil-scan")}
      >
        Back to Soil Scan
      </button>
    </div>
  );
}
