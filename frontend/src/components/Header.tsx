export type WorkspaceTab = "discover" | "profile" | "track";

interface HeaderProps {
  activeTab: WorkspaceTab;
  onSelectTab: (tab: WorkspaceTab) => void;
  profileConfirmed: boolean;
  confirmedVersion: number;
  hasPendingDraft: boolean;
  outreachCount: number;
  hasSessionData: boolean;
  onResetSession: () => void;
}

export function Header({
  activeTab,
  onSelectTab,
  profileConfirmed,
  confirmedVersion,
  hasPendingDraft,
  outreachCount,
  hasSessionData,
  onResetSession,
}: HeaderProps) {
  let profileBadgeText = "Start";
  let profileBadgeWarn = !profileConfirmed;

  if (profileConfirmed && hasPendingDraft) {
    profileBadgeText = `v${confirmedVersion} · Pending`;
    profileBadgeWarn = true;
  } else if (!profileConfirmed && hasPendingDraft) {
    profileBadgeText = "Needs Confirm";
    profileBadgeWarn = true;
  } else if (profileConfirmed) {
    profileBadgeText = `Confirmed v${confirmedVersion}`;
    profileBadgeWarn = false;
  }

  return (
    <header className="site-header">
      <div className="header-inner">
        <div className="brand-block">
          <h1 className="wordmark">FirstNote</h1>
          <span className="brand-subtitle">Founder outreach · India</span>
        </div>

        <nav className="primary-nav" aria-label="Primary workspace navigation">
          <button
            type="button"
            className={`nav-tab ${activeTab === "discover" ? "active" : ""}`}
            aria-current={activeTab === "discover" ? "page" : undefined}
            onClick={() => onSelectTab("discover")}
          >
            Discover
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === "profile" ? "active" : ""}`}
            aria-current={activeTab === "profile" ? "page" : undefined}
            onClick={() => onSelectTab("profile")}
          >
            Profile
            <span className={`nav-meta ${profileBadgeWarn ? "warn" : ""}`}>
              {profileBadgeText}
            </span>
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === "track" ? "active" : ""}`}
            aria-current={activeTab === "track" ? "page" : undefined}
            onClick={() => onSelectTab("track")}
          >
            Track
            <span className="nav-meta">{outreachCount}</span>
          </button>
        </nav>

        {hasSessionData && (
          <div className="header-actions">
            <button
              type="button"
              className="btn btn-sm"
              onClick={onResetSession}
              title="Clear this browser session's profile, drafts, and outreach history"
            >
              Reset Session
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
