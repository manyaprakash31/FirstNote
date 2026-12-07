import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ApplicantProfile, Founder, Startup

CHECKED_DATE = "2026-12-06"

SELECTION_CRITERIA = (
    "Active, engineering-driven Indian startups (Seed to Growth stage) building developer tools, "
    "AI infrastructure, data platforms, or fintech APIs, where reaching out directly to a technical "
    "or product co-founder is plausible for engineering roles."
)

DEMO_APPLICANT = {
    "id": 1,
    "full_name": "Aarav Kulkarni",
    "headline": "Backend & AI Infrastructure Engineer | Python, FastAPI, Distributed Systems",
    "target_role": "Backend Software Engineer",
    "education": ["IIT Bombay — B.Tech Computer Science"],
    "employers": ["Gojek", "Freshworks"],
    "skills": [
        "Python",
        "TypeScript",
        "FastAPI",
        "PostgreSQL",
        "OpenTelemetry",
        "Distributed Systems",
        "LLM",
        "Docker",
        "API Design",
    ],
    "interests": ["AI Infrastructure", "DevTools", "Observability"],
    "source_type": "demo_seed",
    "confirmed": True,
}

CURATED_STARTUPS = [
    {
        "name": "Sarvam AI",
        "domain": "sarvam.ai",
        "website_url": "https://www.sarvam.ai/",
        "sector": "AI & Foundation Models",
        "stage": "Growth",
        "city": "Bengaluru",
        "engineering_focus": "Sovereign full-stack generative AI, Indic language LLMs, and speech models.",
        "selection_criteria_tag": "Core AI systems & Indic model engineering",
        "source_url": "https://www.sarvam.ai/",
        "founder": {
            "name": "Pratyush Kumar",
            "role": "Co-founder & CEO",
            "education": ["IIT Bombay"],
            "past_employers": ["Microsoft", "IBM", "AI4Bharat"],
            "focus_tags": ["LLM", "Voice AI", "Foundation Models", "Indic AI"],
            "bio_summary": "Co-founded AI4Bharat at IIT Madras and previously worked on AI research at Microsoft and IBM.",
            "source_url": "https://www.sarvam.ai/",
        },
    },
    {
        "name": "SigNoz",
        "domain": "signoz.io",
        "website_url": "https://signoz.io/",
        "sector": "DevTools & Observability",
        "stage": "Series A",
        "city": "Bengaluru",
        "engineering_focus": "OpenTelemetry-native open-source APM unifying metrics, traces, and logs.",
        "selection_criteria_tag": "Open-source telemetry & distributed systems",
        "source_url": "https://signoz.io/",
        "founder": {
            "name": "Ankit Nayan",
            "role": "Co-founder & CTO",
            "education": ["IIT Delhi"],
            "past_employers": [],
            "focus_tags": ["OpenTelemetry", "Distributed Systems", "Microservices", "Observability"],
            "bio_summary": "Leads technical architecture for SigNoz's OpenTelemetry-native observability and microservices telemetry stack.",
            "source_url": "https://signoz.io/",
        },
    },
    {
        "name": "Composio",
        "domain": "composio.dev",
        "website_url": "https://composio.dev/",
        "sector": "AI Infrastructure",
        "stage": "Series A",
        "city": "Bengaluru",
        "engineering_focus": "Tool-calling, authentication, and integration infrastructure for AI agents.",
        "selection_criteria_tag": "Developer-first agent tooling",
        "source_url": "https://composio.dev/",
        "founder": {
            "name": "Karan Vaidya",
            "role": "Co-founder & CTO",
            "education": ["IIT Bombay"],
            "past_employers": [],
            "focus_tags": ["LLM", "AI Agents", "API Design", "Authentication"],
            "bio_summary": "Co-founded Composio to solve reliable authentication and tool execution for LLM agents.",
            "source_url": "https://composio.dev/",
        },
    },
    {
        "name": "Appsmith",
        "domain": "appsmith.com",
        "website_url": "https://www.appsmith.com/",
        "sector": "DevTools & Low-Code",
        "stage": "Series B",
        "city": "Bengaluru",
        "engineering_focus": "Open-source developer framework for building internal tools, admin panels, and CRUD apps.",
        "selection_criteria_tag": "Open-source full-stack developer tooling",
        "source_url": "https://www.appsmith.com/about-us",
        "founder": {
            "name": "Arpit Mohan",
            "role": "Co-founder & CTO",
            "education": [],
            "past_employers": ["CureFit", "Gharpay"],
            "focus_tags": ["Low-Code", "Open Source", "DevTools", "API Design", "Databases"],
            "bio_summary": "Leads engineering for Appsmith's open-source developer workspace connecting UI builders to databases and APIs.",
            "source_url": "https://www.appsmith.com/about-us",
        },
    },
    {
        "name": "Last9",
        "domain": "last9.io",
        "website_url": "https://last9.io/",
        "sector": "DevTools & Observability",
        "stage": "Series A",
        "city": "Bengaluru",
        "engineering_focus": "High-cardinality telemetry, Prometheus and OpenTelemetry pipelines, and SRE reliability.",
        "selection_criteria_tag": "High-scale telemetry & reliability engineering",
        "source_url": "https://last9.io/about-us/",
        "founder": {
            "name": "Nishant Modak",
            "role": "Co-founder & CEO",
            "education": [],
            "past_employers": ["Gojek", "Oogway"],
            "focus_tags": ["OpenTelemetry", "Prometheus", "Distributed Systems", "Observability", "SRE"],
            "bio_summary": "Previously built core systems at Gojek and founded Oogway before building Last9's SRE telemetry platform.",
            "source_url": "https://last9.io/about-us/",
        },
    },
    {
        "name": "Smallest.ai",
        "domain": "smallest.ai",
        "website_url": "https://smallest.ai/",
        "sector": "Voice AI",
        "stage": "Seed",
        "city": "Bengaluru",
        "engineering_focus": "Low-latency real-time conversational voice AI models (Lightning TTS and Pulse STT).",
        "selection_criteria_tag": "Early-stage low-latency ML systems",
        "source_url": "https://smallest.ai/about",
        "founder": {
            "name": "Akshat Mandloi",
            "role": "Co-founder & CTO",
            "education": ["IIT Guwahati"],
            "past_employers": ["Bosch"],
            "focus_tags": ["Voice AI", "TTS", "STT", "Low-Latency Inference"],
            "bio_summary": "Leads research and inference engineering for low-latency voice models after working on autonomous systems at Bosch.",
            "source_url": "https://smallest.ai/about",
        },
    },
    {
        "name": "TrueFoundry",
        "domain": "truefoundry.com",
        "website_url": "https://www.truefoundry.com/",
        "sector": "AI Infrastructure",
        "stage": "Series A",
        "city": "Bengaluru",
        "engineering_focus": "Enterprise AI gateway, MCP gateway, and ML deployment PaaS on customer clouds.",
        "selection_criteria_tag": "MLOps & cloud deployment infrastructure",
        "source_url": "https://www.truefoundry.com/about",
        "founder": {
            "name": "Abhishek Choudhary",
            "role": "Co-founder & CTO",
            "education": ["IIT Kharagpur"],
            "past_employers": ["Meta", "EntHire"],
            "focus_tags": ["MLOps", "AI Gateway", "MCP", "Cloud Infrastructure", "LLM"],
            "bio_summary": "Former Senior Staff Software Engineer at Meta; co-founded EntHire before leading TrueFoundry's AI gateway engineering.",
            "source_url": "https://www.truefoundry.com/about",
        },
    },
    {
        "name": "Atlan",
        "domain": "atlan.com",
        "website_url": "https://atlan.com/",
        "sector": "Data Infrastructure",
        "stage": "Series C",
        "city": "Bengaluru",
        "engineering_focus": "Active metadata platform and data/AI context layer integrating warehouses and BI tools.",
        "selection_criteria_tag": "Modern data stack & metadata systems",
        "source_url": "https://atlan.com/about/",
        "founder": {
            "name": "Prukalpa Sankar",
            "role": "Co-founder",
            "education": ["Nanyang Technological University (NTU)"],
            "past_employers": ["SocialCops"],
            "focus_tags": ["Metadata", "Data Catalog", "Data Governance", "SQL", "Data Warehouses"],
            "bio_summary": "Co-founded SocialCops before building Atlan's active metadata and data collaboration platform.",
            "source_url": "https://atlan.com/about/",
        },
    },
    {
        "name": "Rocketlane",
        "domain": "rocketlane.com",
        "website_url": "https://www.rocketlane.com/",
        "sector": "B2B SaaS",
        "stage": "Series B",
        "city": "Chennai",
        "engineering_focus": "Agentic Professional Services Automation (PSA) and B2B customer onboarding workflows.",
        "selection_criteria_tag": "Product-led B2B SaaS engineering",
        "source_url": "https://www.rocketlane.com/",
        "founder": {
            "name": "Srikrishnan Ganesan",
            "role": "Co-founder & CEO",
            "education": [],
            "past_employers": ["Freshworks", "Konotor"],
            "focus_tags": ["B2B SaaS", "PSA", "Customer Onboarding", "Agentic Workflows"],
            "bio_summary": "Co-founded Konotor (acquired by Freshworks) and scaled Freshchat before launching Rocketlane.",
            "source_url": "https://www.rocketlane.com/",
        },
    },
    {
        "name": "HyperVerge",
        "domain": "hyperverge.co",
        "website_url": "https://www.hyperverge.co/",
        "sector": "AI & Fintech Identity",
        "stage": "Series A",
        "city": "Bengaluru",
        "engineering_focus": "Computer vision KYC, passive liveness detection, and digital onboarding workflows.",
        "selection_criteria_tag": "Applied computer vision & digital KYC APIs",
        "source_url": "https://www.hyperverge.co/about-us/",
        "founder": {
            "name": "Vignesh Krishnakumar",
            "role": "Co-founder & CTO",
            "education": ["IIT Madras"],
            "past_employers": [],
            "focus_tags": ["Computer Vision", "OCR", "Liveness Detection", "Digital KYC"],
            "bio_summary": "IIT Madras Computer Vision Group alumnus leading HyperVerge's identity verification and liveness models.",
            "source_url": "https://www.hyperverge.co/about-us/",
        },
    },
    {
        "name": "FinBox",
        "domain": "finbox.in",
        "website_url": "https://www.finbox.in/",
        "sector": "Fintech Infrastructure",
        "stage": "Series A",
        "city": "Bengaluru",
        "engineering_focus": "API-first embedded credit, loan origination, and risk decisioning systems.",
        "selection_criteria_tag": "Fintech API & risk decisioning rails",
        "source_url": "https://www.finbox.in/about-us",
        "founder": {
            "name": "Rajat Deshpande",
            "role": "Co-founder & CEO",
            "education": ["IIT Bombay"],
            "past_employers": ["Citigroup", "ZS", "GoPigeon"],
            "focus_tags": ["Fintech Infrastructure", "Digital Lending", "Risk Decisioning", "API Design"],
            "bio_summary": "IIT Bombay alumnus who worked at Citigroup, ZS, and GoPigeon before building FinBox's digital lending OS.",
            "source_url": "https://www.finbox.in/about-us",
        },
    },
    {
        "name": "smallcase",
        "domain": "smallcase.com",
        "website_url": "https://www.smallcase.com/",
        "sector": "Fintech & WealthTech",
        "stage": "Series C",
        "city": "Bengaluru",
        "engineering_focus": "Model-portfolio platform and brokerage API integrations for retail investing.",
        "selection_criteria_tag": "High-trust fintech & brokerage integrations",
        "source_url": "https://www.smallcase.com/about",
        "founder": {
            "name": "Vasanth Kamath",
            "role": "Co-founder & CEO",
            "education": ["IIT Kharagpur"],
            "past_employers": [],
            "focus_tags": ["WealthTech", "Fintech", "Brokerage APIs", "Model Portfolios"],
            "bio_summary": "IIT Kharagpur alumnus leading smallcase's portfolio investing platform integrated across Indian brokerages.",
            "source_url": "https://www.smallcase.com/about",
        },
    },
    {
        "name": "Neysa",
        "domain": "neysa.ai",
        "website_url": "https://neysa.ai/",
        "sector": "AI Cloud & Infra",
        "stage": "Series B",
        "city": "Mumbai",
        "engineering_focus": "Purpose-built AI acceleration cloud, GPU-as-a-Service, and managed inference platform.",
        "selection_criteria_tag": "GPU cloud & AI systems infrastructure",
        "source_url": "https://neysa.ai/about-us/",
        "founder": {
            "name": "Anindya Das",
            "role": "Co-founder & CTO",
            "education": [],
            "past_employers": ["Netmagic Solutions", "NTT"],
            "focus_tags": ["GPU Cloud", "AI Inference", "Cloud Infrastructure", "Networking"],
            "bio_summary": "Cloud and data-center systems architect who previously worked at Netmagic Solutions and NTT before co-founding Neysa.",
            "source_url": "https://neysa.ai/about-us/",
        },
    },
    {
        "name": "Hasura",
        "domain": "hasura.io",
        "website_url": "https://hasura.io/",
        "sector": "DevTools & Data APIs",
        "stage": "Series C",
        "city": "Bengaluru",
        "engineering_focus": "Open-source GraphQL engine, Data Delivery Network (DDN), and PromptQL data-agent layer.",
        "selection_criteria_tag": "Developer tools & data API engineering",
        "source_url": "https://hasura.io/about/",
        "founder": {
            "name": "Tanmai Gopal",
            "role": "Co-founder & CEO",
            "education": ["IIT Madras"],
            "past_employers": [],
            "focus_tags": ["GraphQL", "PostgreSQL", "API Design", "DevTools", "PromptQL"],
            "bio_summary": "IIT Madras alumnus leading Hasura's data access infrastructure from GraphQL Engine to PromptQL.",
            "source_url": "https://hasura.io/about/",
        },
    },
]


