import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import type {
  DraftResponse,
  MatchItem,
  OutreachRecord,
  Profile,
  StartupsDirectoryResponse,
  SystemConfig,
} from "../types";
import { DraftDrawer } from "./DraftDrawer";
import { FounderDetailPanel } from "./FounderDetailPanel";

interface DiscoverWorkspaceProps {
  profile: Profile | null;
  profileConfirmed: boolean;
  confirmedVersion: number;
  confirmedProfileName: string | null;
  hasPendingDraft: boolean;
  pendingDraftName: string | null;
  verifiedStartupCount: number;
  verifiedFounderCount: number;
  selectionCriteria: string;
  matches: MatchItem[];
  directory: StartupsDirectoryResponse | null;
  loading: boolean;
  config: SystemConfig | null;
  selectedFounderId: number | null;
  openDrawerTrigger: number;
  onSelectFounderId: (id: number | null) => void;
  onProfileSaved: (profile: Profile) => void;
  onGoToProfile: () => void;
  onOutreachChanged: () => void;
  onOpenReceipt: (record: OutreachRecord) => void;
  onOpenTrack: () => void;
}

export function DiscoverWorkspace({
  profile,
  profileConfirmed,
  confirmedVersion,
  confirmedProfileName,
  hasPendingDraft,
  pendingDraftName,
  verifiedStartupCount,
  verifiedFounderCount,
  selectionCriteria,
  matches,
  directory,
  loading,
  config,
  selectedFounderId,
  openDrawerTrigger,
  onSelectFounderId,
  onProfileSaved,
  onGoToProfile,
  onOutreachChanged,
  onOpenReceipt,
  onOpenTrack,
}: DiscoverWorkspaceProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [sectorFilter, setSectorFilter] = useState("all");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeDraft, setActiveDraft] = useState<DraftResponse | null>(null);
  const [unsavedEditsByFounder, setUnsavedEditsByFounder] = useState<
    Record<number, { subject: string; body: string }>
  >({});
  const [generatingDraft, setGeneratingDraft] = useState(false);
  const [sampleLoading, setSampleLoading] = useState(false);
  const [draftError, setDraftError] = useState<string | null>(null);

  const actionButtonRef = useRef<HTMLButtonElement | null>(null);

  // Convert unconfirmed directory startups into MatchItem shape for browsing before confirmation.
  const displayItems: MatchItem[] = useMemo(() => {
    if (profileConfirmed) return matches;
    if (!directory) return [];
    const items: MatchItem[] = [];
    for (const entry of directory.items) {
      for (const founder of entry.founders) {
        items.push({
          founder,
          startup: entry.startup,
          total_score: 0,
          why_match: "",
          table_signal: entry.startup.selection_criteria_tag,
          has_active_draft: false,
          sent_count: 0,
          breakdown: {
            sector: {
              label: "Sector & interest fit",
              basis: "Confirm a profile to rank",
              score: 0,
              max_score: 35,
              matched_terms: [],
            },
            skill_role: {
              label: "Company-fit engineering signals",
              basis: "Confirm a profile to rank",
              score: 0,
              max_score: 40,
              matched_terms: [],
            },
            shared_background: {
              label: "Shared verified background",
              basis: "Confirm a profile to rank",
              score: 0,
              max_score: 25,
              matched_terms: [],
            },
            is_weak_overlap: false,
            honest_reason: "",
          },
        });
      }
    }
    return items;
  }, [profileConfirmed, matches, directory]);

  const sectors = useMemo(() => {
    return Array.from(new Set(displayItems.map((m) => m.startup.sector))).sort();
  }, [displayItems]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return displayItems.filter((m) => {
      if (sectorFilter !== "all" && m.startup.sector !== sectorFilter) return false;
      if (!q) return true;
      return (
        m.startup.name.toLowerCase().includes(q) ||
        m.founder.name.toLowerCase().includes(q) ||
        m.startup.sector.toLowerCase().includes(q) ||
        m.startup.city.toLowerCase().includes(q)
      );
    });
  }, [displayItems, searchQuery, sectorFilter]);

  const selectedMatch = useMemo(() => {
    if (filteredItems.length === 0) return null;
    return (
      filteredItems.find((m) => m.founder.id === selectedFounderId) || filteredItems[0]
    );
  }, [filteredItems, selectedFounderId]);

  const activeFounderId = selectedMatch?.founder.id ?? null;

  // When confirmed profile version changes (or resets), clear stale drafts & unsaved edits.
  useEffect(() => {
    setActiveDraft(null);
    setDrawerOpen(false);
    setUnsavedEditsByFounder({});
    setDraftError(null);
  }, [confirmedVersion]);

  // Clear active draft state when switching founder (preserving unsavedEditsByFounder map).
  useEffect(() => {
    setActiveDraft(null);
    setDraftError(null);
    if (!profileConfirmed || activeFounderId === null) return;

    let cancelled = false;
    void api
      .getFounderDraft(activeFounderId)
      .then((existing) => {
        if (!cancelled && existing) {
          setActiveDraft(existing);
        }
      })
      .catch(() => {
        // Ignore background lookup failure; user can still click Draft email explicitly.
      });

    return () => {
      cancelled = true;
    };
  }, [profileConfirmed, activeFounderId, confirmedVersion]);

  const handleEditsChange = useCallback(
    (founderId: number, edits: { subject: string; body: string } | null) => {
      setUnsavedEditsByFounder((prev) => {
        if (edits === null) {
          if (!(founderId in prev)) return prev;
          const next = { ...prev };
          delete next[founderId];
          return next;
        }
        return { ...prev, [founderId]: edits };
      });
    },
    []
  );

  const handleCloseDrawer = useCallback(() => {
    setDrawerOpen(false);
    setTimeout(() => {
      actionButtonRef.current?.focus();
    }, 0);
  }, []);

  const handleGenerateOrContinueDraft = useCallback(
    async (founderId: number) => {
      setGeneratingDraft(true);
      setDraftError(null);
      try {
        const existing = await api.getFounderDraft(founderId);
        if (existing) {
          setActiveDraft(existing);
          setDrawerOpen(true);
          return;
        }
        const draft = await api.generateDraft(founderId, false);
        setActiveDraft(draft);
        setDrawerOpen(true);
        onOutreachChanged();
      } catch (err) {
        setDraftError(
          err instanceof ApiError ? err.message : "Could not open outreach draft."
        );
      } finally {
        setGeneratingDraft(false);
      }
    },
    [onOutreachChanged]
  );

  // Support "Continue Draft" jump from Track into the composer drawer
  useEffect(() => {
    if (openDrawerTrigger > 0 && profileConfirmed && activeFounderId !== null) {
      void handleGenerateOrContinueDraft(activeFounderId);
    }
  }, [openDrawerTrigger, profileConfirmed, activeFounderId, handleGenerateOrContinueDraft]);

  async function handleTrySampleProfile() {
    setSampleLoading(true);
    setDraftError(null);
    try {
      const sample = await api.loadSampleProfile(false);
      onProfileSaved(sample);
    } catch (err) {
      setDraftError(
        err instanceof ApiError ? err.message : "Could not load sample profile."
      );
    } finally {
      setSampleLoading(false);
    }
  }

  async function handleConfirmPendingProfile() {
    if (!profile) return;
    setSampleLoading(true);
    setDraftError(null);
    try {
      const confirmed = await api.saveProfile({
        full_name: profile.full_name,
        headline: profile.headline,
        target_role: profile.target_role,
        education: profile.education,
        employers: profile.employers,
        skills: profile.skills,
        interests: profile.interests,
        confirmed: true,
      });
      onProfileSaved(confirmed);
    } catch (err) {
      setDraftError(
        err instanceof ApiError ? err.message : "Could not confirm profile."
      );
    } finally {
      setSampleLoading(false);
    }
  }

  function handleSelectFounder(founderId: number) {
    if (founderId === activeFounderId) return;
    onSelectFounderId(founderId);
  }

  function handleClearFilters() {
    setSearchQuery("");
    setSectorFilter("all");
  }

  const startupCountDisplay = verifiedStartupCount || directory?.verified_startup_count || 14;
  const founderCountDisplay = verifiedFounderCount || directory?.verified_founder_count || 14;
  const criteriaDisplay = selectionCriteria || directory?.selection_criteria || "";

  return (
    <section aria-labelledby="discover-heading">
      <div className="page-header">
        <div>
          <h2 id="discover-heading" className="page-title">
            Discover Founders
          </h2>
          <p className="page-lead">
            {startupCountDisplay} verified Indian startups · {founderCountDisplay} founders.{" "}
            {criteriaDisplay}
          </p>
        </div>
      </div>

      {!loading && !profileConfirmed && !hasPendingDraft && (
        <div className="banner info" role="region" aria-label="Profile quick start">
          <div>
            <strong>Get started:</strong> Try the fictional sample profile (Aarav Kulkarni) or
            upload your résumé to rank these {startupCountDisplay} Indian startups.
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={sampleLoading}
              onClick={() => void handleTrySampleProfile()}
            >
              {sampleLoading ? "Loading sample..." : "Try sample profile"}
            </button>
            <button type="button" className="btn" onClick={onGoToProfile}>
              Upload résumé
            </button>
          </div>
        </div>
      )}

      {!loading && !profileConfirmed && hasPendingDraft && profile && (
        <div className="banner warn" role="region" aria-label="Confirm profile before matching">
          <div style={{ maxWidth: 820 }}>
            <strong>Review &amp; confirm profile before matching:</strong>{" "}
            <span>
              {profile.full_name} ({profile.target_role || "Engineer"}) ·{" "}
              {profile.education.join(", ") || "No education listed"} ·{" "}
              {profile.employers.join(", ") || "No employers listed"} · Skills:{" "}
              {profile.skills.slice(0, 5).join(", ") || "None"}
            </span>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={sampleLoading}
              onClick={() => void handleConfirmPendingProfile()}
            >
              {sampleLoading ? "Confirming..." : "Confirm & Rank Founders"}
            </button>
            <button type="button" className="btn" onClick={onGoToProfile}>
              Edit in Profile
            </button>
          </div>
        </div>
      )}

      {!loading && profileConfirmed && hasPendingDraft && (
        <div className="banner warn" role="status">
          <div>
            <strong>
              Showing matches for confirmed profile v{confirmedVersion} ({confirmedProfileName}):
            </strong>{" "}
            You have a saved profile draft ({pendingDraftName || "edited"}) pending confirmation.
          </div>
          <button type="button" className="btn btn-sm" onClick={onGoToProfile}>
            Review Pending Draft
          </button>
        </div>
      )}

      {draftError && (
        <div className="banner error" role="alert">
          <span>{draftError}</span>
        </div>
      )}

      {loading ? (
        <div className="card" role="status">
          Loading curated Indian startups and computing match scores...
        </div>
      ) : (
        <div className="discover-grid">
          <div>
            <div className="toolbar">
              <div style={{ flex: "1 1 220px" }}>
                <label htmlFor="discover-search" className="sr-only">
                  Search startups or founders
                </label>
                <input
                  id="discover-search"
                  type="search"
                  className="input"
                  placeholder="Filter by startup, founder, sector, or city..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>
              <div style={{ flex: "0 1 220px" }}>
                <label htmlFor="discover-sector" className="sr-only">
                  Filter by sector
                </label>
                <select
                  id="discover-sector"
                  className="select"
                  value={sectorFilter}
                  onChange={(e) => setSectorFilter(e.target.value)}
                >
                  <option value="all">All sectors ({displayItems.length})</option>
                  {sectors.map((sector) => (
                    <option key={sector} value={sector}>
                      {sector}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {filteredItems.length === 0 ? (
              <div className="card empty-state" role="status">
                <p style={{ margin: "0 0 12px 0" }}>
                  No startups match your current filter across the {displayItems.length} verified
                  records.
                </p>
                <button type="button" className="btn" onClick={handleClearFilters}>
                  Clear Filters
                </button>
              </div>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Startup</th>
                      <th scope="col">Founder</th>
                      <th scope="col">{profileConfirmed ? "Score" : "Stage"}</th>
                      <th scope="col" className="discover-signal-col">
                        {profileConfirmed ? "Match Signal" : "Focus"}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredItems.map((item) => {
                      const isSelected = selectedMatch?.founder.id === item.founder.id;
                      const hasLocalUnsaved = item.founder.id in unsavedEditsByFounder;
                      return (
                        <tr
                          key={item.founder.id}
                          className={isSelected ? "selected-row" : ""}
                          tabIndex={0}
                          aria-selected={isSelected}
                          onClick={() => handleSelectFounder(item.founder.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              handleSelectFounder(item.founder.id);
                            }
                          }}
                        >
                          <td className="startup-cell">
                            <div className="startup-name">{item.startup.name}</div>
                            <div className="cell-sub">
                              {item.startup.sector} · {item.startup.city}
                            </div>
                          </td>
                          <td>
                            <div style={{ fontWeight: 500 }}>
                              {item.founder.name}
                              {hasLocalUnsaved && (
                                <span
                                  className="cell-sub"
                                  style={{ marginLeft: 6, color: "var(--accent-green)" }}
                                >
                                  (edited)
                                </span>
                              )}
                            </div>
                            <div className="cell-sub">{item.founder.role}</div>
                          </td>
                          <td>
                            {profileConfirmed ? (
                              <span
                                className={`score-mono ${item.breakdown.is_weak_overlap ? "weak" : ""}`}
                              >
                                {item.total_score}
                              </span>
                            ) : (
                              <span className="cell-sub">{item.startup.stage}</span>
                            )}
                          </td>
                          <td className="discover-signal-col" style={{ maxWidth: 230 }}>
                            <div style={{ fontSize: 12, color: "var(--ink-secondary)" }}>
                              {item.table_signal}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="detail-stack">
            {selectedMatch && (
              <FounderDetailPanel
                match={selectedMatch}
                profileConfirmed={profileConfirmed}
                hasActiveDraft={
                  activeDraft !== null && activeDraft.founder_id === selectedMatch.founder.id
                }
                hasUnsavedEdits={selectedMatch.founder.id in unsavedEditsByFounder}
                generatingDraft={generatingDraft}
                actionButtonRef={actionButtonRef}
                onGenerateOrContinueDraft={(id) => void handleGenerateOrContinueDraft(id)}
                onGoToProfile={onGoToProfile}
              />
            )}
          </div>
        </div>
      )}

      {selectedMatch && activeDraft && activeDraft.founder_id === selectedMatch.founder.id && (
        <DraftDrawer
          open={drawerOpen}
          match={selectedMatch}
          draft={activeDraft}
          initialEdits={unsavedEditsByFounder[selectedMatch.founder.id]}
          config={config}
          onClose={handleCloseDrawer}
          onEditsChange={handleEditsChange}
          onDraftUpdated={(updated) => {
            setActiveDraft(updated);
            onOutreachChanged();
          }}
          onTestSent={() => onOutreachChanged()}
          onOpenReceipt={onOpenReceipt}
          onOpenTrack={() => {
            setDrawerOpen(false);
            onOpenTrack();
          }}
        />
      )}
    </section>
  );
}
