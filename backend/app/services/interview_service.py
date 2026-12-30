"""Mock interview question bank, follow-ups, and transparent rubric evaluation."""

from __future__ import annotations

import re

QUESTION_BANK: dict[str, dict[str, list[dict[str, str]]]] = {
    "hr": {
        "easy": [
            {
                "question": "Tell me about yourself and why you are interested in this role.",
                "follow_up": "Which single project best demonstrates the skills needed for this team?",
                "model_answer": "I am a final-year B.Tech CSE student focused on full-stack web development and SQL. In my CareerForge project I built secure REST APIs, database migrations, and accessible React views. I want to bring this engineering discipline to your internship team.",
            },
            {
                "question": "What are your biggest strengths and one area you are actively improving?",
                "follow_up": "How do you measure progress on the area you are improving?",
                "model_answer": "My strength is breaking ambiguous bugs into reproducible test cases. I am actively improving my system-design estimation skills by documenting trade-offs and benchmarking database queries on my projects.",
            },
        ],
        "medium": [
            {
                "question": "Describe a situation where you disagreed with a teammate and how you resolved it.",
                "follow_up": "What would you do differently if you faced the same disagreement today?",
                "model_answer": "During a capstone sprint, we disagreed on storing tokens in localStorage versus HttpOnly cookies. I proposed comparing security trade-offs against OWASP guidance, built a quick prototype, and we agreed on cookies with CSRF headers.",
            },
        ],
        "hard": [
            {
                "question": "Tell me about a time a project deadline slipped. How did you communicate and recover?",
                "follow_up": "What process change did you adopt afterwards?",
                "model_answer": "Our API integration fell behind by two days due to unexpected schema changes. I informed the mentor immediately, proposed a trimmed MVP scope, automated migration checks, and delivered the core tested features on time.",
            },
        ],
    },
    "technical": {
        "easy": [
            {
                "question": "Explain the difference between a primary key, foreign key, and index in SQL.",
                "follow_up": "When can adding too many indexes hurt application performance?",
                "model_answer": "A primary key uniquely identifies each row; a foreign key enforces referential integrity between tables; an index speeds up reads using structures like B-trees at the cost of slower writes and extra storage.",
            },
        ],
        "medium": [
            {
                "question": "How would you secure user authentication and prevent IDOR/BOLA in a REST API?",
                "follow_up": "How do you handle refresh token reuse or logout across all devices?",
                "model_answer": "Hash passwords with Argon2id, use short-lived sessions in HttpOnly Secure SameSite cookies with CSRF protection, enforce rate limiting, derive user_id strictly from the validated session on the server, and verify resource ownership on every query.",
            },
        ],
        "hard": [
            {
                "question": "Design a reliable upload and analysis pipeline for sensitive PDF resumes.",
                "follow_up": "How would you handle an AI provider returning HTTP 429 or going down?",
                "model_answer": "Validate extension, MIME, and magic bytes; store files privately with UUID keys; parse inside bounded limits; require user consent before external LLM calls; apply backoff with jitter only on retryable errors; and fall back gracefully to deterministic scoring.",
            },
        ],
    },
    "behavioral": {
        "easy": [
            {
                "question": "Tell me about a bug or technical concept that challenged you and how you learned it.",
                "follow_up": "How did you verify that you truly understood the solution?",
                "model_answer": "I struggled with CORS and SameSite cookies. I traced browser network headers step-by-step, documented the exact preflight flow, and wrote an automated integration test verifying credentialed requests.",
            },
        ],
        "medium": [
            {
                "question": "Describe a project you built end-to-end. What was the hardest trade-off you made?",
                "follow_up": "How did you know the trade-off worked for users?",
                "model_answer": "I chose a modular monolith over microservices for CareerForge to keep transactions simple, testing fast, and deployment affordable. It let us ship migrations, RBAC, and RAG cleanly while keeping module boundaries clear.",
            },
        ],
        "hard": [
            {
                "question": "Tell me about a time you received critical feedback on your code or design.",
                "follow_up": "How did that feedback change how you review others' work?",
                "model_answer": "A reviewer pointed out that my frontend route guards did not protect backend endpoints. I added server-side RBAC, wrote cross-user IDOR tests, and now review authorization on every endpoint first.",
            },
        ],
    },
    "role_specific": {
        "easy": [
            {
                "question": "What core engineering practices matter most when shipping a feature for your target role?",
                "follow_up": "Which of those practices do you already use in your own projects?",
                "model_answer": "Clear requirements, input validation, parameterized queries, automated unit and integration tests, meaningful error states, accessible UI, and concise pull requests.",
            },
        ],
        "medium": [
            {
                "question": "Walk through how you debug a slow API endpoint in production.",
                "follow_up": "How do you confirm the optimization improved latency without breaking correctness?",
                "model_answer": "Check structured logs and correlation IDs, isolate DB vs compute vs external API latency, inspect query plans for missing indexes or N+1 queries, add pagination or caching safely, and benchmark before and after.",
            },
        ],
        "hard": [
            {
                "question": "How would you evaluate whether an AI feature in a student app is safe and accurate?",
                "follow_up": "What fallback should users see when the AI service hits quota limits?",
                "model_answer": "Create an evaluation set measuring relevance, schema validity, hallucinations, prompt injection resistance, latency, and token cost. Distinguish retryable 429s from quota failures and keep deterministic features working offline.",
            },
        ],
    },
}

