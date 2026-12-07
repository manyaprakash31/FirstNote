import { useEffect, useState } from "react";
import { ApiError, api } from "../api/client";
import type { OutreachRecord, SystemConfig } from "../types";

interface OutreachTrackerProps {
  records: OutreachRecord[];
  loading: boolean;
  config: SystemConfig | null;
  onRecordUpdated: (updated: OutreachRecord) => void;
  onContinueDraftInDiscover: (founderId: number) => void;
  onViewReceipt: (record: OutreachRecord, triggerEl: HTMLButtonElement) => void;
}

const OUTCOME_OPTIONS = [
  "",
  "Pending Review",
  "Reviewed Copy",
  "Ready for Manual Send",
  "Archived",
];

function formatStatusLabel(status: OutreachRecord["status"]): string {
  switch (status) {
    case "draft":
      return "Draft";
    case "test_sent":
      return "Test Sent";
    case "failed":
      return "Failed";
    case "delivery_uncertain":
      return "Delivery Uncertain";
  }
}

function formatRecordRole(rec: OutreachRecord): string {
  if (rec.status === "draft") {
    return rec.is_stale_profile
      ? `Current Editable Draft (older profile v${rec.profile_version})`
      : `Current Editable Draft (profile v${rec.profile_version})`;
  }
  if (rec.status === "test_sent") {
    return `Immutable Sent Snapshot (profile v${rec.profile_version})`;
  }
  if (rec.status === "delivery_uncertain") {
    return `Delivery Uncertain Snapshot (profile v${rec.profile_version})`;
  }
  return `Failed Send Attempt (profile v${rec.profile_version})`;
}

export function formatTimestampIST(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  const formatted = new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(date);
  return `${formatted.replace(" am", " AM").replace(" pm", " PM")} IST`;
}

export function OutreachTracker({
  records,
  loading,
  config,
  onRecordUpdated,
  onContinueDraftInDiscover,
  onViewReceipt,
}: OutreachTrackerProps) {
  const [edits, setEdits] = useState<Record<number, { outcome: string; notes: string }>>({});
  const [savingId, setSavingId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{ kind: "success" | "error"; text: string } | null>(
    null
  );

  useEffect(() => {
    const next: Record<number, { outcome: string; notes: string }> = {};
    for (const rec of records) {
      next[rec.id] = { outcome: rec.outcome || "", notes: rec.notes || "" };
    }
    setEdits(next);
  }, [records]);

  async function handleSaveTracking(recordId: number) {
    const edit = edits[recordId];
    if (!edit) return;
    setSavingId(recordId);
    setFeedback(null);
    try {
      const updated = await api.updateOutreachTracking(recordId, edit.outcome, edit.notes);
      onRecordUpdated(updated);
      setFeedback({
        kind: "success",
        text: `Saved outcome and notes for ${updated.startup_name}.`,
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not save tracking update.",
      });
    } finally {
      setSavingId(null);
    }
  }

  const isSmtp = config?.delivery_mode === "smtp";

  return (
    <section aria-labelledby="track-heading">
      <div className="page-header">
        <div>
          <h2 id="track-heading" className="page-title">
            Outreach Track
          </h2>
          <p className="page-lead">
            Immutable test-send receipts separated from current editable drafts, with persistent
            outcome and review notes.
          </p>
        </div>
        {isSmtp && config?.mailpit_url && (
          <a href={config.mailpit_url} target="_blank" rel="noreferrer" className="btn">
            Open Mailpit Inbox
          </a>
        )}
      </div>

      <div className="banner info">
        <span>
          <strong>About Test Sends:</strong>{" "}
          {isSmtp
            ? `A Test Sent receipt confirms the local SMTP server accepted the message for ${config?.test_inbox_address || "firstnote-test@localhost"}. Sent snapshots never mutate when your profile changes.`
            : "Public preview mode stores an immutable read-only test receipt without sending external emails. Sent snapshots never mutate when your profile changes."}
        </span>
      </div>

      {feedback && (
        <div
          className={`banner ${feedback.kind}`}
          role={feedback.kind === "error" ? "alert" : "status"}
        >
          <span>{feedback.text}</span>
        </div>
      )}

      {loading ? (
        <div className="card" role="status">
          Loading outreach history...
        </div>
      ) : records.length === 0 ? (
        <div className="card empty-state">
          No outreach drafts or test sends recorded in this browser session yet. Open Discover to
          draft your first note.
        </div>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Startup &amp; Founder</th>
                <th scope="col">Subject, Snapshot &amp; Status</th>
                <th scope="col">Delivery Context</th>
                <th scope="col">Outcome</th>
                <th scope="col">Notes</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {records.map((rec) => {
                const edit = edits[rec.id] || { outcome: rec.outcome, notes: rec.notes };
                return (
                  <tr key={rec.id} style={{ cursor: "default" }}>
                    <td className="startup-cell">
                      <div className="startup-name">{rec.startup_name}</div>
                      <div className="cell-sub">
                        {rec.founder_name} · {rec.founder_role}
                      </div>
                    </td>
                    <td style={{ maxWidth: 300 }}>
                      <div style={{ fontWeight: 500, marginBottom: 4 }}>{rec.subject}</div>
                      <div className="cell-sub" style={{ marginBottom: 6 }}>
                        {formatRecordRole(rec)}
                      </div>
                      <span className={`status-pill status-${rec.status}`}>
                        {formatStatusLabel(rec.status)}
                      </span>
                      {rec.last_error && (
                        <div className="cell-sub" style={{ color: "var(--status-failed-ink)" }}>
                          {rec.last_error}
                        </div>
                      )}
                    </td>
                    <td>
                      <div className="mono-text">{rec.delivery_target || "Not sent"}</div>
                      <div className="cell-sub">
                        {rec.sent_at
                          ? `Accepted: ${formatTimestampIST(rec.sent_at)}`
                          : `Updated: ${formatTimestampIST(rec.updated_at)}`}
                      </div>
                    </td>
                    <td style={{ minWidth: 165 }}>
                      <select
                        aria-label={`Outcome for ${rec.startup_name}`}
                        className="select"
                        value={edit.outcome}
                        onChange={(e) =>
                          setEdits((prev) => ({
                            ...prev,
                            [rec.id]: { ...edit, outcome: e.target.value },
                          }))
                        }
                      >
                        {OUTCOME_OPTIONS.map((opt) => (
                          <option key={opt || "none"} value={opt}>
                            {opt || "Select outcome..."}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td style={{ minWidth: 210 }}>
                      <textarea
                        aria-label={`Notes for ${rec.startup_name}`}
                        rows={2}
                        className="textarea"
                        value={edit.notes}
                        onChange={(e) =>
                          setEdits((prev) => ({
                            ...prev,
                            [rec.id]: { ...edit, notes: e.target.value },
                          }))
                        }
                        placeholder="Add review notes..."
                      />
                    </td>
                    <td>
                      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <button
                          type="button"
                          className="btn btn-sm"
                          disabled={savingId === rec.id}
                          onClick={() => void handleSaveTracking(rec.id)}
                        >
                          {savingId === rec.id ? "Saving..." : "Save"}
                        </button>
                        {rec.status === "draft" ? (
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => onContinueDraftInDiscover(rec.founder_id)}
                          >
                            Continue Draft
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={(e) => onViewReceipt(rec, e.currentTarget)}
                          >
                            View Receipt
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
