import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import { DiscoverWorkspace } from "./components/DiscoverWorkspace";
import { Header, type WorkspaceTab } from "./components/Header";
import { OutreachTracker } from "./components/OutreachTracker";
import { ProfileWorkspace } from "./components/ProfileWorkspace";
import { ReceiptModal } from "./components/ReceiptModal";
import type {
  MatchItem,
  OutreachRecord,
  Profile,
  StartupsDirectoryResponse,
  SystemConfig,
} from "./types";

function parseLocationRoute(): { tab: WorkspaceTab; founderId: number | null } {
  if (typeof window === "undefined") {
    return { tab: "discover", founderId: null };
  }
  const path = window.location.pathname.toLowerCase();
  const params = new URLSearchParams(window.location.search);
  const rawFounder = params.get("founder");
  const parsedFounder = rawFounder ? Number(rawFounder) : NaN;
  const founderId = Number.isInteger(parsedFounder) && parsedFounder > 0 ? parsedFounder : null;

  if (path.startsWith("/profile")) return { tab: "profile", founderId };
  if (path.startsWith("/track")) return { tab: "track", founderId };
  return { tab: "discover", founderId };
}

function buildRouteUrl(tab: WorkspaceTab, founderId: number | null): string {
  const base = tab === "discover" ? "/" : `/${tab}`;
  if (tab === "discover" && founderId) {
    return `${base}?founder=${founderId}`;
  }
  return base;
}

