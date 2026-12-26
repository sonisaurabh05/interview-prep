"""Rule-based resume analysis.

Every number here comes from the resume text, by a rule a person can check. There is no
AI and no randomness: the same resume always gets the same result for the same reasons.
"""
import re
from dataclasses import dataclass

from app.data.question_bank import (
    DS, FDE, MOB, OPS, PM, QA, QUESTIONS, SE, UX, WEB,
)
from app.services.text_match import count_any

# Skill name -> spellings that count as evidence of it. A trailing * accepts any ending.
ROLE_SKILLS: dict[str, dict[str, list[str]]] = {
    SE: {
        "JavaScript": ["javascript", "typescript", "node.js", "nodejs", "node js"],
        "Python": ["python", "django", "flask", "fastapi"],
        "System Design": ["system design", "microservice", "scalab*", "distributed", "architecture"],
        "Algorithms": ["algorithm*", "data structures", "leetcode", "competitive programming"],
        "SQL": ["sql", "mysql", "postgres*", "sqlite", "database"],
    },
    WEB: {
        "HTML/CSS": ["html", "css", "tailwind", "sass", "bootstrap"],
        "JavaScript": ["javascript", "typescript"],
        "React": ["react", "next.js", "redux"],
        "Node.js": ["node.js", "nodejs", "node js", "express"],
        "REST APIs": ["rest api", "restful api", "restful", "api", "graphql"],
    },
    DS: {
        "Python": ["python", "pandas", "numpy"],
        "Machine Learning": ["machine learning", "scikit*", "tensorflow", "pytorch", "deep learning", "xgboost"],
        "SQL": ["sql", "mysql", "postgres*", "bigquery", "snowflake"],
        "Statistics": ["statistic*", "hypothesis", "regression", "a/b test", "probability"],
        "Data Viz": ["tableau", "power bi", "matplotlib", "seaborn", "visuali*", "dashboard"],
    },
    PM: {
        "Roadmapping": ["roadmap*", "product strategy", "vision"],
        "Agile": ["agile", "scrum", "kanban", "sprint"],
        "Stakeholder Mgmt": ["stakeholder", "cross-functional", "cross functional"],
        "Analytics": ["analytics", "metrics", "kpi", "a/b test", "sql"],
        "UX": ["ux", "user research", "user experience", "usability", "wirefram*"],
    },
    UX: {
        "Figma": ["figma", "sketch", "adobe xd"],
        "User Research": ["user research", "user interview", "survey", "persona"],
        "Wireframing": ["wirefram*", "low-fidelity"],
        "Prototyping": ["prototyp*", "high-fidelity", "interactive mockup"],
        "CSS": ["css", "html", "tailwind"],
    },
    OPS: {
        "Docker": ["docker*", "container*"],
        "Kubernetes": ["kubernetes", "k8s", "helm"],
        "CI/CD": ["ci/cd", "ci / cd", "jenkins", "github actions", "gitlab ci", "continuous integration", "circleci"],
        "Linux": ["linux", "ubuntu", "bash", "shell script"],
        "Cloud (AWS/GCP)": ["aws", "gcp", "azure", "google cloud", "cloudformation", "terraform"],
    },
    MOB: {
        "React Native": ["react native", "flutter", "expo"],
        "Swift/Kotlin": ["swift", "kotlin", "swiftui", "jetpack compose"],
        "REST APIs": ["rest api", "restful api", "restful", "api", "graphql"],
        "Git": ["git", "github", "gitlab"],
        "Testing": ["unit test*", "testing", "jest", "espresso", "xctest", "detox"],
    },
    QA: {
        "Test Automation": ["test automation", "automated test*", "automation", "cypress", "playwright"],
        "Selenium": ["selenium", "webdriver"],
        "JIRA": ["jira", "bug tracking", "testrail"],
        "API Testing": ["api test*", "postman", "rest assured"],
        "SQL": ["sql", "mysql", "postgres*", "database"],
    },
    FDE: {
        "Docker": ["docker*", "container*"],
        "Kubernetes": ["kubernetes", "k8s", "helm"],
        "CI/CD": ["ci/cd", "ci / cd", "jenkins", "github actions", "gitlab ci", "continuous integration"],
        "Linux": ["linux", "ubuntu", "bash", "shell script"],
        "AWS": ["aws", "amazon web services", "ec2", "lambda", "s3"],
        "System Design": ["system design", "microservice", "scalab*", "distributed", "architecture"],
        "React": ["react", "next.js", "redux"],
    },
}

