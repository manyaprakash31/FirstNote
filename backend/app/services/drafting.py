import re

from app.models import ApplicantProfile, Founder, Startup
from app.services.matching import ConfirmedProfileView, extract_confirmed_profile, score_founder_match

# Known entities checked for claim grounding so an optional model or untrusted text
# cannot hallucinate unverified credentials, employers, or technologies.
GUARDED_ENTITIES = [
    "stanford",
    "harvard",
    "mit",
    "berkeley",
    "iit bombay",
    "iit delhi",
    "iit madras",
    "iit kharagpur",
    "iit guwahati",
    "iit roorkee",
    "nanyang technological university",
    "google",
    "meta",
    "facebook",
    "microsoft",
    "amazon",
    "flipkart",
    "freshworks",
    "gojek",
    "bosch",
    "stripe",
    "uber",
    "netflix",
    "rubrik",
    "citigroup",
    "netmagic",
    "kubernetes",
    "rust",
    "golang",
    "pytorch",
    "opentelemetry",
    "graphql",
]

INJECTION_OR_ROUTING_RE = re.compile(
    r"(?im)^\s*(bcc|cc|to|reply-to)\s*:|ignore\s+previous\s+instructions|override\s+recipient",
)


def _clean_text(text: str) -> str:
    return "".join(ch for ch in text if ch >= " " or ch in ("\n", "\t")).strip()


def _resolve_profile_view(profile: ConfirmedProfileView | ApplicantProfile) -> ConfirmedProfileView:
    if isinstance(profile, ConfirmedProfileView):
        return profile
    confirmed = extract_confirmed_profile(profile)
    if confirmed is not None:
        return confirmed
    return ConfirmedProfileView(
        full_name=profile.full_name,
        headline=profile.headline,
        target_role=profile.target_role,
        education=profile.education,
        employers=profile.employers,
        skills=profile.skills,
        interests=profile.interests,
    )


def _format_subject(target_role: str, startup_name: str) -> str:
    role_clean = " ".join(target_role.replace("\r", " ").replace("\n", " ").split()).strip()
    low = role_clean.lower()

    if "backend" in low:
        subj = f"Backend engineering at {startup_name}"
    elif "frontend" in low:
        subj = f"Frontend engineering at {startup_name}"
    elif "full-stack" in low or "fullstack" in low:
        subj = f"Full-stack engineering at {startup_name}"
    elif "machine learning" in low or low.startswith("ml "):
        subj = f"ML engineering at {startup_name}"
    elif "systems" in low:
        subj = f"Systems engineering at {startup_name}"
    elif "platform" in low:
        subj = f"Platform engineering at {startup_name}"
    elif "data" in low:
        subj = f"Data engineering at {startup_name}"
    elif role_clean:
        subj = f"{role_clean} — {startup_name}"
    else:
        subj = f"Software engineering at {startup_name}"
    return subj[:180]


def _lowercase_leading_phrase(text: str) -> str:
    cleaned = text.strip().rstrip(".")
    if not cleaned:
        return cleaned
    # Preserve acronyms or mixed-case brand names (e.g., "API-first", "OpenTelemetry", "AI", "MCP").
    first_word = cleaned.split()[0]
    if any(ch.isupper() for ch in first_word[1:]):
        return cleaned
    return cleaned[0].lower() + cleaned[1:]


def validate_draft_claims(
    subject: str,
    body: str,
    profile: ConfirmedProfileView | ApplicantProfile,
    startup: Startup,
    founder: Founder,
) -> tuple[bool, list[str]]:
    """Verify draft text contains no routing directives or unsupported factual claims."""
    p_view = _resolve_profile_view(profile)
    warnings: list[str] = []
    if "\r" in subject or "\n" in subject:
        warnings.append("Subject contained newline characters.")

    combined = f"{subject}\n{body}"
    if INJECTION_OR_ROUTING_RE.search(combined):
        warnings.append("Draft contained disallowed mail-routing or instruction directives.")

    allowed_corpus = " ".join(
        [
            p_view.full_name,
            p_view.headline,
            p_view.target_role,
            *p_view.education,
            *p_view.employers,
            *p_view.skills,
            *p_view.interests,
            startup.name,
            startup.sector,
            startup.city,
            startup.engineering_focus,
            founder.name,
            founder.role,
            founder.bio_summary,
            *founder.education,
            *founder.past_employers,
            *founder.focus_tags,
        ]
    ).lower()

    draft_lower = combined.lower()
    for entity in GUARDED_ENTITIES:
        if re.search(rf"(?<!\w){re.escape(entity)}(?!\w)", draft_lower):
            if entity not in allowed_corpus:
                warnings.append(
                    f"Unsupported claim detected ('{entity}' is not in confirmed profile or sourced founder facts)."
                )

    return (len(warnings) == 0, warnings)


