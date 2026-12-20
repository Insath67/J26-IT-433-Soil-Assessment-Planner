import { useState, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from 'react-i18next'
import {
  FlaskConical,
  Droplets,
  Thermometer,
  Zap,
  Leaf,
  MapPin,
  CalendarDays,
  Plus,
  Layers,
  CheckCircle,
  AlertCircle,
  ArrowRight,
  FileDown,
} from "lucide-react";

import SensorCard from "../components/SensorCard";
import FertilityCard from "../components/FertilityCard";
import { getActiveSample, getAllSamples, setActiveSample } from "../services/soilStorage";
import { downloadSoilReportPdf } from "../services/pdfGenerator";

function Dashboard() {
  const [soilData, setSoilData] = useState(null);
  const [allSamples, setAllSamples] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const { t } = useTranslation('soilHealth')

  const refreshData = useCallback(async () => {
    try {
      const samples = await getAllSamples();
      setAllSamples(samples);
      setSoilData(await getActiveSample(samples));
      setError("");
    } catch {
      setError("Could not load soil samples from the database.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(refreshData, 0);
    window.addEventListener("soil_data_updated", refreshData);
    window.addEventListener("soil_sample_changed", refreshData);

    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("soil_data_updated", refreshData);
      window.removeEventListener("soil_sample_changed", refreshData);
    };
  }, [refreshData]);

  const handleSelectSample = (e) => {
    const selectedId = e.target.value;
    setActiveSample(selectedId);
    setSoilData(allSamples.find(sample => sample.sampleId === selectedId) || null);
  };

  const handleDownloadPdf = () => {
    downloadSoilReportPdf(soilData);
  };

  // Nutrient status helpers
  if (loading) return <div className="dashboard-container" aria-live="polite">Loading saved soil samples…</div>;
  if (error) return <div className="dashboard-container"><p role="alert">{error}</p></div>;
  if (!soilData) {
    return (
      <div className="dashboard-container">
        <h1>{t('pages.dashboard')}</h1>
        <p>No saved soil samples are available yet.</p>
        <Link to="/soil-health/analysis" className="primary-btn">Create a sample</Link>
      </div>
    );
  }

  const nStatus = soilData.nutrientStatus?.nitrogen || "Not assessed";
  const pStatus = soilData.nutrientStatus?.phosphorus || "Not assessed";
  const kStatus = soilData.nutrientStatus?.potassium || "Not assessed";
  const phStatus = soilData.nutrientStatus?.ph || "Not assessed";

  return (
    <div className="dashboard-container">
      {/* Page Header */}
      <div className="page-header">
        <div className="header-titles">
          <div className="header-badge-row">
            <span className="live-status-pill">
              <span className="status-dot"></span>
              Saved Sample Data
            </span>
            <span className="agro-zone-tag">{soilData.district || "Zone not provided"}</span>
          </div>
          <h1 className="page-title">{t('pages.dashboard')}</h1>
          <p className="page-subtitle">
            Review measurements saved for the selected soil sample.
          </p>
        </div>

        <div className="header-actions">
          {/* Specimen Switcher */}
          <div className="specimen-selector-wrap" style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span style={{ fontSize: "12px", fontWeight: "600", color: "var(--text-muted)" }}>
              Active Specimen:
            </span>
            <select
              value={soilData.sampleId}
              onChange={handleSelectSample}
              className="form-select"
              style={{
                padding: "8px 14px",
                fontSize: "13px",
                fontWeight: "700",
                background: "var(--white)",
                border: "1px solid var(--green-light-300)",
                color: "var(--green-dark-800)",
                borderRadius: "var(--radius-md)",
                cursor: "pointer"
              }}
            >
              {allSamples.map((s) => (
                <option key={s.sampleId} value={s.sampleId}>
                  {s.sampleId} — {s.location} ({s.date})
                </option>
              ))}
            </select>
          </div>

          <button
  className="secondary-btn"
  onClick={handleDownloadPdf}
  title={t('common.downloadPdf')}
>
  <FileDown size={16} />
  <span>{t('common.downloadPdf')}</span>
</button>

          <Link to="/soil-health/analysis" className="primary-btn">
            <Plus size={17} strokeWidth={2.5} />
            <span>New Analysis</span>
          </Link>
        </div>
      </div>

      {/* Latest Soil Sample Specimen Card */}
      <section className="dashboard-section sample-section">
        <div className="section-header-compact">
          <div className="section-title-wrap">
            <Layers size={17} className="text-dark-green" />
            <h3 className="section-title">Active Soil Sample Specimen</h3>
          </div>
          <span className="specimen-status-chip">
            <CheckCircle size={13} />
            Database Record
          </span>
        </div>

        <div className="sample-card-glass">
          <div className="sample-grid">
            {/* Sample ID */}
            <div className="sample-meta-cell">
              <span className="meta-label">Sample ID</span>
              <div className="meta-value-row">
                <span className="sample-badge-id">{soilData.sampleId}</span>
              </div>
              <span className="meta-sub">Sample ID</span>
            </div>

            {/* Location */}
            <div className="sample-meta-cell">
              <span className="meta-label">Location / Agro-Zone</span>
              <div className="meta-value-row">
                <MapPin size={16} className="text-dark-green" />
                <strong className="meta-value">{soilData.location}</strong>
              </div>
              <span className="meta-sub">{soilData.regionDetails || soilData.district || "Not provided"}</span>
            </div>

            {/* Soil Classification */}
            <div className="sample-meta-cell">
              <span className="meta-label">Soil Classification</span>
              <div className="meta-value-row">
                <Leaf size={16} className="text-light-green" />
                <strong className="meta-value">{soilData.soilType || soilData.soilColor}</strong>
              </div>
              <span className="meta-sub">Depth: {soilData.samplingDepth || "Not provided"}</span>
            </div>

            {/* Timestamp */}
            <div className="sample-meta-cell">
              <span className="meta-label">Timestamp</span>
              <div className="meta-value-row">
                <CalendarDays size={16} className="text-dark-green" />
                <strong className="meta-value">{soilData.date}</strong>
              </div>
              <span className="meta-sub">{soilData.time} Local Ingestion</span>
            </div>
          </div>
        </div>
      </section>

      {/* Soil Measurements Grid */}
      <section className="dashboard-section">
        <div className="section-header">
          <div>
            <h2 className="section-title">Soil Measurements</h2>
            <p className="section-desc">
              Measurements recorded for this sample; missing values are not estimated.
            </p>
          </div>
          <span className="sensor-count-badge">Recorded measurements</span>
        </div>

        <div className="sensor-grid">
          <SensorCard
            name="Soil pH"
            chemicalSymbol="pH"
            value={soilData.ph}
            status={phStatus}
            icon={<FlaskConical size={20} />}
          />

          <SensorCard
            name="Nitrogen"
            chemicalSymbol="N"
            value={soilData.nitrogen}
            unit="mg/kg"
            status={nStatus}
            icon={<Leaf size={20} />}
          />

          <SensorCard
            name="Phosphorus"
            chemicalSymbol="P"
            value={soilData.phosphorus}
            unit="mg/kg"
            status={pStatus}
            icon={<Leaf size={20} />}
          />

          <SensorCard
            name="Potassium"
            chemicalSymbol="K"
            value={soilData.potassium}
            unit="mg/kg"
            status={kStatus}
            icon={<Leaf size={20} />}
          />

          <SensorCard
            name="Moisture"
            chemicalSymbol="H₂O"
            value={soilData.moisture}
            unit="%"
            status={soilData.nutrientStatus?.moisture || "Not assessed"}
            icon={<Droplets size={20} />}
          />

          <SensorCard
            name="Temperature"
            chemicalSymbol="°C"
            value={soilData.temperature}
            unit="°C"
            status={soilData.nutrientStatus?.temperature || "Not assessed"}
            icon={<Thermometer size={20} />}
          />

          <SensorCard
            name="Conductivity"
            chemicalSymbol="EC"
            value={soilData.ec}
            unit="mS/cm"
            status={soilData.nutrientStatus?.ec || "Not assessed"}
            icon={<Zap size={20} />}
          />
        </div>
      </section>

      {/* Fertility Assessment Card */}
      <section className="dashboard-section">
        <div className="section-header">
          <div>
            <h2 className="section-title">Fertility Assessment</h2>
            <p className="section-desc">
              Database-backed sample values and prototype assessment.
            </p>
          </div>
        </div>

        <FertilityCard sample={soilData} />
      </section>

      {/* Nutrient Benchmark Table */}
      <section className="dashboard-section">
        <div className="section-header">
          <div>
            <h2 className="section-title">Nutrient Status Summary</h2>
            <p className="section-desc">
              Prototype status rules only; agricultural reference ranges have not been validated.
            </p>
          </div>
        </div>

        <div className="table-card">
          <table className="custom-table">
            <thead>
              <tr>
                <th>Nutrient / Parameter</th>
                <th>Measured Reading</th>
                <th>Assessment basis</th>
                <th>Assessment Status</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>
                  <div className="table-nutrient-col">
                    <span className="nutrient-dot dot-n"></span>
                    <div>
                      <strong>Nitrogen (N)</strong>
                      <span className="sub-label">Essential for vegetative growth</span>
                    </div>
                  </div>
                </td>
                <td>
                  <span className="table-value">{soilData.nitrogen} mg/kg</span>
                </td>
                <td>Prototype rule</td>
                <td>
                  <span className={`status-pill ${nStatus === "Deficient" ? "status-deficient" : "status-sufficient"}`}>
                    {nStatus === "Deficient" ? <AlertCircle size={12} /> : <CheckCircle size={12} />}
                    {nStatus}
                  </span>
                </td>
              </tr>

              <tr>
                <td>
                  <div className="table-nutrient-col">
                    <span className="nutrient-dot dot-p"></span>
                    <div>
                      <strong>Phosphorus (P)</strong>
                      <span className="sub-label">Root vigor and flowering</span>
                    </div>
                  </div>
                </td>
                <td>
                  <span className={`table-value ${pStatus === "Deficient" ? "text-attention" : ""}`}>
                    {soilData.phosphorus} mg/kg
                  </span>
                </td>
                <td>Prototype rule</td>
                <td>
                  <span className={`status-pill ${pStatus === "Deficient" ? "status-deficient" : "status-sufficient"}`}>
                    {pStatus === "Deficient" ? <AlertCircle size={12} /> : <CheckCircle size={12} />}
                    {pStatus}
                  </span>
                </td>
              </tr>

              <tr>
                <td>
                  <div className="table-nutrient-col">
                    <span className="nutrient-dot dot-k"></span>
                    <div>
                      <strong>Potassium (K)</strong>
                      <span className="sub-label">Disease resistance & water regulation</span>
                    </div>
                  </div>
                </td>
                <td>
                  <span className="table-value">{soilData.potassium} mg/kg</span>
                </td>
                <td>Prototype rule</td>
                <td>
                  <span className={`status-pill ${kStatus === "Deficient" ? "status-deficient" : "status-sufficient"}`}>
                    {kStatus === "Deficient" ? <AlertCircle size={12} /> : <CheckCircle size={12} />}
                    {kStatus}
                  </span>
                </td>
              </tr>

              <tr>
                <td>
                  <div className="table-nutrient-col">
                    <span className="nutrient-dot dot-ph"></span>
                    <div>
                      <strong>Soil Reaction (pH)</strong>
                      <span className="sub-label">Nutrient bioavailability index</span>
                    </div>
                  </div>
                </td>
                <td>
                  <span className="table-value">{soilData.ph}</span>
                </td>
                <td>Prototype rule</td>
                <td>
                  <span className={`status-pill ${phStatus === "Acidic Alert" ? "status-deficient" : "status-suitable"}`}>
                    {phStatus === "Acidic Alert" ? <AlertCircle size={12} /> : <CheckCircle size={12} />}
                    {phStatus}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      {/* Footer Quick Actions */}
      <div className="dashboard-actions-panel">
        <div className="action-panel-text">
          <h3>Ready to create a sample?</h3>
          <p>Save the available dataset estimates and recorded measurements. Live sensor inputs are not configured.</p>
        </div>
        <div className="action-buttons-group">
          <Link to="/soil-health/analysis" className="primary-btn">
            <Plus size={16} />
            <span>Start New Analysis</span>
          </Link>
          <Link to="/soil-health/history" className="secondary-btn">
            <span>View Sample History</span>
            <ArrowRight size={16} />
          </Link>
        </div>
      </div>
    </div>
  );
}

export default Dashboard;