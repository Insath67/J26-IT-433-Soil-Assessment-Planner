
import { useLocation, useNavigate } from "react-router-dom";
import { assessFertility } from "../services/fertility";
import { mockSensorData } from "../services/mockSensorData";

export default function IoTFertility() {
  const location = useLocation();
  const navigate = useNavigate();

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
    {
      name: "Nitrogen (N)",
      value: sensorData.nitrogen,
      unit: "mg/kg",
    },
    {
      name: "Phosphorus (P)",
      value: sensorData.phosphorus,
      unit: "mg/kg",
    },
    {
      name: "Potassium (K)",
      value: sensorData.potassium,
      unit: "mg/kg",
    },
    {
      name: "Soil pH",
      value: sensorData.ph,
      unit: "",
    },
  ];

  return (
    <div style={{ padding: 30 }}>
      <h1>Soil Fertility Assessment</h1>

      <p>
        IoT and Machine Learning-Based Soil Health Analysis
      </p>

      <p style={{ color: isMock ? "#d97706" : "#16a34a" }}>
        {isMock
          ? "TEST MODE — Simulated Sensor Readings"
          : "ESP32 Sensor Readings"}
      </p>

      <h2>Received Sensor Readings</h2>

      <div
        style={{
          display: "grid",
          gridTemplateColumns:
            "repeat(auto-fit, minmax(180px, 1fr))",
          gap: 20,
        }}
      >
        {readings.map((item) => (
          <div
            key={item.name}
            style={{
              padding: 20,
              border: "1px solid #9ca3af",
              borderRadius: 12,
            }}
          >
            <p>{item.name}</p>

            <h2>
              {item.value} {item.unit}
            </h2>
          </div>
        ))}
      </div>

      <div
        style={{
          marginTop: 25,
          padding: 25,
          border: "1px solid #9ca3af",
          borderRadius: 12,
        }}
      >
        <h2>Rule-Based Fertility Assessment</h2>

        <h1 style={{ color: colors[fertility.level] }}>
          {fertility.level}
        </h1>

        <p>Fertility Score: {fertility.score} / 100</p>

        <progress
          value={fertility.score}
          max={100}
          style={{ width: "100%" }}
        />

        <p>Prototype fertility calculation.</p>
      </div>

      <div
        style={{
          marginTop: 25,
          padding: 25,
          border: "1px solid #9ca3af",
          borderRadius: 12,
        }}
      >
        <h2>ML-Based Fertility Prediction</h2>

{/* Nutrient Status Analysis */}

<div
  style={{
    marginTop: 25,
    padding: 25,
    border: "1px solid #9ca3af",
    borderRadius: 12,
  }}
>
  <h2>Nutrient Status Analysis</h2>

  <p>
    Comparison against prototype soil reference ranges.
  </p>

  <div style={{ overflowX: "auto" }}>
    <table
      style={{
        width: "100%",
        borderCollapse: "collapse",
        marginTop: 20,
      }}
    >
      <thead>
        <tr>
          {[
            "Parameter",
            "Reading",
            "Reference Range",
            "Status",
            "Score",
          ].map((heading) => (
            <th
              key={heading}
              style={{
                padding: 12,
                textAlign: "left",
                borderBottom: "1px solid #9ca3af",
              }}
            >
              {heading}
            </th>
          ))}
        </tr>
      </thead>

      <tbody>
        {fertility.nutrientAnalysis.map((item) => (
          <tr key={item.parameter}>
            <td style={{ padding: 12 }}>
              {item.name}
            </td>

            <td style={{ padding: 12 }}>
              {item.value} {item.unit}
            </td>

            <td style={{ padding: 12 }}>
              {item.minimum} - {item.maximum}
            </td>

            <td
              style={{
                padding: 12,
                fontWeight: 600,
                color:
                  item.status === "Suitable"
                    ? "#16a34a"
                    : item.status === "Excess"
                    ? "#d97706"
                    : "#dc2626",
              }}
            >
              {item.status}
            </td>

            <td style={{ padding: 12 }}>
              {item.score}/100
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  </div>
</div>

{/* Limiting Parameter Analysis */}

<div
  style={{
    marginTop: 25,
    padding: 25,
    border: "1px solid #9ca3af",
    borderRadius: 12,
  }}
>
  <h2>Limiting Parameter Analysis</h2>

  <h3 style={{ marginTop: 15 }}>
    Nutrient Deficiencies
  </h3>

  <p>
    {fertility.deficiencies.length > 0
      ? fertility.deficiencies.join(", ")
      : "No deficiencies identified"}
  </p>

  <h3 style={{ marginTop: 15 }}>
    Nutrient Excesses
  </h3>

  <p>
    {fertility.excesses.length > 0
      ? fertility.excesses.join(", ")
      : "No excess levels identified"}
  </p>

  <h3 style={{ marginTop: 15 }}>
    Limiting Parameters
  </h3>

  <p>
    {fertility.limitingParameters.length > 0
      ? fertility.limitingParameters.join(", ")
      : "No limiting parameters identified"}
  </p>

  <p style={{ marginTop: 15 }}>
    {fertility.message}
  </p>

  <small>
    Research prototype. Reference ranges require
    agricultural validation.
  </small>
</div>

        <p>Model training pending.</p>
      </div>

      <div
        style={{
          marginTop: 25,
          padding: 25,
          border: "1px solid #9ca3af",
          borderRadius: 12,
        }}
      >
        <h2>Smart Irrigation Prediction</h2>
        <p>Model training pending.</p>
      </div>

      <button
        style={{ marginTop: 20 }}
        onClick={() => navigate("/soil-scan")}
      >
        Back to Soil Scan
      </button>
    </div>
  );
}
