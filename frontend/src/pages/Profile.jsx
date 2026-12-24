import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { clearCachedUser } from "../api/user";
import AppLayout from "../components/AppLayout";
import { getInitials } from "../utils/formatters";
import { InfoIcon, LogOutIcon } from "../components/Icons";

function Profile() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);

  const handleLogout = () => {
    clearCachedUser();
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  return (
    <AppLayout
      breadcrumbs={[{ label: "Profile" }]}
      title="Account profile"
      subtitle="Authenticated candidate account details from the InterviewIQ backend."
      onUserLoaded={setUser}
    >
      <div className="stack-lg" style={{ maxWidth: 680 }}>
        <section className="card stack-md">
          <div className="list-item-main">
            <span
              className="user-avatar"
              style={{ width: 52, height: 52, fontSize: 18 }}
              aria-hidden="true"
            >
              {getInitials(user?.name || user?.email || "IQ")}
            </span>
            <div>
              <h2 className="card-title">{user?.name || "Loading..."}</h2>
              <p className="card-description">{user?.email || "—"}</p>
            </div>
          </div>

          <div className="kv-grid">
            <div className="kv-item">
              <span className="kv-label">Full name</span>
              <span className="kv-value">{user?.name || "—"}</span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Email address</span>
              <span className="kv-value">{user?.email || "—"}</span>
            </div>
            <div className="kv-item">
              <span className="kv-label">Account ID</span>
              <span className="kv-value tabular-nums">
                {user?.id ? `#${user.id}` : "—"}
              </span>
            </div>
          </div>

          <div className="alert alert-neutral" style={{ marginBottom: 0 }}>
            <InfoIcon size={16} />
            <div className="alert-content">
              Profile editing and password change controls are not exposed yet
              because the current backend provides read-only account lookup
              only.
            </div>
          </div>

          <div>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleLogout}
            >
              <LogOutIcon size={15} />
              Log out of InterviewIQ
            </button>
          </div>
        </section>
      </div>
    </AppLayout>
  );
}

export default Profile;
