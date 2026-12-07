import { useEffect, useRef } from "react";
import type { DraftResponse, MatchItem, OutreachRecord, SystemConfig } from "../types";
import { DraftComposer } from "./DraftComposer";

interface DraftDrawerProps {
  open: boolean;
  match: MatchItem;
  draft: DraftResponse;
  initialEdits?: { subject: string; body: string };
  config: SystemConfig | null;
  onClose: () => void;
  onEditsChange: (founderId: number, edits: { subject: string; body: string } | null) => void;
  onDraftUpdated: (draft: DraftResponse) => void;
  onTestSent: (record: OutreachRecord) => void;
  onOpenReceipt: (record: OutreachRecord) => void;
  onOpenTrack: () => void;
}

export function DraftDrawer({
  open,
  match,
  draft,
  initialEdits,
  config,
  onClose,
  onEditsChange,
  onDraftUpdated,
  onTestSent,
  onOpenReceipt,
  onOpenTrack,
}: DraftDrawerProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!open) return;
    closeBtnRef.current?.focus();

    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="drawer-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <aside
        className="draft-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-composer-title"
      >
        <div className="drawer-header">
          <div style={{ minWidth: 0 }}>
            <p className="section-label" style={{ margin: 0 }}>
              Draft Composer
            </p>
            <h3 id="drawer-composer-title" className="drawer-title">
              {match.founder.name} · {match.startup.name}
            </h3>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn btn-sm"
            onClick={onClose}
            aria-label="Close composer"
          >
            Close (Esc)
          </button>
        </div>

        <div className="drawer-body">
          <DraftComposer
            match={match}
            draft={draft}
            initialEdits={initialEdits}
            config={config}
            onEditsChange={onEditsChange}
            onDraftUpdated={onDraftUpdated}
            onTestSent={onTestSent}
            onOpenReceipt={onOpenReceipt}
            onOpenTrack={onOpenTrack}
          />
        </div>
      </aside>
    </div>
  );
}
