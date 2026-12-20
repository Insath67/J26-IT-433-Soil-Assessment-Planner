function SensorCard({
  name,
  value,
  unit,
  status,
  icon,
  chemicalSymbol,
  statusType
}) {
  // Normalize status styling class
  const normalizedStatus = (statusType || status || "").toLowerCase();
  const isUnknown = !normalizedStatus || normalizedStatus === "not assessed";
  const isDeficient = normalizedStatus.includes("deficient") || normalizedStatus.includes("low");
  const isHigh = normalizedStatus.includes("high") || normalizedStatus.includes("excess");

  const badgeClass = isUnknown
    ? "status-badge-neutral"
    : isDeficient
    ? "status-badge-deficient" 
    : isHigh 
    ? "status-badge-high" 
    : "status-badge-optimal";

  return (
    <div className="sensor-card">
      <div className="sensor-card-top">
        <div className="sensor-title-group">
          {chemicalSymbol && <span className="chemical-symbol">{chemicalSymbol}</span>}
          <h4 className="sensor-name">{name}</h4>
        </div>

        {icon && (
          <div className="sensor-icon-wrapper">
            {icon}
          </div>
        )}
      </div>

      <div className="sensor-value-row">
        <div className="sensor-value-wrap">
          <span className="sensor-value">
            {Number.isFinite(value) ? value : "Not recorded"}
          </span>
          {unit && <span className="sensor-unit">{unit}</span>}
        </div>

        {status && (
          <span className={`sensor-status-badge ${badgeClass}`}>
            <span className="status-dot"></span>
            {status}
          </span>
        )}
      </div>

    </div>
  );
}

export default SensorCard;