export type OutreachStatus = "draft" | "test_sent" | "failed" | "delivery_uncertain";

export interface ProfileSnapshot {
  full_name: string;
  headline: string;
  target_role: string;
  education: string[];
  employers: string[];
  skills: string[];
  interests: string[];
  source_type: string;
}

export interface Profile {
  id: number;
  full_name: string;
  headline: string;
  target_role: string;
  education: string[];
  employers: string[];
  skills: string[];
  interests: string[];
  source_type: string;
  confirmed: boolean;
  confirmed_version: number;
  has_pending_draft: boolean;
  confirmed_profile: ProfileSnapshot | null;
  updated_at: string;
}

export interface ProfileUpdatePayload {
  full_name: string;
  headline: string;
  target_role: string;
  education: string[];
  employers: string[];
  skills: string[];
  interests: string[];
  confirmed: boolean;
}

export interface PDFUploadResponse {
  profile: Profile;
  warnings: string[];
  message: string;
}

export interface ScoreFactor {
  label: string;
  basis: string;
  score: number;
  max_score: number;
  matched_terms: string[];
}

export interface MatchBreakdown {
  sector: ScoreFactor;
  skill_role: ScoreFactor;
  shared_background: ScoreFactor;
  is_weak_overlap: boolean;
  honest_reason: string;
}

export interface StartupSummary {
  id: number;
  name: string;
  domain: string;
  website_url: string;
  sector: string;
  stage: string;
  city: string;
  engineering_focus: string;
  selection_criteria_tag: string;
  source_url: string;
  checked_date: string;
}

export interface FounderDetail {
  id: number;
  startup_id: number;
  name: string;
  role: string;
  education: string[];
  past_employers: string[];
  focus_tags: string[];
  bio_summary: string;
  source_url: string;
  checked_date: string;
}

export interface StartupsDirectoryResponse {
  verified_startup_count: number;
  verified_founder_count: number;
  selection_criteria: string;
  items: Array<{
    startup: StartupSummary;
    founders: FounderDetail[];
  }>;
}

export interface MatchItem {
  founder: FounderDetail;
  startup: StartupSummary;
  total_score: number;
  why_match: string;
  table_signal: string;
  has_active_draft: boolean;
  sent_count: number;
  breakdown: MatchBreakdown;
}

export interface MatchesResponse {
  profile_confirmed: boolean;
  confirmed_version: number;
  confirmed_profile_name: string | null;
  has_pending_draft: boolean;
  pending_draft_name: string | null;
  verified_startup_count: number;
  verified_founder_count: number;
  selection_criteria: string;
  matches: MatchItem[];
}

export interface DraftResponse {
  outreach_id: number;
  founder_id: number;
  subject: string;
  body: string;
  status: OutreachStatus;
  concrete_reason: string;
  profile_version: number;
  confirmed_profile_version: number;
  is_stale_profile: boolean;
  is_manually_edited: boolean;
  fallback_used: boolean;
  validation_warnings: string[];
}

export interface OutreachRecord {
  id: number;
  founder_id: number;
  founder_name: string;
  founder_role: string;
  startup_name: string;
  startup_sector: string;
  subject: string;
  body: string;
  status: OutreachStatus;
  delivery_target: string;
  message_id: string;
  transport_label: string;
  last_error: string | null;
  outcome: string;
  notes: string;
  profile_version: number;
  is_stale_profile: boolean;
  is_manually_edited: boolean;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SystemConfig {
  delivery_mode: "smtp" | "receipt_only";
  test_inbox_address: string;
  mailpit_url: string;
  smtp_host: string;
  smtp_port: number;
  delivery_mode_notice: string;
  session_notice: string;
}
