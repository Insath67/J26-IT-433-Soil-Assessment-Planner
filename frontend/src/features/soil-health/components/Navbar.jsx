import { Wifi, User, RefreshCw, MapPin } from "lucide-react";

function Navbar() {
  return (
    <header className="top-navbar">
      <div className="navbar-left">
        <div className="system-title-badge">
          <span className="live-pill">SOIL HEALTH RESEARCH</span>
          <h2 className="navbar-heading">Soil Assessment System</h2>
        </div>
        <div className="location-chip">
          <MapPin size={13} className="location-chip-icon" />
          <span>Sri Lanka Soil Health Research</span>
        </div>
      </div>

      <div className="navbar-right">
        <div className="connection-status" title="Live IoT device integration is not configured">
          <span className="pulse-dot"></span>
          <Wifi size={15} />
          <span>IoT not configured</span>
        </div>

        <button 
          className="sync-button" 
          title="Refresh saved sample data"
          onClick={() => window.dispatchEvent(new Event("soil_data_updated"))}
        >
          <RefreshCw size={14} />
          <span>Sync</span>
        </button>

        <div className="user-profile">
          <div className="avatar-circle">
            <User size={16} />
          </div>
          <div className="user-info">
            <span className="user-name">Researcher</span>
            <span className="user-role">SLIIT • IT23247154</span>
          </div>
        </div>
      </div>
    </header>
  );
}

export default Navbar;