def seed_database(
    db: Session,
    *,
    seed_demo_profile: bool = False,
    demo_session_id: str = "default-local-demo",
) -> tuple[int, int]:
    """Idempotently seed curated startups, founders, and optional fictional demo profile."""
    if seed_demo_profile:
        existing_profile = db.scalar(
            select(ApplicantProfile).where(ApplicantProfile.session_id == demo_session_id)
        )
        if existing_profile is None:
            snapshot = {
                "full_name": DEMO_APPLICANT["full_name"],
                "headline": DEMO_APPLICANT["headline"],
                "target_role": DEMO_APPLICANT["target_role"],
                "education": DEMO_APPLICANT["education"],
                "employers": DEMO_APPLICANT["employers"],
                "skills": DEMO_APPLICANT["skills"],
                "interests": DEMO_APPLICANT["interests"],
                "source_type": DEMO_APPLICANT["source_type"],
            }
            profile = ApplicantProfile(
                session_id=demo_session_id,
                full_name=DEMO_APPLICANT["full_name"],
                headline=DEMO_APPLICANT["headline"],
                target_role=DEMO_APPLICANT["target_role"],
                education_json=json.dumps(DEMO_APPLICANT["education"]),
                employers_json=json.dumps(DEMO_APPLICANT["employers"]),
                skills_json=json.dumps(DEMO_APPLICANT["skills"]),
                interests_json=json.dumps(DEMO_APPLICANT["interests"]),
                source_type=DEMO_APPLICANT["source_type"],
                confirmed=True,
                confirmed_version=1,
                confirmed_snapshot_json=json.dumps(snapshot),
                has_pending_draft=False,
            )
            db.add(profile)

    for item in CURATED_STARTUPS:
        startup = db.scalar(select(Startup).where(Startup.name == item["name"]))
        if startup is None:
            startup = Startup(
                name=item["name"],
                domain=item["domain"],
                website_url=item["website_url"],
                sector=item["sector"],
                stage=item["stage"],
                city=item["city"],
                engineering_focus=item["engineering_focus"],
                selection_criteria_tag=item["selection_criteria_tag"],
                source_url=item["source_url"],
                checked_date=CHECKED_DATE,
            )
            db.add(startup)
            db.flush()
        else:
            startup.domain = item["domain"]
            startup.website_url = item["website_url"]
            startup.sector = item["sector"]
            startup.stage = item["stage"]
            startup.city = item["city"]
            startup.engineering_focus = item["engineering_focus"]
            startup.selection_criteria_tag = item["selection_criteria_tag"]
            startup.source_url = item["source_url"]
            startup.checked_date = CHECKED_DATE

        f_data = item["founder"]
        founder = db.scalar(
            select(Founder).where(
                Founder.startup_id == startup.id, Founder.name == f_data["name"]
            )
        )
        if founder is None:
            founder = Founder(
                startup_id=startup.id,
                name=f_data["name"],
                role=f_data["role"],
                education_json=json.dumps(f_data["education"]),
                past_employers_json=json.dumps(f_data["past_employers"]),
                focus_tags_json=json.dumps(f_data["focus_tags"]),
                bio_summary=f_data["bio_summary"],
                source_url=f_data["source_url"],
                checked_date=CHECKED_DATE,
            )
            db.add(founder)
        else:
            founder.role = f_data["role"]
            founder.education_json = json.dumps(f_data["education"])
            founder.past_employers_json = json.dumps(f_data["past_employers"])
            founder.focus_tags_json = json.dumps(f_data["focus_tags"])
            founder.bio_summary = f_data["bio_summary"]
            founder.source_url = f_data["source_url"]
            founder.checked_date = CHECKED_DATE

    db.commit()
    startup_count = len(db.scalars(select(Startup)).all())
    founder_count = len(db.scalars(select(Founder)).all())
    return startup_count, founder_count


def main() -> None:
    db = SessionLocal()
    try:
        startups, founders = seed_database(db, seed_demo_profile=False)
        print(f"Seeded {startups} startups and {founders} founders (idempotent).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
