import { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  clearCachedUser,
  getCachedUser,
  getCurrentUser,
} from "../api/user";
import { getInitials } from "../utils/formatters";
import {
  BrandMarkIcon,
  HomeIcon,
  FileTextIcon,
  BriefcaseIcon,
  PlayCircleIcon,
  RouteIcon,
  HistoryIcon,
  LogOutIcon,
  MenuIcon,
  XIcon,
} from "./Icons";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: HomeIcon },
  { to: "/resumes", label: "My resumes", icon: FileTextIcon },
  { to: "/jobs", label: "Job matching", icon: BriefcaseIcon },
  { to: "/interviews", label: "Mock interviews", icon: PlayCircleIcon },
  { to: "/roadmap", label: "Preparation roadmap", icon: RouteIcon },
  { to: "/job-matches", label: "History", icon: HistoryIcon },
];

function AppLayout({
  children,
  breadcrumbs = [],
  title,
  subtitle,
  actions,
  onUserLoaded,
}) {
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [user, setUser] = useState(() => getCachedUser());

  useEffect(() => {
    let active = true;

    const existing = getCachedUser();
    if (existing) {
      if (onUserLoaded) onUserLoaded(existing);
      return undefined;
    }

    getCurrentUser()
      .then((data) => {
        if (!active) return;
        setUser(data);
        if (onUserLoaded) onUserLoaded(data);
      })
      .catch(() => {
        // 401 is handled globally by the Axios interceptor.
      });

    return () => {
      active = false;
    };
  }, [onUserLoaded]);

  useEffect(() => {
    if (!sidebarOpen) return undefined;
    const handleKey = (e) => {
      if (e.key === "Escape") setSidebarOpen(false);
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [sidebarOpen]);

  const handleLogout = () => {
    clearCachedUser();
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  return (
    <div className="app-shell">
      {sidebarOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`sidebar ${sidebarOpen ? "open" : ""}`}
        aria-label="Primary navigation"
      >
        <div className="sidebar-brand">
          <Link
            to="/dashboard"
            className="brand-link"
            onClick={() => setSidebarOpen(false)}
          >
            <span className="brand-logo">
              <BrandMarkIcon size={20} />
            </span>
            <span className="brand-wordmark">InterviewIQ</span>
          </Link>

          <button
            type="button"
            className="sidebar-close-btn"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
          >
            <XIcon size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `sidebar-link ${isActive ? "active" : ""}`
                }
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <NavLink
            to="/profile"
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `sidebar-user ${isActive ? "active" : ""}`
            }
          >
            <span className="user-avatar" aria-hidden="true">
              {getInitials(user?.name || user?.email || "IQ")}
            </span>
            <span className="user-meta">
              <span className="user-name">{user?.name || "Account"}</span>
              <span className="user-role">
                {user?.email || "View profile"}
              </span>
            </span>
          </NavLink>

          <button
            type="button"
            className="sidebar-logout"
            onClick={handleLogout}
          >
            <LogOutIcon size={16} />
            <span>Log out</span>
          </button>
        </div>
      </aside>

      <div className="app-main">
        <header className="app-topbar">
          <button
            type="button"
            className="menu-toggle-btn"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open navigation menu"
            aria-expanded={sidebarOpen}
          >
            <MenuIcon size={18} />
          </button>

          <nav className="breadcrumbs" aria-label="Breadcrumb">
            <span className="breadcrumb-item">
              <Link to="/dashboard" className="breadcrumb-link">
                Workspace
              </Link>
            </span>

            {breadcrumbs.map((crumb, idx) => {
              const isLast = idx === breadcrumbs.length - 1;
              return (
                <span className="breadcrumb-item" key={`${crumb.label}-${idx}`}>
                  <span className="breadcrumb-sep" aria-hidden="true">
                    /
                  </span>
                  {crumb.to && !isLast ? (
                    <Link to={crumb.to} className="breadcrumb-link">
                      {crumb.label}
                    </Link>
                  ) : (
                    <span
                      className="breadcrumb-current"
                      aria-current={isLast ? "page" : undefined}
                    >
                      {crumb.label}
                    </span>
                  )}
                </span>
              );
            })}
          </nav>
        </header>

        <main className="app-content">
          {(title || actions) && (
            <div className="page-header">
              <div className="page-header-text">
                {title && <h1 className="page-title">{title}</h1>}
                {subtitle && <p className="page-subtitle">{subtitle}</p>}
              </div>
              {actions && <div className="page-actions">{actions}</div>}
            </div>
          )}

          {children}
        </main>
      </div>
    </div>
  );
}

export default AppLayout;
