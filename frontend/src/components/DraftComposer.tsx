import { useEffect, useState } from "react";
import { ApiError, api } from "../api/client";
import type { DraftResponse, MatchItem, OutreachRecord, SystemConfig } from "../types";

interface DraftComposerProps {
  match: MatchItem;
  draft: DraftResponse;
  initialEdits?: { subject: string; body: string };
  config: SystemConfig | null;
  onEditsChange: (founderId: number, edits: { subject: string; body: string } | null) => void;
  onDraftUpdated: (draft: DraftResponse) => void;
  onTestSent: (record: OutreachRecord) => void;
  onOpenReceipt: (record: OutreachRecord) => void;
  onOpenTrack: () => void;
}

export function DraftComposer({
  match,
  draft,
  initialEdits,
  config,
  onEditsChange,
  onDraftUpdated,
  onTestSent,
  onOpenReceipt,
  onOpenTrack,
}: DraftComposerProps) {
  const [subject, setSubject] = useState(initialEdits ? initialEdits.subject : draft.subject);
  const [body, setBody] = useState(initialEdits ? initialEdits.body : draft.body);
  const [confirmedReview, setConfirmedReview] = useState(false);
  const [saving, setSaving] = useState(false);
  const [sending, setSending] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "success" | "warn" | "error";
    text: string;
  } | null>(null);
  const [lastSentRecord, setLastSentRecord] = useState<OutreachRecord | null>(null);

  const isDirty = subject !== draft.subject || body !== draft.body;

  useEffect(() => {
    setSubject(initialEdits ? initialEdits.subject : draft.subject);
    setBody(initialEdits ? initialEdits.body : draft.body);
  }, [draft.outreach_id, draft.subject, draft.body, initialEdits]);

  useEffect(() => {
    setConfirmedReview(false);
    setLastSentRecord(null);
    if (draft.fallback_used) {
      setFeedback({
        kind: "warn",
        text: `Unsupported claim detected and replaced with grounded template: ${draft.validation_warnings.join(" ")}`,
      });
    } else {
      setFeedback(null);
    }
  }, [draft.outreach_id, draft.founder_id, draft.fallback_used, draft.validation_warnings]);

  function handleSubjectChange(next: string) {
    setSubject(next);
    if (confirmedReview) {
      setConfirmedReview(false);
    }
    if (next !== draft.subject || body !== draft.body) {
      onEditsChange(match.founder.id, { subject: next, body });
    } else {
      onEditsChange(match.founder.id, null);
    }
  }

  function handleBodyChange(next: string) {
    setBody(next);
    if (confirmedReview) {
      setConfirmedReview(false);
    }
    if (subject !== draft.subject || next !== draft.body) {
      onEditsChange(match.founder.id, { subject, body: next });
    } else {
      onEditsChange(match.founder.id, null);
    }
  }

  async function handleSaveDraft() {
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await api.saveDraft(match.founder.id, subject, body);
      onEditsChange(match.founder.id, null);
      onDraftUpdated(saved);
      setFeedback({ kind: "success", text: "Draft saved to Track." });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not save draft.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleRegenerate(confirmReplace = true) {
    if ((draft.is_manually_edited || isDirty) && confirmReplace) {
      const ok = window.confirm(
        "Replace your current edits with a freshly generated template from your confirmed profile?"
      );
      if (!ok) return;
    }

    setSaving(true);
    setFeedback(null);
    try {
      const fresh = await api.generateDraft(match.founder.id, true);
      onEditsChange(match.founder.id, null);
      onDraftUpdated(fresh);
      setFeedback({
        kind: "success",
        text: `Regenerated draft from confirmed profile v${fresh.confirmed_profile_version}.`,
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not regenerate draft.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleTestSend() {
    if (!confirmedReview || sending) return;
    setSending(true);
    setFeedback(null);

    try {
      let currentDraft = draft;
      if (isDirty) {
        currentDraft = await api.saveDraft(match.founder.id, subject, body);
        onEditsChange(match.founder.id, null);
        onDraftUpdated(currentDraft);
      }

      const idempotencyKey =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `send-${Date.now()}-${Math.random().toString(16).slice(2)}`;

      const record = await api.testSendOutreach(
        currentDraft.outreach_id,
        true,
        idempotencyKey,
        subject,
        body
      );
      setLastSentRecord(record);
      onTestSent(record);

      if (record.status === "test_sent") {
        setFeedback({
          kind: "success",
          text:
            config?.delivery_mode === "receipt_only"
              ? `Saved immutable test-send receipt for ${record.delivery_target} (${record.transport_label}).`
              : `Test email accepted by SMTP and delivered to ${record.delivery_target}.`,
        });
      } else if (record.status === "delivery_uncertain") {
        setFeedback({
          kind: "warn",
          text:
            record.last_error ||
            "Delivery timed out; status is Delivery Uncertain. Inspect Mailpit before sending again.",
        });
      } else {
        setFeedback({
          kind: "error",
          text: `${record.last_error || "Test send failed."} Next step: check that Mailpit is running on port ${config?.smtp_port || 1025}, then retry manually.`,
        });
      }
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Test send request failed.",
      });
    } finally {
      setSending(false);
    }
  }

  const recipientAddress = config?.test_inbox_address || "firstnote-test@localhost";
  const isReceiptOnly = config?.delivery_mode === "receipt_only";

  return (
    <div aria-label="Outreach draft composer">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 8,
          marginBottom: 8,
        }}
      >
        <div className="cell-sub" style={{ margin: 0 }}>
          {match.founder.role} · {match.startup.sector}
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {isDirty && <span className="status-pill status-draft">Unsaved edits</span>}
          {draft.is_stale_profile && (
            <span className="status-pill status-delivery_uncertain">
              Older profile (v{draft.profile_version})
            </span>
          )}
        </div>
      </div>

      <div className="composer-context">
        <div>
          <strong>Why this note:</strong> {draft.concrete_reason}
        </div>
        <span className={`status-pill status-${lastSentRecord ? lastSentRecord.status : draft.status}`}>
          {lastSentRecord ? lastSentRecord.status : draft.status}
        </span>
      </div>

      {draft.is_stale_profile && (
        <div className="banner warn" role="status">
          <span>
            Generated from older confirmed profile v{draft.profile_version}; active profile is v
            {draft.confirmed_profile_version}.
          </span>
          <button
            type="button"
            className="btn btn-sm"
            disabled={saving || sending}
            onClick={() => void handleRegenerate(true)}
          >
            Regenerate from v{draft.confirmed_profile_version}
          </button>
        </div>
      )}

      {feedback && (
        <div className={`banner ${feedback.kind}`} role="status">
          <span>{feedback.text}</span>
          {lastSentRecord && (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onOpenReceipt(lastSentRecord)}
              >
                View Receipt
              </button>
              {!isReceiptOnly && config?.mailpit_url && (
                <a
                  href={config.mailpit_url}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-sm"
                >
                  Open Mailpit
                </a>
              )}
              <button type="button" className="btn btn-sm" onClick={onOpenTrack}>
                View in Track
              </button>
            </div>
          )}
        </div>
      )}

      <div className="field-group">
        <label htmlFor="draft-subject" className="field-label">
          Subject
        </label>
        <input
          id="draft-subject"
          type="text"
          className="input"
          value={subject}
          onChange={(e) => handleSubjectChange(e.target.value)}
          maxLength={200}
        />
      </div>

      <div className="field-group">
        <label htmlFor="draft-body" className="field-label">
          Plain-Text Email Body
        </label>
        <textarea
          id="draft-body"
          rows={10}
          className="textarea"
          value={body}
          onChange={(e) => handleBodyChange(e.target.value)}
          maxLength={4000}
        />
      </div>

      <div className="composer-actions-row">
        <button
          type="button"
          className="btn"
          disabled={saving || sending}
          onClick={() => void handleSaveDraft()}
        >
          {saving ? "Saving..." : "Save Draft"}
        </button>
        <button
          type="button"
          className="btn"
          disabled={saving || sending}
          onClick={() => void handleRegenerate(true)}
        >
          Reset to Grounded Template
        </button>
      </div>

      <div className="send-guard-box">
        <div className="section-label" style={{ margin: 0 }}>
          Review Test Send
        </div>

        <div className="review-snapshot">
          <div>
            <strong>Founder context:</strong> {match.founder.name} ({match.founder.role}) ·{" "}
            {match.startup.name}
          </div>
          <div>
            <strong>Actual recipient (server-enforced):</strong>{" "}
            <span className="mono-text">{recipientAddress}</span>
          </div>
          <div>
            <strong>Transport:</strong>{" "}
            {isReceiptOnly
              ? "Isolated preview receipt (Mailpit disabled in public preview)"
              : `Local Mailpit SMTP (${config?.smtp_host || "localhost"}:${config?.smtp_port || 1025})`}
          </div>
          <div>
            <strong>Subject to send:</strong> {subject}
          </div>
          <details>
            <summary style={{ cursor: "pointer", fontWeight: 500 }}>
              Preview exact plain-text body
            </summary>
            <pre className="review-body-preview">{body}</pre>
          </details>
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={confirmedReview}
            onChange={(e) => setConfirmedReview(e.target.checked)}
            disabled={sending || lastSentRecord?.status === "test_sent"}
          />
          <span>
            I reviewed {match.founder.name}&apos;s context and the exact subject and body above, and
            confirm this test send to <span className="mono-text">{recipientAddress}</span>.
          </span>
        </label>

        {!confirmedReview && isDirty && (
          <div className="cell-sub">
            Draft edited — check the confirmation box above before sending.
          </div>
        )}

        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-primary"
            disabled={
              lastSentRecord?.status === "test_sent" ||
              lastSentRecord?.status === "delivery_uncertain" ||
              !confirmedReview ||
              sending ||
              !subject.trim() ||
              !body.trim()
            }
            onClick={() => void handleTestSend()}
          >
            {sending
              ? "Sending..."
              : isReceiptOnly
                ? "Create Test Receipt"
                : "Send Test Email"}
          </button>
        </div>
      </div>
    </div>
  );
}