RUBRIC_CUES = {
    "structure": r"\b(first|second|then|finally|situation|task|action|result|because|therefore)\b",
    "specificity": r"\b(\d+|sql|api|test|metric|percent|%|project|database|react|python|security|docker)\b",
    "ownership": r"\b(i built|i designed|i tested|i fixed|i learned|i proposed|i measured|i implemented)\b",
    "reflection": r"\b(improved|learned|trade-off|next time|verified|measured|reduced|outcome)\b",
}


def pick_questions(interview_type: str, difficulty: str) -> list[dict[str, str]]:
    bucket = QUESTION_BANK.get(interview_type, QUESTION_BANK["technical"])
    items = bucket.get(difficulty) or bucket.get("medium") or bucket.get("easy") or []
    return list(items)


def evaluate_answer_deterministic(answer_text: str) -> dict[str, object]:
    text = (answer_text or "").strip()
    words = text.split()
    word_count = len(words)

    if word_count < 10:
        return {
            "score": 25.0,
            "criteria": {"length": 10, "structure": 20, "specificity": 20, "clarity": 50},
            "communication_feedback": "Answer is too brief to evaluate thoroughly. Aim for 60–150 words with a concrete example.",
            "improvement_tips": [
                "Use the STAR structure (Situation, Task, Action, Result) or explain the concept step by step.",
                "Include at least one concrete tool, metric, or project outcome.",
            ],
        }

    lower = text.lower()
    structure = 85 if re.search(RUBRIC_CUES["structure"], lower) else 50
    specificity = 90 if len(re.findall(RUBRIC_CUES["specificity"], lower)) >= 2 else 55
    ownership = 85 if re.search(RUBRIC_CUES["ownership"], lower) else 55
    reflection = 85 if re.search(RUBRIC_CUES["reflection"], lower) else 55
    length_score = 95 if 40 <= word_count <= 220 else (70 if 15 <= word_count <= 320 else 50)

    overall = round((structure * 0.2) + (specificity * 0.25) + (ownership * 0.2) + (reflection * 0.2) + (length_score * 0.15), 1)
    tips: list[str] = []
    if structure < 80:
        tips.append("Signpost your answer clearly (e.g., context -> action -> outcome).")
    if specificity < 80:
        tips.append("Mention specific technologies, constraints, or measurable results.")
    if reflection < 80:
        tips.append("Close by stating what you learned, verified, or would improve next time.")
    if not tips:
        tips.append("Clear, well-structured response. Practice delivering it concisely in under 2 minutes.")

    return {
        "score": overall,
        "criteria": {
            "structure": structure,
            "specificity": specificity,
            "ownership": ownership,
            "reflection": reflection,
            "length": length_score,
        },
        "communication_feedback": (
            f"Word count: {word_count}. "
            + ("Well-paced and detailed response." if overall >= 75 else "Good start — add clearer structure and specific evidence.")
        ),
        "improvement_tips": tips,
    }
