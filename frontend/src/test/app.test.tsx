import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { formatTimestampIST } from "../components/OutreachTracker";

const mockConfig = {
  delivery_mode: "smtp",
  test_inbox_address: "firstnote-test@localhost",
  mailpit_url: "http://localhost:8025",
  smtp_host: "localhost",
  smtp_port: 1025,
  delivery_mode_notice: "Test inbox only",
  session_notice: "Isolated browser session.",
};

const mockProfile = {
  id: 1,
  full_name: "Aarav Kulkarni",
  headline: "Backend Engineer",
  target_role: "Backend Engineer",
  education: ["IIT Bombay"],
  employers: ["Gojek"],
  skills: ["Python", "OpenTelemetry"],
  interests: ["DevTools"],
  source_type: "demo_seed",
  confirmed: true,
  confirmed_version: 1,
  has_pending_draft: false,
  confirmed_profile: {
    full_name: "Aarav Kulkarni",
    headline: "Backend Engineer",
    target_role: "Backend Engineer",
    education: ["IIT Bombay"],
    employers: ["Gojek"],
    skills: ["Python", "OpenTelemetry"],
    interests: ["DevTools"],
    source_type: "demo_seed",
  },
  updated_at: "2026-12-06T00:00:00Z",
};

const mockMatches = {
  profile_confirmed: true,
  confirmed_version: 1,
  confirmed_profile_name: "Aarav Kulkarni",
  has_pending_draft: false,
  pending_draft_name: null,
  verified_startup_count: 14,
  verified_founder_count: 14,
  selection_criteria: "Engineering-driven Indian startups.",
  matches: [
    {
      founder: {
        id: 2,
        startup_id: 2,
        name: "Ankit Nayan",
        role: "Co-founder & CTO",
        education: ["IIT Delhi"],
        past_employers: [],
        focus_tags: ["OpenTelemetry", "Observability"],
        bio_summary: "Leads technical architecture at SigNoz.",
        source_url: "https://signoz.io/",
        checked_date: "2026-12-06",
      },
      startup: {
        id: 2,
        name: "SigNoz",
        domain: "signoz.io",
        website_url: "https://signoz.io/",
        sector: "DevTools & Observability",
        stage: "Series A",
        city: "Bengaluru",
        engineering_focus: "OpenTelemetry-native open-source APM.",
        selection_criteria_tag: "Open-source telemetry",
        source_url: "https://signoz.io/",
        checked_date: "2026-12-06",
      },
      total_score: 48,
      why_match: "Sector fit on DevTools; company-fit signals for OpenTelemetry.",
      table_signal: "Sector fit: DevTools & Observability",
      has_active_draft: false,
      sent_count: 0,
      breakdown: {
        sector: {
          label: "Sector & interest fit",
          basis: "Applicant interests vs verified startup sector (DevTools & Observability)",
          score: 18,
          max_score: 35,
          matched_terms: ["DevTools"],
        },
        skill_role: {
          label: "Company-fit engineering signals",
          basis: "Applicant confirmed skills vs verified engineering focus & domain tags",
          score: 30,
          max_score: 40,
          matched_terms: ["OpenTelemetry"],
        },
        shared_background: {
          label: "Shared verified background",
          basis: "Confirmed applicant education/employers vs source-backed founder records",
          score: 0,
          max_score: 25,
          matched_terms: [],
        },
        is_weak_overlap: false,
        honest_reason: "Sector fit on DevTools; company-fit signals for OpenTelemetry.",
      },
    },
  ],
};

describe("FirstNote App", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/config")) {
          return new Response(JSON.stringify(mockConfig), { status: 200 });
        }
        if (url.endsWith("/api/profile")) {
          return new Response(JSON.stringify(mockProfile), { status: 200 });
        }
        if (url.endsWith("/api/startups")) {
          return new Response(
            JSON.stringify({
              verified_startup_count: 14,
              verified_founder_count: 14,
              selection_criteria: "Engineering-driven Indian startups.",
              items: [],
            }),
            { status: 200 }
          );
        }
        if (url.endsWith("/api/matches")) {
          return new Response(JSON.stringify(mockMatches), { status: 200 });
        }
        if (url.endsWith("/api/outreach")) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes("/api/drafts/founder/")) {
          return new Response(JSON.stringify({ draft: null }), { status: 200 });
        }
        return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
      })
    );
  });

  it("renders Discover with founder detail, clears stale detail on zero-results filter, and formats IST timestamps", async () => {
    render(<App />);
    expect(screen.getByText("FirstNote")).toBeInTheDocument();
    expect(screen.queryByText(/Test Inbox:/i)).not.toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/14 verified Indian startups/i)).toBeInTheDocument();
    });

    expect(screen.getAllByText("SigNoz").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Ankit Nayan").length).toBeGreaterThan(0);
    expect(screen.getByText("48/100")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Draft email/i })).toBeInTheDocument();

    // Filtering to zero results clears stale founder detail and shows Clear Filters
    const searchInput = screen.getByPlaceholderText(/Filter by startup/i);
    fireEvent.change(searchInput, { target: { value: "NonExistentStartupXYZ" } });

    expect(screen.getByText(/No startups match your current filter/i)).toBeInTheDocument();
    expect(screen.queryByLabelText("Founder detail")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Clear Filters/i }));
    expect(screen.getByLabelText("Founder detail")).toBeInTheDocument();

    // Explicit IST timestamp formatting check
    expect(formatTimestampIST("2026-12-05T22:24:00Z")).toContain("IST");
  });
});
