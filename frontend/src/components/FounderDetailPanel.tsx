import type { RefObject } from "react";
import type { MatchItem } from "../types";

interface FounderDetailPanelProps {
  match: MatchItem;
  profileConfirmed: boolean;
  hasActiveDraft: boolean;
  hasUnsavedEdits: boolean;
  generatingDraft: boolean;
  actionButtonRef: RefObject<HTMLButtonElement>;
  onGenerateOrContinueDraft: (founderId: number) => void;
  onGoToProfile: () => void;
}

export function FounderDetailPanel({
  match,
  profileConfirmed,
  hasActiveDraft,
  hasUnsavedEdits,
  generatingDraft,
  actionButtonRef,
  onGenerateOrContinueDraft,
  onGoToProfile,
}: FounderDetailPanelProps) {
  const { founder, startup, total_score, why_match, breakdown } = match;
  const factors = [breakdown.sector, breakdown.skill_role, breakdown.shared_background];
  const showDraftContinue = hasActiveDraft || match.has_active_draft || hasUnsavedEdits;

  return (
    <div className="card" aria-label="Founder detail">
      <div className="founder-detail-top">
        <div style={{ minWidth: 0 }}>
          <p className="section-label">Founder Detail</p>
          <h3 style={{ margin: "0 0 2px 0", fontFamily: "var(--font-serif)", fontSize: 22 }}>
            {founder.name}
          </h3>
          <div style={{ color: "var(--ink-secondary)", fontWeight: 500 }}>
            {founder.role} · {startup.name}
          </div>
          <div className="cell-sub">
            {startup.sector} · {startup.stage} · {startup.city}
          </div>
        </div>

        <div className="founder-detail-actions">
          {profileConfirmed ? (
            <>
              <div style={{ textAlign: "right" }}>
                <div className="section-label">Match Score</div>
                <div
                  className={`score-mono ${breakdown.is_weak_overlap ? "weak" : ""}`}
                  style={{ fontSize: 22 }}
                >
                  {total_score}/100
                </div>
              </div>
              <button
                ref={actionButtonRef}
                type="button"
                className="btn btn-primary"
                disabled={generatingDraft}
                onClick={() => onGenerateOrContinueDraft(founder.id)}
              >
                {generatingDraft
                  ? "Opening..."
                  : showDraftContinue
                    ? "Continue draft"
                    : "Draft email"}
              </button>
            </>
          ) : (
            <button type="button" className="btn btn-primary" onClick={onGoToProfile}>
              Confirm profile to draft
            </button>
          )}
        </div>
      </div>

      <p style={{ margin: "12px 0 0 0", color: "var(--ink-primary)" }}>{startup.engineering_focus}</p>
      {founder.bio_summary && (
        <p style={{ margin: "8px 0 0 0", color: "var(--ink-secondary)", fontSize: 13 }}>
          {founder.bio_summary}
        </p>
      )}

      <div className="meta-grid">
        <div>
          <div className="section-label">Source-Backed Education</div>
          <div>
            {founder.education.length > 0 ? (
              founder.education.join(", ")
            ) : (
              <span style={{ color: "var(--ink-muted)" }}>Not listed in verified source</span>
            )}
          </div>
        </div>
        <div>
          <div className="section-label">Source-Backed Past Employers</div>
          <div>
            {founder.past_employers.length > 0 ? (
              founder.past_employers.join(", ")
            ) : (
              <span style={{ color: "var(--ink-muted)" }}>Not listed in verified source</span>
            )}
          </div>
        </div>
      </div>

      <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--border-hairline)" }}>
        <div className="section-label">
          {profileConfirmed ? "Why This Match" : "Match Breakdown (Confirm a Profile to Rank)"}
        </div>
        {profileConfirmed ? (
          <>
            <p style={{ margin: "0 0 10px 0", fontSize: 13 }}>{why_match}</p>

            <div className="factor-list">
              {factors.map((factor) => {
                const pct = Math.round((factor.score / factor.max_score) * 100);
                return (
                  <div className="factor-row" key={factor.label}>
                    <div className="factor-header">
                      <span>{factor.label}</span>
                      <span className="mono-text">
                        {factor.score}/{factor.max_score}
                      </span>
                    </div>
                    <div className="factor-bar-bg">
                      <div className="factor-bar-fill" style={{ width: `${pct}%` }} />
                    </div>
                    <div className="factor-terms">
                      <span>{factor.basis}: </span>
                      <strong>
                        {factor.matched_terms.length > 0
                          ? factor.matched_terms.join(", ")
                          : "None"}
                      </strong>
                    </div>
                  </div>
                );
              })}
            </div>
          </>
        ) : (
          <p style={{ margin: 0, fontSize: 13, color: "var(--ink-secondary)" }}>
            Domain tags: {founder.focus_tags.join(", ")}. Try the sample profile or upload a résumé
            to compute a traceable match score.
          </p>
        )}
      </div>

      <div
        style={{
          marginTop: 14,
          paddingTop: 12,
          borderTop: "1px solid var(--border-hairline)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          flexWrap: "wrap",
          fontSize: 12,
          color: "var(--ink-muted)",
        }}
      >
        <div>
          Source:{" "}
          <a href={founder.source_url} target="_blank" rel="noreferrer">
            {startup.domain}
          </a>{" "}
          · Checked <span className="mono-text">{founder.checked_date}</span>
        </div>
        {match.sent_count > 0 && (
          <span className="status-pill status-test_sent">
            {match.sent_count} test send{match.sent_count > 1 ? "s" : ""} in Track
          </span>
        )}
      </div>
    </div>
  );
}