SECTIONS = {
    "Experience": r"((work|professional|relevant|industry|internship) )?(experiences?|employment|internships?|work)( (history|details))?",
    "Education": r"(education|educational (background|qualifications?)|academics?|academic (background|qualifications?)|qualifications?)",
    "Skills": r"((technical|core|key|professional|soft|it) )?(skills?( ?set| summary)?|competenc(y|ies)|technologies)",
    "Projects": r"((personal|academic|key|selected|major|minor) )?projects?",
}
ACTION_VERBS = [
    "built", "led", "designed", "developed", "launched", "improved", "reduced", "increased", "created",
    "implemented", "automated", "managed", "delivered", "optimis*", "optimiz*", "migrated", "shipped", "mentored",
]
EXPECTED_LEVEL = 75  # the level reached by two separate mentions


@dataclass(frozen=True)
class Check:
    key: str
    group: str  # "ats" or "structure"
    label: str
    passed: bool
    detail: str
    weight: int
    tip: str

    def as_dict(self) -> dict:
        return {"key": self.key, "group": self.group, "label": self.label,
                "passed": self.passed, "detail": self.detail}


def _evidence_level(mentions: int) -> int:
    return {0: 0, 1: 50, 2: 75}.get(mentions, 100)


def _headings(text: str) -> set[str]:
    """The standard sections whose heading stands on its own line."""
    found = set()
    for raw in text.splitlines():
        line = raw.strip(" \t•●▪|:_-–—=#*").strip()
        if re.fullmatch(r"(?:\w\s+){3,}\w", line):  # "E D U C A T I O N"
            line = " ".join(re.sub(r"\s", "", word) for word in re.split(r"\s{2,}", line))
        label, colon, _ = line.partition(":")
        if colon and re.fullmatch(SECTIONS["Skills"], label.strip(), re.IGNORECASE):
            found.add("Skills")  # "Skills: Python, SQL" is a common one-line section
        # Headings are short and capitalised. A wrapped line of prose usually is not.
        if not line or len(line) > 60 or len(line.split()) > 6 or line[0].islower() or line.endswith("."):
            continue
        for part in re.split(r"\s*(?:&|/|\+|\band\b)\s*", line, flags=re.IGNORECASE):
            found |= {name for name, pattern in SECTIONS.items() if re.fullmatch(pattern, part, re.IGNORECASE)}
    return found


def _has_phone(text: str) -> bool:
    for match in re.finditer(r"(?<!\d)\+?\d[\d ().\-]{8,18}\d(?!\d)", text):
        if 10 <= len(re.sub(r"\D", "", match.group())) <= 13:
            return True
    return False


