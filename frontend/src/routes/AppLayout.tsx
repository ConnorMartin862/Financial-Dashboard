import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { clearToken } from "../api/tokenstore";
import "./AppLayout.css";

export default function AppLayout() {
  const navigate = useNavigate();

  function handleLogout() {
    clearToken();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-layout">
      <nav className="app-nav">
        <span className="app-nav-brand">Personal Finance Dashboard</span>
        <div className="app-nav-links">
          <NavLink
            to="/overview"
            className={({ isActive }) =>
              "app-nav-link" + (isActive ? " app-nav-link-active" : "")
            }
          >
            Overview
          </NavLink>
          <NavLink
            to="/trends"
            className={({ isActive }) =>
              "app-nav-link" + (isActive ? " app-nav-link-active" : "")
            }
          >
            Trends &amp; Insights
          </NavLink>
        </div>
        <button className="app-nav-logout" onClick={handleLogout}>
          Log out
        </button>
      </nav>
      <Outlet />
    </div>
  );
}