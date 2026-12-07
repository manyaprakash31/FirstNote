import { useEffect, useRef } from "react";
import type { OutreachRecord } from "../types";
import { formatTimestampIST } from "./OutreachTracker";

interface ReceiptModalProps {
  record: OutreachRecord;
  onClose: () => void;
}

export function ReceiptModal({ record, onClose }: ReceiptModalProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    closeBtnRef.current?.focus();
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const statusHeading =
    record.status === "test_sent"
      ? "Test-Send Receipt"
      : record.status === "delivery_uncertain"
        ? "Delivery Uncertain Record"
        : "Failed Send Record";

  return (
    <div
      className="drawer-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="receipt-dialog-title"
      >
        <div className="drawer-header">
          <div>
            <p className="section-label" style={{ margin: 0 }}>
              Read-Only Stored Snapshot
            </p>
            <h3 id="receipt-dialog-title" className="drawer-title">
              {statusHeading}
            </h3>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn btn-sm"
            onClick={onClose}
            aria-label="Close receipt"
          >
            Close
          </button>
        </div>

        <div className="drawer-body">
          <div className="receipt-meta-grid">
            <div>
              <div className="section-label">Recipient (Server-Enforced)</div>
              <div className="mono-text">{record.delivery_target || "Not sent"}</div>
            </div>
            <div>
              <div className="section-label">Transport</div>
              <div>{record.transport_label || "Test transport"}</div>
            </div>
            <div>
              <div className="section-label">Founder &amp; Startup</div>
              <div>
                {record.founder_name} ({record.founder_role}) · {record.startup_name}
              </div>
            </div>
            <div>
              <div className="section-label">Timestamp</div>
              <div>
                {record.sent_at
                  ? `Accepted: ${formatTimestampIST(record.sent_at)}`
                  : `Recorded: ${formatTimestampIST(record.updated_at)}`}
              </div>
            </div>
            <div>
              <div className="section-label">Profile Version</div>
              <div className="mono-text">v{record.profile_version}</div>
            </div>
            <div>
              <div className="section-label">Message-ID</div>
              <div className="mono-text" style={{ overflowWrap: "anywhere" }}>
                {record.message_id || "—"}
              </div>
            </div>
          </div>

          {record.last_error && (
            <div className="banner warn" role="status" style={{ marginTop: 12 }}>
              <span>{record.last_error}</span>
            </div>
          )}

          <div style={{ marginTop: 14 }}>
            <div className="section-label">Exact Stored Subject</div>
            <div className="receipt-subject-box">{record.subject}</div>
          </div>

          <div style={{ marginTop: 12 }}>
            <div className="section-label">Exact Stored Plain-Text Body</div>
            <pre className="receipt-body-box">{record.body}</pre>
          </div>
        </div>
      </div>
    </div>
  );
}