def _run_checks(text: str) -> list[Check]:
    lower = text.lower()
    words = len(text.split())
    bullets = len(re.findall(r"^[ \t]*(?:[•●▪◦‣∙·*–\-]|\(cid:\d{1,5}\))[ \t]*\S", text, re.MULTILINE))
    # The lookbehind makes each number match once, from its first digit.
    numbers = len(re.findall(r"[$₹€£]\s?\d|(?<![\d.,])\d[\d,]*(?:\.\d+)?(?:\s?%|\s?[xk]\b|\+)", lower))
    verbs = sum(1 for v in ACTION_VERBS if count_any(lower, [v], strict=True))
    found = _headings(text)

    email_ok = re.search(r"(?<![\w.+-])[\w.+-]+@[\w-]+\.\w", text) is not None
    phone_ok = _has_phone(text)

    def section(name: str, weight: int) -> Check:
        ok = name in found
        return Check(f"section_{name.lower()}", "ats", f"{name} section", ok,
                     "Heading found" if ok else "No standalone heading found", weight,
                     f'Add a clear "{name}" heading on its own line, so applicant tracking systems can find it.')

    return [
        Check("email", "ats", "Email address", email_ok, "Found" if email_ok else "Not found", 20,
              "Add your email address as plain text near the top."),
        Check("phone", "ats", "Phone number", phone_ok, "Found" if phone_ok else "Not found", 10,
              "Add your phone number as plain text near the top."),
        section("Experience", 25), section("Education", 15), section("Skills", 20), section("Projects", 10),
        Check("length", "structure", "Length", 250 <= words <= 1000, f"{words} words", 25,
              "Expand your resume with more detail on your recent work." if words < 250
              else "Trim your resume to one or two pages (under 1,000 words)."),
        Check("headings", "structure", "Clear sections", len(found) >= 3,
              f"{len(found)} of {len(SECTIONS)} standard headings", 25,
              "Organise your resume under standard headings: Experience, Education, Skills and Projects."),
        Check("bullets", "structure", "Bullet points", bullets >= 5, f"{bullets} bullet points", 20,
              "Describe your work in bullet points rather than paragraphs."),
        Check("numbers", "structure", "Measurable results", numbers >= 3, f"{numbers} quantified results", 20,
              "Add numbers to your achievements, such as time saved, users reached or percentage improved."),
        Check("verbs", "structure", "Action verbs", verbs >= 4, f"{verbs} different action verbs", 10,
              'Start your bullets with verbs such as "built", "led" or "reduced".'),
    ]


def _weighted(checks: list[Check], group: str) -> int:
    members = [c for c in checks if c.group == group]
    return round(100 * sum(c.weight for c in members if c.passed) / sum(c.weight for c in members))


def _day(focus: str, tasks: str) -> tuple[str, str]:
    return focus, tasks


_CODING_PLAN = [
    _day("Data Structures Review", "Arrays, strings, hash maps"),
    _day("Algorithms Practice", "Sorting, searching, recursion"),
    _day("System Design Basics", "Scalability, load balancing"),
    _day("Behavioral Prep", "STAR method, four stories from your own work"),
    _day("Mock Technical Round", "Take a technical mock interview and review the feedback"),
    _day("Mock HR Round", "Take an HR mock interview and record your answers"),
    _day("Final Review", "Company research, questions to ask"),
]
PLANS = {
    DS: [
        _day("Statistics Refresher", "Distributions, hypothesis testing"),
        _day("ML Algorithms", "Regression, classification, clustering"),
        _day("SQL & Data Wrangling", "Joins, window functions, pandas"),
        _day("Case Studies", "A/B testing, metric design"),
        _day("Coding Practice", "Python, NumPy, scikit-learn"),
        _day("Mock Interview", "Take a technical and a behavioral mock interview"),
        _day("Final Review", "Portfolio, questions to ask"),
    ],
    UX: [
        _day("Portfolio Review", "Curate your three best case studies"),
        _day("Design Systems", "Figma components, tokens"),
        _day("User Research", "Methodologies, synthesis"),
        _day("Design Challenges", "Practise timed design prompts"),
        _day("Present & Critique", "Walk through your design decisions aloud"),
        _day("Behavioral Prep", "STAR stories, collaboration"),
        _day("Final Review", "Company product teardown"),
    ],
    PM: [
        _day("Product Sense", "Pick three products and list what you would improve"),
        _day("Metrics", "Define success and guardrail metrics for five features"),
        _day("Prioritisation", "Practise RICE and explain your trade-offs aloud"),
        _day("Behavioral Prep", "STAR stories on influence and conflict"),
        _day("Mock Technical Round", "Take a technical mock interview and review the feedback"),
        _day("Mock HR Round", "Take an HR mock interview and record your answers"),
        _day("Final Review", "Company strategy, questions to ask"),
    ],
    OPS: [
        _day("Containers & Orchestration", "Images, networking, probes, rollouts"),
        _day("CI/CD & Infrastructure as Code", "Pipelines, Terraform, rollbacks"),
        _day("Observability & Incidents", "Metrics, logs, a post-mortem you can discuss"),
        _day("Behavioral Prep", "STAR stories on outages and ownership"),
        _day("Mock Technical Round", "Take a technical mock interview and review the feedback"),
        _day("Mock System Design Round", "Take a system design mock interview"),
        _day("Final Review", "Company research, questions to ask"),
    ],
    QA: [
        _day("Test Design", "Boundary values, equivalence classes, exploratory testing"),
        _day("Automation", "Selectors, waits, keeping a suite reliable"),
        _day("API & Data Testing", "Contracts, error cases, SQL checks"),
        _day("Behavioral Prep", "STAR stories on quality and disagreement"),
        _day("Mock Technical Round", "Take a technical mock interview and review the feedback"),
        _day("Mock HR Round", "Take an HR mock interview and record your answers"),
        _day("Final Review", "Company product test plan, questions to ask"),
    ],
}


