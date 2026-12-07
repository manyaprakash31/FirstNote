import re
from dataclasses import dataclass

from app.models import ApplicantProfile, Founder, Startup
from app.schemas import MatchBreakdown, MatchItem, ScoreFactor


@dataclass
class ConfirmedProfileView:
    """Normalized read-only view of the applicant's last confirmed profile."""

    full_name: str
    headline: str
    target_role: str
    education: list[str]
    employers: list[str]
    skills: list[str]
    interests: list[str]


def extract_confirmed_profile(profile: ApplicantProfile) -> ConfirmedProfileView | None:
    snapshot = profile.get_confirmed_snapshot()
    if snapshot is None:
        return None
    return ConfirmedProfileView(
        full_name=str(snapshot.get("full_name", "")),
        headline=str(snapshot.get("headline", "")),
        target_role=str(snapshot.get("target_role", "")),
        education=[str(x) for x in snapshot.get("education", []) if str(x).strip()],
        employers=[str(x) for x in snapshot.get("employers", []) if str(x).strip()],
        skills=[str(x) for x in snapshot.get("skills", []) if str(x).strip()],
        interests=[str(x) for x in snapshot.get("interests", []) if str(x).strip()],
    )


# Specific domain concept clusters (deliberately excludes generic tokens like "infrastructure" or "data")
SECTOR_CLUSTERS: dict[str, set[str]] = {
    "ai_infra": {
        "ai infrastructure",
        "ai cloud",
        "foundation models",
        "generative ai",
        "voice ai",
        "computer vision",
        "ai agents",
        "ai gateway",
        "gpu cloud",
        "llm",
        "llms",
        "mlops",
    },
    "devtools": {
        "devtools",
        "developer tools",
        "developer platforms",
        "low-code",
        "open-source",
        "open source",
        "graphql",
        "data apis",
    },
    "observability": {
        "observability",
        "opentelemetry",
        "prometheus",
        "sre",
        "apm",
        "telemetry",
    },
    "fintech": {
        "fintech",
        "fintech infrastructure",
        "wealthtech",
        "digital lending",
        "embedded credit",
        "digital kyc",
        "brokerage apis",
        "payments",
    },
    "data_platform": {
        "data infrastructure",
        "metadata",
        "data catalog",
        "data warehouses",
        "data governance",
    },
    "b2b_saas": {
        "b2b saas",
        "psa",
        "customer onboarding",
    },
}

SKILL_EQUIVALENTS: dict[str, set[str]] = {
    "api design": {"api design", "apis", "api-first", "brokerage apis", "data apis", "graphql"},
    "distributed systems": {"distributed systems", "microservices", "telemetry", "pipelines", "cloud infrastructure"},
    "llm": {"llm", "llms", "ai agents", "generative ai", "foundation models", "promptql"},
    "opentelemetry": {"opentelemetry", "prometheus", "observability", "telemetry", "apm"},
    "postgresql": {"postgresql", "sql", "databases", "data warehouses"},
    "docker": {"docker", "cloud infrastructure", "paas", "mlops"},
    "kubernetes": {"kubernetes", "cloud infrastructure", "paas", "mlops"},
    "python": {"python", "fastapi", "mlops", "llm"},
    "typescript": {"typescript", "react", "low-code", "devtools"},
}