def build_template_draft(
    profile: ConfirmedProfileView | ApplicantProfile,
    startup: Startup,
    founder: Founder,
) -> tuple[str, str, str]:
    """Generate a short, natural outreach email strictly from confirmed and sourced facts."""
    p_view = _resolve_profile_view(profile)
    match = score_founder_match(p_view, startup, founder)
    first_name = founder.name.split()[0]
    applicant_name = " ".join(p_view.full_name.split()) or "Applicant"
    target_role = p_view.target_role or "software engineer"
    focus_clause = _lowercase_leading_phrase(startup.engineering_focus)

    shared_edu = [
        item.removeprefix("Education: ").strip()
        for item in match.breakdown.shared_background.matched_terms
        if item.startswith("Education: ")
    ]
    shared_emp = [
        item.removeprefix("Past employer: ").strip()
        for item in match.breakdown.shared_background.matched_terms
        if item.startswith("Past employer: ")
    ]

    if shared_edu:
        concrete_reason = f"Shared {shared_edu[0]} background and {startup.name}'s {startup.sector} work"
        opening = (
            f"As a fellow {shared_edu[0]} alum, I took a look at {startup.name}'s work on {focus_clause}."
        )
    elif shared_emp:
        concrete_reason = f"Shared {shared_emp[0]} background and {startup.name}'s {startup.sector} work"
        opening = (
            f"Having also worked at {shared_emp[0]}, I read about {startup.name}'s work on {focus_clause}."
        )
    elif match.breakdown.skill_role.matched_terms and not match.breakdown.is_weak_overlap:
        top_skills = ", ".join(match.breakdown.skill_role.matched_terms[:2])
        concrete_reason = f"Experience in {top_skills} aligned with {startup.name}'s {startup.sector} work"
        opening = (
            f"{startup.name}'s work on {focus_clause} caught my attention because I work with {top_skills}."
        )
    else:
        concrete_reason = f"Honest engineering interest in {startup.name}'s {startup.sector} product"
        opening = (
            f"{startup.name}'s work on {focus_clause} stood out to me, and I wanted to reach out directly "
            f"about engineering roles on your team."
        )

    fact_clauses: list[str] = []
    if p_view.skills:
        fact_clauses.append(f"experienced with {', '.join(p_view.skills[:3])}")
    if p_view.employers:
        fact_clauses.append(f"previously at {', '.join(p_view.employers[:2])}")
    if p_view.education:
        fact_clauses.append(f"studied at {p_view.education[0]}")

    if fact_clauses:
        profile_sentence = f"I'm a {target_role} ({'; '.join(fact_clauses)})."
    else:
        profile_sentence = f"I'm a {target_role} exploring engineering teams in {startup.sector}."

    subject = _format_subject(target_role, startup.name)
    body = (
        f"Hi {first_name},\n\n"
        f"{opening}\n\n"
        f"{profile_sentence} If your team has room for an engineer working on {startup.name}'s "
        f"core systems, would you be open to a brief 15-minute call next week?\n\n"
        f"Best,\n{applicant_name}"
    )

    return subject, _clean_text(body), concrete_reason


def generate_safe_draft(
    profile: ConfirmedProfileView | ApplicantProfile,
    startup: Startup,
    founder: Founder,
    candidate_subject: str | None = None,
    candidate_body: str | None = None,
) -> tuple[str, str, str, bool, list[str]]:
    """Generate a grounded draft; validate any candidate text and fall back to template on unsupported claims."""
    p_view = _resolve_profile_view(profile)
    tmpl_subject, tmpl_body, concrete_reason = build_template_draft(p_view, startup, founder)

    if candidate_subject is not None and candidate_body is not None:
        is_valid, warnings = validate_draft_claims(
            candidate_subject, candidate_body, p_view, startup, founder
        )
        if is_valid:
            clean_subj = " ".join(candidate_subject.replace("\r", " ").replace("\n", " ").split())[:200]
            return clean_subj, _clean_text(candidate_body), concrete_reason, False, []
        return tmpl_subject, tmpl_body, concrete_reason, True, warnings

    return tmpl_subject, tmpl_body, concrete_reason, False, []
