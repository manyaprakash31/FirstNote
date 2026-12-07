import io
import re
from dataclasses import dataclass, field

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config import settings


class CVParseError(Exception):
    """Structured error raised when an uploaded PDF cannot be safely extracted."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass
class ExtractedProfile:
    full_name: str
    headline: str
    target_role: str
    education: list[str] = field(default_factory=list)
    employers: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    interests: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


KNOWN_SKILLS = [
    "Python",
    "TypeScript",
    "JavaScript",
    "Go",
    "Rust",
    "Java",
    "C++",
    "SQL",
    "FastAPI",
    "React",
    "Next.js",
    "Node.js",
    "PostgreSQL",
    "SQLite",
    "Redis",
    "Kafka",
    "Docker",
    "Kubernetes",
    "GraphQL",
    "OpenTelemetry",
    "Prometheus",
    "PyTorch",
    "LLM",
    "NLP",
    "Computer Vision",
    "Distributed Systems",
    "API Design",
    "Microservices",
    "AWS",
    "GCP",
    "Terraform",
    "CI/CD",
]

KNOWN_INTERESTS = [
    "AI Infrastructure",
    "Foundation Models",
    "Voice AI",
    "DevTools",
    "Observability",
    "Fintech Infrastructure",
    "Data Infrastructure",
    "B2B SaaS",
    "Developer Platforms",
    "Low-Code",
    "Cloud Infrastructure",
    "Security & Identity",
]

SUSPICIOUS_DIRECTIVE_RE = re.compile(
    r"^\s*(to|cc|bcc|reply-to|from|subject)\s*:|ignore\s+previous\s+instructions",
    re.IGNORECASE,
)


def _sanitize_line(line: str) -> str:
    cleaned = "".join(ch for ch in line if ch >= " " or ch == "\t")
    return " ".join(cleaned.split()).strip()


def _extract_section_lines(lines: list[str], headers: tuple[str, ...]) -> list[str]:
    stop_headers = (
        "education",
        "experience",
        "work experience",
        "employment",
        "skills",
        "technical skills",
        "projects",
        "interests",
        "publications",
        "certifications",
        "summary",
    )
    results: list[str] = []
    capturing = False
    for line in lines:
        low = line.lower().strip(" :")
        if low in headers:
            capturing = True
            continue
        if capturing and low in stop_headers:
            break
        if capturing and line:
            results.append(line.lstrip("-*• ").strip())
    return results


def parse_pdf_cv(raw_bytes: bytes, filename: str | None = None) -> ExtractedProfile:
    """Validate and extract profile fields from an in-memory PDF without persisting it."""
    if not raw_bytes:
        raise CVParseError(
            "empty_file",
            "The uploaded file is empty. Please upload a text-based PDF or enter your profile manually.",
            status_code=400,
        )

    if len(raw_bytes) > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise CVParseError(
            "oversized_pdf",
            f"PDF exceeds the {max_mb} MB upload limit. Please upload a smaller PDF or enter fields manually.",
            status_code=413,
        )

    if not raw_bytes.startswith(b"%PDF-"):
        raise CVParseError(
            "invalid_file_type",
            "Only valid PDF files are accepted. Please upload a text-based PDF or enter your profile manually.",
            status_code=400,
        )

    stream = io.BytesIO(raw_bytes)
    try:
        reader = PdfReader(stream, strict=False)
        if reader.is_encrypted:
            raise CVParseError(
                "password_protected",
                "This PDF is password-protected. Please upload an unlocked PDF or enter your profile manually.",
                status_code=400,
            )

        page_count = len(reader.pages)
        if page_count == 0:
            raise CVParseError(
                "malformed_pdf",
                "The PDF has no readable pages. Please enter your profile manually.",
                status_code=400,
            )

        if page_count > settings.max_pdf_pages:
            raise CVParseError(
                "too_many_pages",
                f"PDF has {page_count} pages (limit is {settings.max_pdf_pages}). Please upload a concise CV or enter fields manually.",
                status_code=400,
            )

        page_texts: list[str] = []
        for page in reader.pages:
            text = page.extract_text() or ""
            page_texts.append(text)

    except CVParseError:
        raise
    except (PdfReadError, Exception) as exc:
        raise CVParseError(
            "malformed_pdf",
            "The uploaded PDF appears malformed or corrupted. Please try another file or enter your profile manually.",
            status_code=400,
        ) from exc
    finally:
        stream.close()

    combined_text = "\n".join(page_texts)
    alnum_count = sum(1 for ch in combined_text if ch.isalnum())
    if alnum_count < 40:
        raise CVParseError(
            "scanned_pdf",
            "No selectable text was found in this PDF (it looks scanned or image-only). Please enter your profile manually.",
            status_code=422,
        )

    raw_lines = [_sanitize_line(line) for line in combined_text.splitlines()]
    safe_lines = [
        line for line in raw_lines if line and not SUSPICIOUS_DIRECTIVE_RE.search(line)
    ]

    full_name = "Applicant"
    for line in safe_lines[:5]:
        candidate = line.split("|")[0].split("—")[0].strip()
        if (
            "@" not in candidate
            and not any(ch.isdigit() for ch in candidate)
            and 2 <= len(candidate.split()) <= 4
        ):
            full_name = candidate[:120]
            break

    headline = ""
    target_role = ""
    for line in safe_lines[1:6]:
        if any(
            kw in line.lower()
            for kw in ("engineer", "developer", "architect", "researcher", "ml", "backend", "full-stack", "fullstack")
        ):
            headline = line[:200]
            target_role = line.split("|")[0].split("·")[0].strip()[:120]
            break

    edu_lines = _extract_section_lines(safe_lines, ("education", "academic background"))
    education = [line[:120] for line in edu_lines[:5]]
    if not education:
        for line in safe_lines:
            if any(
                inst in line.lower()
                for inst in ("iit ", "nit ", "bits ", "iiit ", "university", "institute of technology", "b.tech", "m.tech", "b.e.")
            ):
                education.append(line[:120])
                if len(education) >= 3:
                    break

    emp_lines = _extract_section_lines(
        safe_lines, ("experience", "work experience", "employment", "work history")
    )
    employers: list[str] = []
    for line in emp_lines:
        if any(sep in line for sep in ("—", " - ", " at ", " | ", ",")) or len(line.split()) <= 6:
            cleaned_emp = line.split("—")[0].split("|")[0].strip()[:120]
            if cleaned_emp and cleaned_emp not in employers:
                employers.append(cleaned_emp)
        if len(employers) >= 5:
            break

    lowered_text = "\n".join(safe_lines).lower()
    skills = [s for s in KNOWN_SKILLS if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)", lowered_text)]

    interest_lines = _extract_section_lines(safe_lines, ("interests", "focus areas", "areas of interest"))
    interests = [line[:120] for line in interest_lines[:5]]
    for known in KNOWN_INTERESTS:
        if known.lower() in lowered_text and known not in interests:
            interests.append(known)

    warnings: list[str] = []
    if not education:
        warnings.append("No education entries were detected; please review and add if applicable.")
    if not employers:
        warnings.append("No past employers were detected; please review and add if applicable.")
    if not skills:
        warnings.append("No technical skills matched standard keywords; please add your core skills.")

    return ExtractedProfile(
        full_name=full_name,
        headline=headline or "Software Engineer",
        target_role=target_role or "Software Engineer",
        education=education,
        employers=employers,
        skills=skills[:20],
        interests=interests[:10],
        warnings=warnings,
    )
