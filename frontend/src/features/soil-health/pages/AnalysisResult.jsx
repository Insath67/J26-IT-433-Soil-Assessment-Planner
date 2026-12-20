import { useEffect, useState } from "react";
import { useParams, Link, useNavigate, useLocation } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Layers,
  Sprout,
  MapPin,
  FileDown,
  Printer,
  LayoutDashboard,
  History as HistoryIcon,
} from "lucide-react";
import { getSampleById, setActiveSample } from "../services/soilStorage";
import { downloadSoilReportPdf, printSoilReport } from "../services/pdfGenerator";

function AnalysisResult() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const prediction = location.state?.soilTypePrediction ?? null;
  const [loadResult, setLoadResult] = useState({
    id: null,
    sample: null,
    error: "",
  });

  useEffect(() => {
    let active = true;

    getSampleById(id)
      .then(record => {
        if (active) setLoadResult({ id, sample: record, error: "" });
      })
      .catch(() => {
        if (active) {
          setLoadResult({
            id,
            sample: null,
            error: "Could not load this soil sample from the database.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [id]);

  if (loadResult.id === id && loadResult.error) {
    return <div className="subpage-container"><p role="alert">{loadResult.error}</p><Link to="/soil-health/history">Back to history</Link></div>;
  }

  if (loadResult.id !== id || !loadResult.sample) {
    return <div className="subpage-container" aria-live="polite">Loading soil sample…</div>;
  }

  const sample = loadResult.sample;
  const handleDownloadPdf = () => {
    downloadSoilReportPdf(sample);
  };

  const handleSetDashboardActive = () => {
    setActiveSample(sample.sampleId);
    navigate("/soil-health");
  };

  const score = sample.fertilityScore ?? null;
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - ((score ?? 0) / 100) * circumference;

  return (
    <div className="subpage-container">
      {/* Navigation breadcrumb */}
      <div style={{ marginBottom: "18px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Link to="/soil-health" className="view-more-link" style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <ArrowLeft size={16} />
          <span>Back to Soil Dashboard</span>
        </Link>
        <Link to="/soil-health/history" className="view-more-link" style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <HistoryIcon size={15} />
          <span>View All Saved Samples</span>
        </Link>
      </div>

      <div className="page-header">
        <div>
          <div className="header-badge-row">
            <span className="live-status-pill">
              <span className="status-dot"></span>
              Research Prototype
            </span>
            <span className="agro-zone-tag">Sample: {sample.sampleId}</span>
          </div>
          <h1 className="page-title">Soil Analysis Report</h1>
          <p className="page-subtitle">
            Recorded measurements and optional model estimates for sample #{sample.sampleId}.
          </p>
        </div>

        <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <button 
            className="secondary-btn" 
            onClick={printSoilReport}
            title="Open printable document preview"
          >
            <Printer size={16} />
            <span>Print Report</span>
          </button>

          <button 
            className="primary-btn" 
            onClick={handleDownloadPdf}
            title="Open the report for printing or saving as PDF"
          >
            <FileDown size={16} />
            <span>Print / Save as PDF</span>
          </button>
        </div>
      </div>

      {/* Saved Sample Details */}
      <div className="sample-card-glass" style={{ marginBottom: "24px" }}>
        <div className="sample-grid">
          <div className="sample-meta-cell">
            <span className="meta-label">Sample ID</span>
            <span className="sample-badge-id">{sample.sampleId}</span>
            <span className="meta-sub">Recorded: {sample.date || "Not available"}</span>
          </div>
          <div className="sample-meta-cell">
            <span className="meta-label">Origin & Zone</span>
            <div className="meta-value-row">
              <MapPin size={16} className="text-dark-green" />
              <strong className="meta-value">{sample.location || "Not provided"}</strong>
            </div>
            <span className="meta-sub">{sample.district || "Not provided"}</span>
          </div>
          <div className="sample-meta-cell">
            <span className="meta-label">Texture Class</span>
            <div className="meta-value-row">
              <Layers size={16} className="text-light-green" />
              <strong className="meta-value">{sample.soilType || sample.soilColor || "Not provided"}</strong>
            </div>
            <span className="meta-sub">Depth: {sample.samplingDepth || "Not provided"}</span>
          </div>
          <div className="sample-meta-cell">
            <span className="meta-label">Status</span>
            <div className="meta-value-row">
              <CheckCircle2 size={16} className="text-light-green" />
              <strong className="meta-value">Record loaded</strong>
            </div>
            <span className="meta-sub">Confidence: {sample.confidence || "Not provided"}</span>
          </div>
        </div>
      </div>

      {/* NEW: ML Soil Nutrient Prediction Results */}

{prediction && (
  <section
    className="dashboard-section"
    style={{ marginBottom: "28px" }}
  >
    <h2 className="section-title">
      ML Soil Nutrient Estimation
    </h2>

    <p className="section-desc">
      Selected Soil Type: {prediction.soil_type}
    </p>

    <div
      className="form-grid"
      style={{ marginTop: "20px" }}
    >
      {[
        ["Nitrogen (N)", prediction.nitrogen, "mg/kg"],
        ["Phosphorus (P)", prediction.phosphorus, "mg/kg"],
        ["Potassium (K)", prediction.potassium, "mg/kg"],
        ["Soil pH", prediction.ph, ""],
      ].map(([label, value, unit]) => (
        <div className="subpage-card" key={label}>
          <h3>{label}</h3>
          <h2>
            {value} {unit}
          </h2>
          <p>Estimated from dataset</p>
        </div>
      ))}
    </div>

    {prediction.warning && (
      <p
        style={{
          marginTop: "16px",
          fontSize: "13px",
          color: "#b45309",
        }}
      >
        {prediction.warning}
      </p>
    )}
  </section>
)}

      {/* Fertility Hero Card */}
      <div className="fertility-hero-card" style={{ marginBottom: "28px" }}>
        <div className="fertility-main-content">
          {/* Score Gauge */}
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
                <span className="gauge-number">{score ?? "—"}</span>
                <span className="gauge-denom">/ 100</span>
              </div>
            </div>
            <span className={`fertility-pill pill-${(sample.fertility || "unknown").toLowerCase()}`}>
              <Sprout size={14} />
              {sample.fertility || "Unavailable"} Fertility
            </span>
          </div>

          {/* Details & Submetrics */}
          <div className="fertility-details">
            <h3 className="fertility-heading">Soil Fertility Classification</h3>
            <p className="fertility-description">
                {sample.fertility
                  ? `This sample has a ${sample.fertility.toLowerCase()} prototype fertility rating based on its N, P, K and pH measurements.`
                  : "A fertility rating is unavailable until all required N, P, K and pH measurements are recorded."}
            </p>
            <div className="fertility-submetrics">
              <div className="submetric-item">
                <div className="submetric-label">
                  <span>Nitrogen ({sample.nitrogen} mg/kg)</span>
                  <strong>{sample.nutrientStatus?.nitrogen || "Not assessed"}</strong>
                </div>
              </div>
              <div className="submetric-item">
                <div className="submetric-label">
                  <span>Phosphorus ({sample.phosphorus} mg/kg)</span>
                  <strong>{sample.nutrientStatus?.phosphorus || "Not assessed"}</strong>
                </div>
              </div>
              <div className="submetric-item">
                <div className="submetric-label">
                  <span>Potassium ({sample.potassium} mg/kg)</span>
                  <strong>{sample.nutrientStatus?.potassium || "Not assessed"}</strong>
                </div>
              </div>
            </div>
          </div>

        </div>
      </div>

      {/* Action footer */}
      <div className="dashboard-actions-panel">
        <div className="action-panel-text">
          <h3>Set {sample.sampleId} as Active Dashboard Specimen?</h3>
          <p>Load this saved sample into the dashboard to review its recorded measurements and prototype status.</p>
        </div>
        <div className="action-buttons-group">
          <button 
            type="button" 
            className="primary-btn"
            onClick={handleSetDashboardActive}
          >
            <LayoutDashboard size={16} />
            <span>View in Main Dashboard</span>
          </button>
          <button 
            type="button" 
            className="secondary-btn"
            onClick={handleDownloadPdf}
          >
            <FileDown size={16} />
            <span>Print / Save as PDF</span>
          </button>
        </div>
        <div>
          <h3>Soil Fertility Level</h3>
          <h2>{sample.fertility || "Not assessed"}</h2>
          <p>Prototype fertility score: {score ?? "Unavailable"}</p>
        </div>
      </div>
    </div>
  );
}

export default AnalysisResult;