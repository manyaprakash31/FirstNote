import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import type { Profile, SystemConfig } from "../types";

interface ProfileWorkspaceProps {
  profile: Profile | null;
  config: SystemConfig | null;
  onProfileSaved: (profile: Profile) => void;
  onProceedToDiscover: () => void;
}

function listToText(items: string[]): string {
  return items.join(", ");
}

function textToList(raw: string): string[] {
  return raw
    .split(/[,\n]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

export function ProfileWorkspace({
  profile,
  config,
  onProfileSaved,
  onProceedToDiscover,
}: ProfileWorkspaceProps) {
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [educationText, setEducationText] = useState("");
  const [employersText, setEmployersText] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [interestsText, setInterestsText] = useState("");

  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (profile) {
      setFullName(profile.full_name);
      setHeadline(profile.headline);
      setTargetRole(profile.target_role);
      setEducationText(listToText(profile.education));
      setEmployersText(listToText(profile.employers));
      setSkillsText(listToText(profile.skills));
      setInterestsText(listToText(profile.interests));
    } else {
      setFullName("");
      setHeadline("");
      setTargetRole("");
      setEducationText("");
      setEmployersText("");
      setSkillsText("");
      setInterestsText("");
    }
  }, [profile]);

  const hasUnsavedEdits = useMemo(() => {
    if (!profile) {
      return Boolean(
        fullName.trim() ||
          headline.trim() ||
          targetRole.trim() ||
          educationText.trim() ||
          employersText.trim() ||
          skillsText.trim() ||
          interestsText.trim()
      );
    }
    return (
      fullName.trim() !== profile.full_name.trim() ||
      headline.trim() !== profile.headline.trim() ||
      targetRole.trim() !== profile.target_role.trim() ||
      educationText.trim() !== listToText(profile.education).trim() ||
      employersText.trim() !== listToText(profile.employers).trim() ||
      skillsText.trim() !== listToText(profile.skills).trim() ||
      interestsText.trim() !== listToText(profile.interests).trim()
    );
  }, [
    profile,
    fullName,
    headline,
    targetRole,
    educationText,
    employersText,
    skillsText,
    interestsText,
  ]);

  async function handleTrySampleProfile() {
    setSaving(true);
    setErrorMessage(null);
    setStatusMessage(null);
    setWarnings([]);
    try {
      const sample = await api.loadSampleProfile(false);
      onProfileSaved(sample);
      setStatusMessage(
        "Loaded fictional sample profile (Aarav Kulkarni). Review the fields below and click Confirm Profile & Match."
      );
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Could not load sample profile.");
    } finally {
      setSaving(false);
    }
  }

  async function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setUploading(true);
    setErrorMessage(null);
    setStatusMessage(null);
    setWarnings([]);

    try {
      const result = await api.uploadProfilePdf(file);
      onProfileSaved(result.profile);
      setWarnings(result.warnings);
      setStatusMessage(result.message);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage(
          "Could not upload PDF. Your current form and confirmed profile were kept intact."
        );
      }
    } finally {
      setUploading(false);
    }
  }

  async function handleSave(confirm: boolean) {
    if (!fullName.trim()) {
      setErrorMessage("Full name is required before saving your profile.");
      return;
    }

    setSaving(true);
    setErrorMessage(null);
    setStatusMessage(null);

    try {
      const saved = await api.saveProfile({
        full_name: fullName.trim(),
        headline: headline.trim(),
        target_role: targetRole.trim(),
        education: textToList(educationText),
        employers: textToList(employersText),
        skills: textToList(skillsText),
        interests: textToList(interestsText),
        confirmed: confirm,
      });
      onProfileSaved(saved);
      setWarnings([]);
      setStatusMessage(
        confirm
          ? `Confirmed profile v${saved.confirmed_version}. Discover matches and new drafts now use this profile.`
          : "Saved pending profile draft."
      );
      if (confirm) {
        onProceedToDiscover();
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Failed to save profile.");
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleDiscardDraft() {
    setSaving(true);
    setErrorMessage(null);
    setStatusMessage(null);
    setWarnings([]);
    try {
      const reverted = await api.discardProfileDraft();
      onProfileSaved(reverted);
      setStatusMessage(
        `Discarded pending draft and reverted form to confirmed profile v${reverted.confirmed_version}.`
      );
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Could not discard pending draft.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section aria-labelledby="profile-heading">
      <div className="page-header">
        <div>
          <h2 id="profile-heading" className="page-title">
            Applicant Profile
          </h2>
          <p className="page-lead">
            Try the fictional sample profile, upload a text-based PDF résumé, or enter your
            background manually. Confirm extracted facts before ranking founders.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn"
            disabled={saving || uploading}
            onClick={() => void handleTrySampleProfile()}
          >
            Try sample profile
          </button>
          <button
            type="button"
            className="btn"
            disabled={saving || uploading}
            onClick={() => fileInputRef.current?.click()}
          >
            Upload résumé
          </button>
          {profile?.confirmed && (
            <button type="button" className="btn btn-primary" onClick={onProceedToDiscover}>
              Open Discover Matches
            </button>
          )}
        </div>
      </div>

      <div className="profile-state-strip" role="status">
        <div>
          <span className="section-label" style={{ display: "inline", marginRight: 8 }}>
            Active Confirmed Profile:
          </span>
          {profile?.confirmed_profile ? (
            <span>
              <strong>
                v{profile.confirmed_version} · {profile.confirmed_profile.full_name}
              </strong>{" "}
              ({profile.confirmed_profile.skills.slice(0, 4).join(", ") || "no skills listed"})
            </span>
          ) : (
            <span>None confirmed yet</span>
          )}
        </div>
        <div className="profile-state-badges">
          {profile?.has_pending_draft && (
            <span className="status-pill status-delivery_uncertain">
              Saved Draft Pending Confirmation
            </span>
          )}
          {hasUnsavedEdits && <span className="status-pill status-draft">Unsaved Form Edits</span>}
          {!profile?.has_pending_draft && !hasUnsavedEdits && profile?.confirmed && (
            <span className="status-pill status-test_sent">Up to Date</span>
          )}
        </div>
      </div>

      {profile?.has_pending_draft && (
        <div className="banner warn" role="status">
          <span>
            <strong>Pending draft awaiting confirmation:</strong>{" "}
            {profile.confirmed_profile
              ? `Discover is still using your last confirmed profile (v${profile.confirmed_version}: ${profile.confirmed_profile.full_name}) until you confirm the fields below.`
              : "Review and confirm the extracted or sample fields below before ranking founders."}
          </span>
          {profile.confirmed_profile && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={saving}
              onClick={() => void handleDiscardDraft()}
            >
              Discard Pending Draft
            </button>
          )}
        </div>
      )}

      {statusMessage && (
        <div className="banner success" role="status">
          <span>{statusMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div className="banner error" role="alert">
          <span>{errorMessage}</span>
        </div>
      )}

      {warnings.length > 0 && (
        <div className="banner info" role="status">
          <div>
            <strong>Extraction notes:</strong> {warnings.join(" ")}
          </div>
        </div>
      )}

      <div className="profile-grid">
        <div className="card">
          <p className="section-label">PDF Résumé Upload</p>
          <p style={{ marginTop: 0, color: "var(--ink-secondary)" }}>
            Text-based PDFs up to 5 MB and 10 pages are parsed in memory. The original file is
            dropped immediately after extraction.
          </p>

          <div className="field-group">
            <label htmlFor="cv-upload-input" className="field-label">
              Choose PDF Résumé
            </label>
            <input
              ref={fileInputRef}
              id="cv-upload-input"
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
              disabled={uploading}
              className="input"
            />
          </div>

          {uploading && (
            <p className="cell-sub" role="status">
              Extracting text from PDF in memory...
            </p>
          )}

          <div
            style={{
              marginTop: 14,
              paddingTop: 12,
              borderTop: "1px solid var(--border-hairline)",
              fontSize: 12,
              color: "var(--ink-muted)",
            }}
          >
            Scanned, password-protected, oversized, or malformed PDFs are rejected without altering
            your current form or confirmed profile.
          </div>

          {config?.session_notice && (
            <div
              style={{
                marginTop: 12,
                paddingTop: 10,
                borderTop: "1px solid var(--border-hairline)",
                fontSize: 12,
                color: "var(--ink-muted)",
              }}
            >
              {config.session_notice}
            </div>
          )}
        </div>

        <form
          className="card"
          onSubmit={(e) => {
            e.preventDefault();
            void handleSave(true);
          }}
        >
          <p className="section-label">
            Editable Profile Fields (
            {profile?.source_type === "demo_seed"
              ? "Fictional Sample"
              : profile?.source_type || "Manual"}
            )
          </p>

          <div className="form-grid-2">
            <div className="field-group">
              <label htmlFor="profile-full-name" className="field-label">
                Full Name *
              </label>
              <input
                id="profile-full-name"
                type="text"
                className="input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                maxLength={120}
              />
            </div>

            <div className="field-group">
              <label htmlFor="profile-target-role" className="field-label">
                Target Role
              </label>
              <input
                id="profile-target-role"
                type="text"
                className="input"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                placeholder="e.g. Backend Software Engineer"
                maxLength={120}
              />
            </div>
          </div>

          <div className="field-group">
            <label htmlFor="profile-headline" className="field-label">
              Headline
            </label>
            <input
              id="profile-headline"
              type="text"
              className="input"
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
              placeholder="e.g. Backend & AI Infrastructure Engineer"
              maxLength={200}
            />
          </div>

          <div className="form-grid-2">
            <div className="field-group">
              <label htmlFor="profile-education" className="field-label">
                Education (comma-separated)
              </label>
              <textarea
                id="profile-education"
                rows={2}
                className="textarea"
                value={educationText}
                onChange={(e) => setEducationText(e.target.value)}
                placeholder="e.g. IIT Bombay — B.Tech Computer Science"
              />
            </div>

            <div className="field-group">
              <label htmlFor="profile-employers" className="field-label">
                Past Employers (comma-separated)
              </label>
              <textarea
                id="profile-employers"
                rows={2}
                className="textarea"
                value={employersText}
                onChange={(e) => setEmployersText(e.target.value)}
                placeholder="e.g. Gojek, Freshworks"
              />
            </div>
          </div>

          <div className="form-grid-2">
            <div className="field-group">
              <label htmlFor="profile-skills" className="field-label">
                Skills (comma-separated)
              </label>
              <textarea
                id="profile-skills"
                rows={3}
                className="textarea"
                value={skillsText}
                onChange={(e) => setSkillsText(e.target.value)}
                placeholder="e.g. Python, TypeScript, FastAPI, PostgreSQL, OpenTelemetry"
              />
            </div>

            <div className="field-group">
              <label htmlFor="profile-interests" className="field-label">
                Sector &amp; Product Interests (comma-separated)
              </label>
              <textarea
                id="profile-interests"
                rows={3}
                className="textarea"
                value={interestsText}
                onChange={(e) => setInterestsText(e.target.value)}
                placeholder="e.g. AI Infrastructure, DevTools, Observability"
              />
            </div>
          </div>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 8 }}>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Confirming..." : "Confirm Profile & Match"}
            </button>
            <button
              type="button"
              className="btn"
              disabled={saving}
              onClick={() => void handleSave(false)}
            >
              Save Draft Only
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
