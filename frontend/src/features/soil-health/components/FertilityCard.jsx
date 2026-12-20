import { Sprout } from "lucide-react";

function FertilityCard({ sample }) {
  const score = sample.fertilityScore;
  const status = sample.fertility || "Not assessed";
  const scoreAvailable = Number.isFinite(score);
  const measurements = [
    ["Nitrogen", sample.nitrogen, "mg/kg"],
    ["Phosphorus", sample.phosphorus, "mg/kg"],
    ["Potassium", sample.potassium, "mg/kg"],
    ["Soil pH", sample.ph, ""],
  ];

  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - ((scoreAvailable ? score : 0) / 100) * circumference;

  return (
    <div className="fertility-hero-card">
      <div className="fertility-main-content">
        <div className="fertility-score-box">
          <div className="circular-gauge-wrap">
            <svg className="circular-gauge-svg" width="110" height="110" viewBox="0 0 110 110">
              <circle className="gauge-bg" cx="55" cy="55" r={radius} strokeWidth="9" />
              <circle
                className="gauge-progress"
                cx="55"
                cy="55"
                r={radius}
                strokeWidth="9"
                strokeDasharray={circumference}
                strokeDashoffset={strokeDashoffset}
                strokeLinecap="round"
              />
            </svg>
            <div className="gauge-score-inner">
              <span className="gauge-number">{scoreAvailable ? score : "—"}</span>
              <span className="gauge-denom">/ 100</span>
            </div>
          </div>
          <span className={`fertility-pill pill-${status.toLowerCase().replace(/\s+/g, "-")}`}>
            <Sprout size={14} />
            {status}
          </span>
        </div>

        <div className="fertility-details">
          <div className="fertility-header-row">
            <span className="sample-tag-ref">Sample: {sample.sampleId}</span>
          </div>
          <h3 className="fertility-heading">Prototype fertility assessment</h3>
          <p className="fertility-description">
            This score uses prototype reference rules and has not been validated in agricultural field conditions.
          </p>
          <div className="fertility-submetrics">
            {measurements.map(([name, value, unit]) => (
              <div className="submetric-item" key={name}>
                <div className="submetric-label">
                  <span>{name}</span>
                  <strong>
                    {Number.isFinite(value) ? `${value}${unit ? ` ${unit}` : ""}` : "Not recorded"}
                  </strong>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default FertilityCard;