export function App() {
  const initialRoute = parseLocationRoute();
  const [activeTab, setActiveTab] = useState<WorkspaceTab>(initialRoute.tab);
  const [selectedFounderId, setSelectedFounderId] = useState<number | null>(
    initialRoute.founderId
  );

  const [config, setConfig] = useState<SystemConfig | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [directory, setDirectory] = useState<StartupsDirectoryResponse | null>(null);
  const [matches, setMatches] = useState<MatchItem[]>([]);
  const [profileConfirmed, setProfileConfirmed] = useState(false);
  const [confirmedVersion, setConfirmedVersion] = useState(0);
  const [confirmedProfileName, setConfirmedProfileName] = useState<string | null>(null);
  const [hasPendingDraft, setHasPendingDraft] = useState(false);
  const [pendingDraftName, setPendingDraftName] = useState<string | null>(null);
  const [verifiedStartupCount, setVerifiedStartupCount] = useState(0);
  const [verifiedFounderCount, setVerifiedFounderCount] = useState(0);
  const [selectionCriteria, setSelectionCriteria] = useState("");
  const [openDrawerTrigger, setOpenDrawerTrigger] = useState(0);
  const [outreachRecords, setOutreachRecords] = useState<OutreachRecord[]>([]);
  const [receiptRecord, setReceiptRecord] = useState<OutreachRecord | null>(null);
  const receiptTriggerRef = useRef<HTMLButtonElement | null>(null);
  const [loadingMatches, setLoadingMatches] = useState(true);
  const [loadingOutreach, setLoadingOutreach] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshMatches = useCallback(async (silent = false) => {
    if (!silent) {
      setLoadingMatches(true);
    }
    try {
      const data = await api.getMatches();
      setProfileConfirmed(data.profile_confirmed);
      setConfirmedVersion(data.confirmed_version);
      setConfirmedProfileName(data.confirmed_profile_name);
      setHasPendingDraft(data.has_pending_draft);
      setPendingDraftName(data.pending_draft_name);
      setVerifiedStartupCount(data.verified_startup_count);
      setVerifiedFounderCount(data.verified_founder_count);
      setSelectionCriteria(data.selection_criteria);
      setMatches(data.matches);
    } catch {
      setLoadError("Could not reach the FirstNote backend API.");
    } finally {
      if (!silent) {
        setLoadingMatches(false);
      }
    }
  }, []);

  const refreshOutreach = useCallback(async (silent = false) => {
    if (!silent) {
      setLoadingOutreach(true);
    }
    try {
      const list = await api.listOutreach();
      setOutreachRecords(list);
    } catch {
      // Handled via main error state if backend is unreachable
    } finally {
      if (!silent) {
        setLoadingOutreach(false);
      }
    }
  }, []);

  useEffect(() => {
    async function loadInitial() {
      try {
        // Establish session cookie first before issuing parallel requests.
        const cfg = await api.getConfig();
        setConfig(cfg);
        const [prof, dir] = await Promise.all([
          api.getProfile().catch(() => null),
          api.listStartups().catch(() => null),
        ]);
        setProfile(prof);
        setDirectory(dir);
      } catch {
        setLoadError("Could not load FirstNote configuration.");
      }
      await Promise.all([refreshMatches(), refreshOutreach()]);
    }
    void loadInitial();
  }, [refreshMatches, refreshOutreach]);

  useEffect(() => {
    function handlePopState() {
      const parsed = parseLocationRoute();
      setActiveTab(parsed.tab);
      setSelectedFounderId(parsed.founderId);
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function navigateTo(nextTab: WorkspaceTab, nextFounderId: number | null = selectedFounderId) {
    setActiveTab(nextTab);
    if (nextFounderId !== selectedFounderId) {
      setSelectedFounderId(nextFounderId);
    }
    const targetUrl = buildRouteUrl(nextTab, nextFounderId);
    if (window.location.pathname + window.location.search !== targetUrl) {
      window.history.pushState(null, "", targetUrl);
    }
  }

  function handleSelectFounder(founderId: number | null) {
    setSelectedFounderId(founderId);
    const targetUrl = buildRouteUrl("discover", founderId);
    if (window.location.pathname + window.location.search !== targetUrl) {
      window.history.replaceState(null, "", targetUrl);
    }
  }

  async function handleResetSession() {
    const ok = window.confirm(
      "Reset this browser session? This clears your profile, drafts, and test-send receipts for this session only."
    );
    if (!ok) return;

    await api.resetSession();
    setProfile(null);
    setSelectedFounderId(null);
    setOutreachRecords([]);
    setReceiptRecord(null);
    await Promise.all([refreshMatches(), refreshOutreach()]);
    navigateTo("discover", null);
  }

  function handleCloseReceipt() {
    setReceiptRecord(null);
    setTimeout(() => {
      receiptTriggerRef.current?.focus();
    }, 0);
  }

  const hasSessionData = profile !== null || outreachRecords.length > 0;

  return (
    <div className="app-shell">
      <Header
        activeTab={activeTab}
        onSelectTab={(tab) => navigateTo(tab)}
        profileConfirmed={profileConfirmed}
        confirmedVersion={confirmedVersion}
        hasPendingDraft={hasPendingDraft}
        outreachCount={outreachRecords.length}
        hasSessionData={hasSessionData}
        onResetSession={() => void handleResetSession()}
      />

      <main className="main-container">
        {loadError && (
          <div className="banner error" role="alert">
            <span>{loadError}</span>
          </div>
        )}

        {activeTab === "discover" && (
          <DiscoverWorkspace
            profile={profile}
            profileConfirmed={profileConfirmed}
            confirmedVersion={confirmedVersion}
            confirmedProfileName={confirmedProfileName}
            hasPendingDraft={hasPendingDraft}
            pendingDraftName={pendingDraftName}
            verifiedStartupCount={verifiedStartupCount}
            verifiedFounderCount={verifiedFounderCount}
            selectionCriteria={selectionCriteria}
            matches={matches}
            directory={directory}
            loading={loadingMatches}
            config={config}
            selectedFounderId={selectedFounderId}
            openDrawerTrigger={openDrawerTrigger}
            onSelectFounderId={handleSelectFounder}
            onProfileSaved={(updated) => {
              setProfile(updated);
              void refreshMatches();
              void refreshOutreach(true);
            }}
            onGoToProfile={() => navigateTo("profile")}
            onOutreachChanged={() => {
              void refreshOutreach(true);
              void refreshMatches(true);
            }}
            onOpenReceipt={(rec) => setReceiptRecord(rec)}
            onOpenTrack={() => navigateTo("track")}
          />
        )}

        {activeTab === "profile" && (
          <ProfileWorkspace
            profile={profile}
            config={config}
            onProfileSaved={(updated) => {
              setProfile(updated);
              void refreshMatches();
              void refreshOutreach(true);
            }}
            onProceedToDiscover={() => navigateTo("discover")}
          />
        )}

        {activeTab === "track" && (
          <OutreachTracker
            records={outreachRecords}
            loading={loadingOutreach}
            config={config}
            onRecordUpdated={(updated) => {
              setOutreachRecords((prev) =>
                prev.map((r) => (r.id === updated.id ? updated : r))
              );
            }}
            onContinueDraftInDiscover={(founderId) => {
              setSelectedFounderId(founderId);
              setOpenDrawerTrigger((n) => n + 1);
              navigateTo("discover", founderId);
            }}
            onViewReceipt={(rec, triggerEl) => {
              receiptTriggerRef.current = triggerEl;
              setReceiptRecord(rec);
            }}
          />
        )}
      </main>

      {receiptRecord && (
        <ReceiptModal record={receiptRecord} onClose={handleCloseReceipt} />
      )}
    </div>
  );
}

export default App;