def _build_plan(role: str, gaps: list[str]) -> list[dict]:
    """The role's 7-day plan, with the first days given to the largest gaps in the resume."""
    days = list(PLANS.get(role, _CODING_PLAN))
    for i, skill in enumerate(gaps[:2]):
        days[i] = _day(f"Close the gap: {skill}",
                       f"Review {skill} fundamentals, then build one small example you can talk through")
    return [{"day": i, "focus": focus, "tasks": tasks} for i, (focus, tasks) in enumerate(days, 1)]


def _sample_questions(role: str) -> tuple[list[str], list[str]]:
    technical = [q for q in QUESTIONS if q.category == "technical" and role in (q.roles or ())]
    technical.sort(key=lambda q: q.roles[0] != role)  # questions written for this role first
    hr = [q for q in QUESTIONS if q.category == "hr"]
    return [q.text for q in technical[:5]], [q.text for q in hr[:5]]


def analyze_resume(text: str, role: str) -> dict:
    lower = text.lower()
    skills = [
        {"name": name, "user": _evidence_level(mentions := count_any(lower, terms, strict=True)),
         "required": EXPECTED_LEVEL, "mentions": mentions}
        for name, terms in ROLE_SKILLS[role].items()
    ]
    checks = _run_checks(text)
    keyword = round(100 * sum(min(s["user"], EXPECTED_LEVEL) for s in skills) / (EXPECTED_LEVEL * len(skills)))
    ats, structure = _weighted(checks, "ats"), _weighted(checks, "structure")

    gaps = [s["name"] for s in sorted(skills, key=lambda s: s["user"]) if s["user"] < EXPECTED_LEVEL]
    tips = [c.tip for c in sorted(checks, key=lambda c: -c.weight) if not c.passed]
    if gaps:
        tips.insert(0, f"Show where you used {', '.join(gaps[:3])}. If you have not used "
                       f"{'it' if len(gaps[:3]) == 1 else 'them'} yet, start there.")

    technical, hr = _sample_questions(role)
    plan = _build_plan(role, gaps)
    return {
        "method": "rule_based",
        "overall_score": round(0.4 * keyword + 0.3 * ats + 0.3 * structure),
        "ats_score": ats,
        "keyword_match": keyword,
        "formatting_score": structure,
        "skills": skills,
        "checks": [c.as_dict() for c in checks],
        "technical_questions": technical,
        "hr_questions": hr,
        "tips": tips[:6],
        "plan": plan,
        "plan_progress": [False] * len(plan),
    }