def _phrase_in_text(phrase: str, text: str) -> bool:
    p = phrase.strip().lower()
    if not p:
        return False
    return bool(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", text.lower()))


def _norm_phrases(items: list[str]) -> list[str]:
    return [i.strip() for i in items if i and i.strip()]


def _institution_matches(applicant_entry: str, founder_entry: str) -> bool:
    a = " ".join(applicant_entry.lower().split())
    f = " ".join(founder_entry.lower().split())
    if not a or not f:
        return False
    # Exact full-phrase boundary match prevents e.g. "IIT" alone matching across different IITs.
    return _phrase_in_text(f, a) or _phrase_in_text(a, f)


def score_founder_match(
    profile: ConfirmedProfileView | ApplicantProfile,
    startup: Startup,
    founder: Founder,
    *,
    has_active_draft: bool = False,
    sent_count: int = 0,
) -> MatchItem:
    """Deterministically rank a founder against confirmed profile facts only."""
    if isinstance(profile, ApplicantProfile):
        confirmed_view = extract_confirmed_profile(profile)
        if confirmed_view is None:
            confirmed_view = ConfirmedProfileView(
                full_name=profile.full_name,
                headline=profile.headline,
                target_role=profile.target_role,
                education=profile.education,
                employers=profile.employers,
                skills=profile.skills,
                interests=profile.interests,
            )
    else:
        confirmed_view = profile

    # 1. Sector & interest fit (0-35): only compare against startup.sector and startup.selection_criteria_tag
    interest_terms = _norm_phrases(confirmed_view.interests)
    sector_corpus = f"{startup.sector} | {startup.selection_criteria_tag}".lower()

    matched_sector: list[str] = []
    for item in interest_terms:
        item_low = item.lower()
        if _phrase_in_text(item_low, sector_corpus):
            matched_sector.append(item)
            continue
        for cluster in SECTOR_CLUSTERS.values():
            if any(_phrase_in_text(term, item_low) for term in cluster) and any(
                _phrase_in_text(term, sector_corpus) for term in cluster
            ):
                matched_sector.append(item)
                break

    unique_sector = list(dict.fromkeys(matched_sector))
    sector_score = min(35, len(unique_sector) * 18) if unique_sector else 0

    # 2. Company-fit engineering signals (0-40): verified startup focus + founder domain tags
    profile_skills = _norm_phrases(confirmed_view.skills)
    company_tech_corpus = " ".join(
        [startup.engineering_focus, founder.bio_summary, *founder.focus_tags]
    ).lower()

    matched_skills: list[str] = []
    for skill in profile_skills:
        s_low = skill.lower()
        if _phrase_in_text(s_low, company_tech_corpus):
            matched_skills.append(skill)
            continue
        equivalents = SKILL_EQUIVALENTS.get(s_low, set())
        if any(_phrase_in_text(eq, company_tech_corpus) for eq in equivalents):
            matched_skills.append(skill)

    unique_skills = list(dict.fromkeys(matched_skills))
    skill_score = min(40, len(unique_skills) * 10)

    # 3. Source-backed shared background (0-25): requires verified non-empty entries on BOTH sides
    shared_bg: list[str] = []
    for f_edu in _norm_phrases(founder.education):
        for a_edu in _norm_phrases(confirmed_view.education):
            if _institution_matches(a_edu, f_edu):
                shared_bg.append(f"Education: {f_edu}")
                break

    for f_emp in _norm_phrases(founder.past_employers):
        for a_emp in _norm_phrases(confirmed_view.employers):
            if _institution_matches(a_emp, f_emp):
                shared_bg.append(f"Past employer: {f_emp}")
                break

    unique_bg = list(dict.fromkeys(shared_bg))
    bg_score = min(25, len(unique_bg) * 20)

    total_score = sector_score + skill_score + bg_score
    is_weak = total_score < 20 or (sector_score == 0 and bg_score == 0 and len(unique_skills) <= 1)

    if not is_weak:
        reasons: list[str] = []
        if unique_bg:
            reasons.append(f"shared verified background ({', '.join(unique_bg)})")
        if unique_sector:
            reasons.append(f"sector fit on {', '.join(unique_sector[:2])} ({startup.sector})")
        if unique_skills:
            reasons.append(f"company-fit signals for {', '.join(unique_skills[:3])}")
        joined_reason = "; ".join(reasons)
        why_match = (joined_reason[0].upper() + joined_reason[1:] + ".") if joined_reason else ""
        honest_reason = why_match

        if unique_bg:
            table_signal = unique_bg[0]
        elif unique_sector:
            table_signal = f"Sector fit: {startup.sector}"
        else:
            table_signal = f"Skill fit: {', '.join(unique_skills[:2])}"
    else:
        if unique_skills:
            honest_reason = (
                f"Weak sector and background overlap; strongest honest angle is positioning "
                f"{', '.join(unique_skills[:2])} for {startup.name}'s {startup.sector} work."
            )
            table_signal = f"Skill angle: {', '.join(unique_skills[:2])}"
        elif profile_skills:
            honest_reason = (
                f"Weak overlap with {startup.name}'s {startup.sector} stack and no shared school or employer. "
                f"Lead honestly with your {profile_skills[0]} engineering work."
            )
            table_signal = f"Weak overlap · {profile_skills[0]} angle"
        else:
            honest_reason = (
                f"No direct overlap verified yet. Reach out only with an honest interest in "
                f"{startup.name}'s {startup.sector} product."
            )
            table_signal = "Weak overlap · direct product interest"
        why_match = honest_reason

    breakdown = MatchBreakdown(
        sector=ScoreFactor(
            label="Sector & interest fit",
            basis=f"Applicant interests vs verified startup sector ({startup.sector})",
            score=sector_score,
            max_score=35,
            matched_terms=unique_sector,
        ),
        skill_role=ScoreFactor(
            label="Company-fit engineering signals",
            basis="Applicant confirmed skills vs verified engineering focus & domain tags",
            score=skill_score,
            max_score=40,
            matched_terms=unique_skills,
        ),
        shared_background=ScoreFactor(
            label="Shared verified background",
            basis="Confirmed applicant education/employers vs source-backed founder records",
            score=bg_score,
            max_score=25,
            matched_terms=unique_bg,
        ),
        is_weak_overlap=is_weak,
        honest_reason=honest_reason,
    )

    return MatchItem(
        founder=founder,
        startup=startup,
        total_score=total_score,
        why_match=why_match,
        table_signal=table_signal,
        has_active_draft=has_active_draft,
        sent_count=sent_count,
        breakdown=breakdown,
    )
