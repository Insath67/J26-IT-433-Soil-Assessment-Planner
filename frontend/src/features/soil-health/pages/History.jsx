import { useState, useEffect, useCallback } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  CalendarDays,
  MapPin,
  CheckCircle,
  Eye,
  Plus,
  FileDown,
  LayoutDashboard,
  Trash2,
  Search
} from "lucide-react";
import { getAllSamples, setActiveSample, deleteSample } from "../services/soilStorage";
import { downloadSoilReportPdf } from "../services/pdfGenerator";

function History() {
  const navigate = useNavigate();
  const [historyData, setHistoryData] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refreshData = useCallback(() => {
    setLoading(true);
    getAllSamples()
      .then(setHistoryData)
      .catch(() => setError("Could not load sample history from the database."))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(refreshData, 0);
    window.addEventListener("soil_data_updated", refreshData);
    window.addEventListener("storage", refreshData);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("soil_data_updated", refreshData);
      window.removeEventListener("storage", refreshData);
    };
  }, [refreshData]);

  const handleViewInDashboard = (sampleId) => {
    setActiveSample(sampleId);
    navigate("/soil-health");
  };

  const handleDownloadPdf = (sample) => {
    downloadSoilReportPdf(sample);
  };

  const handleDelete = async (sampleId) => {
    if (window.confirm(`Are you sure you want to remove sample ${sampleId} from history?`)) {
      try {
        await deleteSample(sampleId);
        refreshData();
      } catch {
        setError("Could not delete the sample from the database.");
      }
    }
  };

  const filteredData = historyData.filter(row => {
    const term = searchTerm.toLowerCase();
    return (
      (row.sampleId && row.sampleId.toLowerCase().includes(term)) ||
      (row.location && row.location.toLowerCase().includes(term)) ||
      (row.district && row.district.toLowerCase().includes(term))
    );
  });

  if (loading && historyData.length === 0) {
    return <div className="subpage-container" aria-live="polite">Loading saved samples…</div>;
  }

  return (
    <div className="subpage-container">
      <div className="page-header">
        <div>
          <div className="header-badge-row">
            <span className="live-status-pill">
              <span className="status-dot"></span>
              Saved Records
            </span>
            <span className="agro-zone-tag">{historyData.length} Records</span>
          </div>
          <h1 className="page-title">Soil Analysis History</h1>
          <p className="page-subtitle">
            Archive of field sensor readings, physicochemical measurements, and fertility classifications.
          </p>
        </div>

        {error && <p role="alert" style={{ color: "#b91c1c" }}>{error}</p>}

        <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <Link to="/soil-health/analysis" className="primary-btn">
            <Plus size={16} />
            <span>New Analysis</span>
          </Link>
        </div>
      </div>

      {/* Search & Filter Bar */}
      <div style={{ marginBottom: "20px", display: "flex", justifyContent: "space-between", alignItems: "center", gap: "16px", flexWrap: "wrap" }}>
        <div style={{ position: "relative", minWidth: "320px", flex: 1, maxWidth: "450px" }}>
          <Search size={16} style={{ position: "absolute", left: "14px", top: "50%", transform: "translateY(-50%)", color: "var(--text-muted)" }} />
          <input
            type="text"
            className="form-input"
            style={{ paddingLeft: "40px" }}
            placeholder="Search by Sample ID or District..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        <span style={{ fontSize: "13px", color: "var(--text-muted)", fontWeight: "600" }}>
          Showing {filteredData.length} of {historyData.length} specimens
        </span>
      </div>

      <div className="table-card">
        <table className="custom-table">
          <thead>
            <tr>
              <th>Sample ID</th>
              <th>Location / Agro-Zone</th>
              <th>Timestamp</th>
              <th>pH Value</th>
              <th>Fertility Rating</th>
              <th style={{ textAlign: "right" }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredData.length === 0 ? (
              <tr>
                <td colSpan="6" style={{ textAlign: "center", padding: "40px", color: "var(--text-muted)" }}>
                  No soil analysis records match your search criteria.
                </td>
              </tr>
            ) : (
              filteredData.map((row) => (
                <tr key={row.sampleId}>
                  <td>
                    <span className="sample-badge-id" style={{ fontSize: "13px", padding: "3px 8px" }}>
                      {row.sampleId}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                      <MapPin size={14} className="text-dark-green" />
                      <strong>{row.location}</strong>
                      <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                        ({row.district || row.regionDetails || "WL2a"})
                      </span>
                    </div>
                  </td>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: "6px", color: "var(--text-muted)" }}>
                      <CalendarDays size={14} />
                      <span>{row.date || "Not recorded"}</span>
                    </div>
                  </td>
                  <td>
                    <span className="table-value">{Number.isFinite(row.ph) ? row.ph : "Not recorded"}</span>
                  </td>
                  <td>
                    <span className={`status-pill ${row.fertility === "High" ? "status-sufficient" : "status-suitable"}`}>
                      <CheckCircle size={12} />
                      {row.fertility || "Not assessed"} ({row.fertilityScore ?? "—"})
                    </span>
                  </td>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "flex-end", gap: "8px" }}>
                      <button
                        type="button"
                        onClick={() => handleDownloadPdf(row)}
                        className="secondary-btn"
                        style={{ padding: "6px 10px", fontSize: "12px", color: "var(--green-dark-800)" }}
                        title="Open report to print or save as PDF"
                      >
                        <FileDown size={14} />
                        <span>PDF</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleViewInDashboard(row.sampleId)}
                        className="secondary-btn"
                        style={{ padding: "6px 10px", fontSize: "12px" }}
                        title="Load into Dashboard"
                      >
                        <LayoutDashboard size={13} />
                        <span>Dashboard</span>
                      </button>

                      <Link
                        to={`/soil-health/result/${row.sampleId}`}
                        className="secondary-btn"
                        style={{ padding: "6px 10px", fontSize: "12px" }}
                        title="Full Detailed Analysis"
                      >
                        <Eye size={13} />
                        <span>Inspect</span>
                      </Link>

                      <button
                        type="button"
                        onClick={() => handleDelete(row.sampleId)}
                        className="secondary-btn"
                        style={{ padding: "6px 8px", fontSize: "12px", color: "#dc2626" }}
                        title="Delete Sample"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default History;