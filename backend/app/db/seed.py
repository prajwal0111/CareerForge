"""Idempotent database seed data for CareerForge.

Preserves existing beta career/skill data and adds richer structured datasets.
Zero fabricated URLs or fake live job postings: demo jobs are explicitly flagged is_demo=True.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    Career,
    CareerSkill,
    CodingProblem,
    Job,
    LearningResource,
    RagDocument,
    Skill,
    User,
    UserProfile,
)
from app.services.rag.service import ingest_document

CAREER_DATA = {
    "data-scientist": {
        "title": "Data Scientist",
        "description": "Analyze data, build statistical and machine learning models, and communicate insights.",
        "skills": [("python", 1), ("sql", 1), ("statistics", 1), ("machine learning", 1), ("pandas", 2), ("git", 2)],
    },
    "software-developer": {
        "title": "Software Developer",
        "description": "Design, build, test, and maintain reliable software applications and backend APIs.",
        "skills": [("python", 1), ("dsa", 1), ("git", 1), ("sql", 1), ("oop", 1), ("fastapi", 2), ("docker", 3)],
    },
    "web-developer": {
        "title": "Web Developer",
        "description": "Build accessible, responsive full-stack web applications and user interfaces.",
        "skills": [("html", 1), ("css", 1), ("javascript", 1), ("react", 1), ("git", 1), ("typescript", 2), ("sql", 2)],
    },
    "backend-engineer": {
        "title": "Backend Engineer",
        "description": "Architect APIs, databases, authentication, caching, and scalable server systems.",
        "skills": [("python", 1), ("sql", 1), ("fastapi", 1), ("git", 1), ("docker", 2), ("dsa", 2), ("linux", 2)],
    },
    "cybersecurity-analyst": {
        "title": "Cybersecurity Analyst",
        "description": "Secure web applications, APIs, cloud systems, and networks against threats.",
        "skills": [("linux", 1), ("networking", 1), ("python", 1), ("owasp", 1), ("git", 2), ("sql", 2)],
    },
}

SKILL_ALIASES: dict[str, tuple[str, list[str]]] = {
    "python": ("programming", ["py", "python3"]),
    "sql": ("database", ["postgres", "postgresql", "mysql", "sqlite"]),
    "statistics": ("data", ["stats", "probability"]),
    "machine learning": ("ai", ["ml", "scikit-learn", "sklearn"]),
    "pandas": ("data", ["numpy", "dataframes"]),
    "git": ("tooling", ["github", "version control"]),
    "dsa": ("cs_core", ["data structures", "algorithms", "data structures and algorithms"]),
    "oop": ("cs_core", ["object oriented programming", "object-oriented programming"]),
    "fastapi": ("backend", ["rest api", "api"]),
    "docker": ("devops", ["containers", "containerization"]),
    "html": ("frontend", ["html5"]),
    "css": ("frontend", ["css3", "tailwind"]),
    "javascript": ("frontend", ["js", "es6"]),
    "typescript": ("frontend", ["ts"]),
    "react": ("frontend", ["reactjs", "react.js"]),
    "linux": ("systems", ["bash", "shell", "unix"]),
    "networking": ("security", ["tcp/ip", "http", "dns"]),
    "owasp": ("security", ["appsec", "web security", "application security"]),
}

RESOURCE_GUIDES = [
    ("python", "Python Fundamentals & Idioms", "guide", "Practice functions, lists, dicts, error handling, comprehensions, and virtual environments.", 8),
    ("sql", "Relational Databases & SQL Queries", "guide", "Master SELECT, JOIN, GROUP BY, HAVING, subqueries, CTEs, indexes, and normalization.", 8),
    ("statistics", "Probability & Descriptive Statistics", "guide", "Study mean/median/variance, distributions, hypothesis testing, and p-values.", 6),
    ("machine learning", "Core ML Workflows & Evaluation", "guide", "Learn train/test splits, cross-validation, regression, classification, overfitting, and metrics.", 12),
    ("pandas", "Tabular Data Wrangling with Pandas", "practice", "Practice loading CSVs, cleaning missing values, groupby aggregations, and merges.", 6),
    ("git", "Git Branching & Pull Requests", "guide", "Learn init, status, add, commit, branch, merge, rebase basics, and conflict resolution.", 4),
    ("dsa", "Data Structures & Algorithms Patterns", "practice", "Cover arrays, hash maps, two pointers, sliding window, stacks, trees, graphs, and DP.", 16),
    ("oop", "Object-Oriented Design Principles", "guide", "Practice encapsulation, inheritance, polymorphism, composition, and SOLID fundamentals.", 6),
    ("fastapi", "REST APIs with FastAPI & Pydantic", "project", "Build CRUD endpoints, input validation, dependency injection, auth, and OpenAPI docs.", 10),
    ("docker", "Containerizing Apps with Docker", "project", "Write multi-stage Dockerfiles, run Docker Compose stacks, and manage volumes/env vars.", 6),
    ("html", "Semantic HTML5 & Accessibility", "guide", "Use landmarks, headings, forms, labels, tables, and ARIA correctly for WCAG 2.2 AA.", 4),
    ("css", "Responsive Layout with Flexbox & Grid", "guide", "Build mobile-first layouts, custom properties, themes, and accessible focus rings.", 6),
    ("javascript", "Modern JavaScript (ES6+ & Async)", "guide", "Master closures, promises, async/await, array methods, fetch, and DOM events.", 8),
    ("typescript", "Type-Safe Frontend Development", "guide", "Use interfaces, unions, generics, type narrowing, and strict compiler checks.", 6),
    ("react", "React Components, Hooks & State", "project", "Build accessible reusable components, forms, routing, and server-state fetching.", 10),
    ("linux", "Linux CLI & Process Fundamentals", "guide", "Practice permissions, pipes, grep, ssh, systemd basics, and environment variables.", 6),
    ("networking", "HTTP, DNS & TCP/IP Essentials", "guide", "Trace TLS handshakes, HTTP status codes, headers, CORS, and REST request flows.", 6),
    ("owasp", "OWASP Top 10 & API Security Basics", "guide", "Understand SQLi, XSS, CSRF, BOLA/IDOR, broken auth, rate limiting, and secure uploads.", 8),
]

CODING_PROBLEMS = [
    ("two-sum-trace", "List Comprehension Sum", "easy", "arrays", "What does this Python snippet print?", "nums = [2, 4, 6, 8]\nprint(sum(x for x in nums if x > 4))", "14", "Only numbers strictly greater than 4 are included: 6 and 8.", "6 + 8 = 14."),
    ("dict-lookup-trace", "Dictionary Default Lookup", "easy", "hash_maps", "What does this Python snippet print?", 'scores = {"sql": 80, "git": 90}\nprint(scores.get("python", 0) + scores["git"])', "90", "dict.get returns the fallback value when a key is missing.", "0 + 90 = 90."),
    ("string-slice-trace", "Reverse String Slice", "easy", "strings", "What does this Python snippet print?", 'word = "forge"\nprint(word[::-1][:3])', "egr", "Reverse the string first, then take the first 3 characters.", 'Reversed is "egrof"; first 3 chars are "egr".'),
    ("set-diff-trace", "Skill Gap Set Difference", "easy", "sets", "What does this Python snippet print?", 'req = {"python", "sql", "git"}\nhave = {"python", "git"}\nprint(",".join(sorted(req - have)))', "sql", "Set subtraction returns items in req that are not in have.", 'Only "sql" is missing.'),
    ("loop-counter-trace", "Nested Range Count", "easy", "loops", "What does this Python snippet print?", "total = 0\nfor i in range(3):\n    for j in range(i):\n        total += 1\nprint(total)", "3", "Count how many j values exist for i = 0, 1, 2.", "0 + 1 + 2 = 3."),
    ("stack-pop-trace", "Stack Push/Pop Order", "medium", "stacks", "What does this Python snippet print?", "s = []\nfor x in [1, 2, 3]:\n    s.append(x * 2)\ns.pop()\nprint(s[-1])", "4", "Stacks are LIFO; popping removes the last appended element.", "Stack becomes [2, 4, 6], pop removes 6, top is 4."),
    ("two-pointer-trace", "Two-Pointer Pair Check", "medium", "two_pointers", "What does this Python snippet print?", "a = [1, 3, 4, 7, 9]\nl, r = 0, len(a) - 1\nc = 0\nwhile l < r:\n    if a[l] + a[r] == 10:\n        c += 1; l += 1; r -= 1\n    elif a[l] + a[r] < 10:\n        l += 1\n    else:\n        r -= 1\nprint(c)", "2", "Track pairs whose sum equals 10.", "(1,9) and (3,7) both sum to 10, so count is 2."),
    ("sliding-window-trace", "Max Window Sum (k=2)", "medium", "sliding_window", "What does this Python snippet print?", "a = [3, 1, 4, 1, 5]\nprint(max(a[i] + a[i+1] for i in range(len(a)-1)))", "6", "Check all adjacent pairs.", "Pairs: 4, 5, 5, 6. Maximum is 6."),
    ("recursion-trace", "Recursive Factorial Base", "medium", "recursion", "What does this Python snippet print?", "def f(n):\n    return 1 if n <= 1 else n * f(n - 1)\nprint(f(4) + f(2))", "26", "Compute f(4) and f(2) separately.", "24 + 2 = 26."),
    ("default-arg-trace", "Sorting With Key", "medium", "sorting", "What does this Python snippet print?", 'items = ["api", "python", "db"]\nitems.sort(key=len)\nprint(items[0])', "db", "Note the original order for ties in length.", "Both 'api' (3) and 'db' (2). Shortest is 'db'."),
    ("dp-fib-trace", "Bottom-Up DP Step", "hard", "dynamic_programming", "What does this Python snippet print?", "dp = [0, 1]\nfor _ in range(5):\n    dp.append(dp[-1] + dp[-2])\nprint(dp[-1])", "13", "Append 5 Fibonacci steps after [0, 1].", "Sequence: 0, 1, 1, 2, 3, 5, 8, 13."),
    ("bfs-levels-trace", "Graph Degree Sum", "hard", "graphs", "What does this Python snippet print?", "edges = [(0,1),(1,2),(2,3),(0,3)]\ndeg = {}\nfor u, v in edges:\n    deg[u] = deg.get(u,0)+1\n    deg[v] = deg.get(v,0)+1\nprint(sum(deg.values()))", "8", "Handshaking lemma: sum of degrees equals 2 * |E|.", "4 edges contribute 2*4 = 8 to total degree."),
]

DEMO_JOBS = [
    ("Software Developer Intern (DEMO)", "ExampleTech Labs (Demo)", "Software Developer", "internship", "Bengaluru / Hybrid", ["python", "dsa", "git", "sql"], "₹25,000/month (sample)", "Sample listing for portfolio demonstration only — not a live job opening."),
    ("Frontend Web Intern (DEMO)", "SampleWeb Studio (Demo)", "Web Developer", "internship", "Remote / India", ["html", "css", "javascript", "react", "git"], "₹20,000/month (sample)", "Sample listing demonstrating skill-based match explanations and application tracking."),
    ("Junior Data Analyst (DEMO)", "DemoMetrics Corp (Demo)", "Data Scientist", "fresher", "Pune / Hybrid", ["python", "sql", "statistics", "pandas"], "₹5.5 LPA (sample)", "Sample fresher listing for testing filters and bookmarks."),
    ("Backend Engineer Fresher (DEMO)", "MockCloud Systems (Demo)", "Backend Engineer", "fresher", "Hyderabad / Remote", ["python", "fastapi", "sql", "docker", "git"], "₹6.5 LPA (sample)", "Sample backend listing illustrating career matching."),
    ("AppSec Analyst Trainee (DEMO)", "DemoShield Security (Demo)", "Cybersecurity Analyst", "internship", "Chennai / Hybrid", ["linux", "networking", "python", "owasp"], "₹22,000/month (sample)", "Sample security trainee role for demonstration only."),
]

RAG_GUIDES = [
    ("Resume Best Practices for B.Tech Placements", "CareerForge Placement Guide", "resume", "A strong fresher resume fits on one page, uses clear sections (Education, Skills, Projects, Experience, Achievements), quantifies impact with metrics where truthful, and mirrors relevant keywords from the job description without stuffing or inventing qualifications. ATS scores are estimates and should guide clarity, not replace human review."),
    ("Preparing for Technical & HR Interviews", "CareerForge Placement Guide", "interview", "Use the STAR method (Situation, Task, Action, Result) for behavioral and HR questions. Keep answers specific, honest, and concise. For technical interviews, clarify constraints first, walk through a brute-force solution, analyze time and space complexity, optimize using appropriate data structures, and test edge cases."),
    ("Building a Practical Placement Roadmap", "CareerForge Placement Guide", "roadmap", "Plan weekly study blocks around your available hours and target placement timeline. Master core prerequisites (Git, SQL, Python/JavaScript, DSA) before jumping to frameworks. Pair every major skill with one small, verifiable project you can explain clearly during interviews."),
    ("Web Application Security Basics for Developers", "CareerForge Security Guide", "security", "Always validate inputs on the server, use parameterized queries or ORM operations to prevent SQL injection, enforce object-level authorization checks to prevent IDOR/BOLA, store passwords using Argon2id, avoid storing long-lived auth tokens in localStorage, and never execute untrusted code directly on an API host."),
]


def seed_database(db: Session) -> None:
    """Idempotently populate reference data and optional bootstrap admin."""
    # Skills
    skill_map: dict[str, Skill] = {}
    for s_name, (category, aliases) in SKILL_ALIASES.items():
        existing = db.execute(select(Skill).where(Skill.name == s_name)).scalar_one_or_none()
        if not existing:
            existing = Skill(name=s_name, category=category, aliases=aliases)
            db.add(existing)
            db.flush()
        skill_map[s_name] = existing

    # Careers & mappings
    for slug, info in CAREER_DATA.items():
        career = db.execute(select(Career).where(Career.slug == slug)).scalar_one_or_none()
        if not career:
            career = Career(slug=slug, title=info["title"], description=info["description"])
            db.add(career)
            db.flush()
            for s_name, prio in info["skills"]:
                if s_name in skill_map:
                    db.add(CareerSkill(career_id=career.id, skill_id=skill_map[s_name].id, priority=prio))

    # Verified learning guides (no invented URLs)
    if not db.execute(select(LearningResource.id).limit(1)).first():
        for skill_name, title, rtype, summary, hours in RESOURCE_GUIDES:
            db.add(
                LearningResource(
                    skill_name=skill_name,
                    title=title,
                    resource_type=rtype,
                    summary=summary,
                    url=None,
                    estimated_hours=hours,
                    is_verified=True,
                )
            )

    # Coding practice bank
    for slug, title, diff, topic, prompt, starter, expected, hint, explanation in CODING_PROBLEMS:
        exists = db.execute(select(CodingProblem.id).where(CodingProblem.slug == slug)).first()
        if not exists:
            db.add(
                CodingProblem(
                    slug=slug,
                    title=title,
                    difficulty=diff,
                    topic=topic,
                    prompt=prompt,
                    starter_code=starter,
                    expected_output=expected,
                    test_cases=[{"input": "trace", "expected": expected}],
                    hint=hint,
                    explanation=explanation,
                )
            )

    # Demo Jobs (clearly labeled is_demo=True)
    if not db.execute(select(Job.id).limit(1)).first():
        for title, company, career_name, jtype, loc, req_skills, comp, desc in DEMO_JOBS:
            db.add(
                Job(
                    title=title,
                    company=company,
                    career=career_name,
                    job_type=jtype,
                    location=loc,
                    required_skills=req_skills,
                    stipend_or_ctc=comp,
                    description=desc,
                    is_demo=True,
                    is_active=True,
                )
            )

    db.commit()

    # RAG public knowledge base
    if not db.execute(select(RagDocument.id).limit(1)).first():
        for title, source, category, content in RAG_GUIDES:
            ingest_document(db, title=title, source=source, category=category, content=content, is_public=True)

    # Optional admin bootstrap from environment variables
    settings = get_settings()
    if settings.admin_bootstrap_email and settings.admin_bootstrap_password:
        email = settings.admin_bootstrap_email.strip().lower()
        existing_admin = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if not existing_admin:
            admin = User(
                name=settings.admin_bootstrap_name,
                email=email,
                password_hash=hash_password(settings.admin_bootstrap_password),
                role="admin",
                email_verified=True,
            )
            db.add(admin)
            db.flush()
            db.add(UserProfile(user_id=admin.id, degree="Administrator"))
            db.commit()
