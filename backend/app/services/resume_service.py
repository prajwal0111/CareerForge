"""Hardened PDF & DOCX resume extraction, section detection, skill matching, and ATS estimate."""

from __future__ import annotations

import io
import re
import zipfile
from xml.parsers import expat

from pypdf import PdfReader

from app.core.errors import AppError

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"
MAX_DOCX_XML_BYTES = 1_500_000
MAX_ZIP_ENTRIES = 256
MAX_UNCOMPRESSED_BYTES = 12 * 1024 * 1024
MAX_PDF_PAGES = 20

SECTION_PATTERNS = {
    "education": r"\b(education|academic|b\.?tech|b\.?e\.?|degree|university|college)\b",
    "skills": r"\b(skills|technologies|tech stack|tools|programming languages)\b",
    "projects": r"\b(projects|academic projects|personal projects|built)\b",
    "experience": r"\b(experience|internship|intern|employment|work history)\b",
    "achievements": r"\b(achievements|awards|certifications|hackathons|honors)\b",
    "summary": r"\b(summary|objective|profile|about me)\b",
}

KNOWN_SKILL_TOKENS = {
    "python": ["python", "python3"],
    "sql": ["sql", "postgresql", "postgres", "mysql", "sqlite"],
    "statistics": ["statistics", "statistical", "probability"],
    "machine learning": ["machine learning", "ml", "scikit-learn", "sklearn"],
    "pandas": ["pandas", "numpy"],
    "git": ["git", "github", "version control"],
    "dsa": ["dsa", "data structures", "algorithms", "leetcode"],
    "oop": ["oop", "object oriented", "object-oriented"],
    "fastapi": ["fastapi", "rest api", "restful api"],
    "docker": ["docker", "containerization", "containers"],
    "html": ["html", "html5"],
    "css": ["css", "css3", "tailwind", "tailwindcss"],
    "javascript": ["javascript", "es6", "js"],
    "typescript": ["typescript", "ts"],
    "react": ["react", "reactjs", "react.js"],
    "linux": ["linux", "bash", "shell scripting"],
    "networking": ["networking", "tcp/ip", "http", "dns"],
    "owasp": ["owasp", "appsec", "web security", "application security"],
    "java": ["java"],
    "c++": ["c++", "cpp"],
    "node.js": ["node.js", "nodejs"],
}


def validate_upload_magic(filename: str, content_type: str, data: bytes, max_bytes: int) -> tuple[str, str]:
    """Validate extension, MIME type, size limit, and magic signature bytes."""
    if not data:
        raise AppError(400, "empty_file", "Uploaded file is empty.")
    if len(data) > max_bytes:
        raise AppError(413, "file_too_large", f"File exceeds maximum size of {max_bytes // (1024 * 1024)} MB.")

    lower_name = (filename or "").lower().strip()
    media = (content_type or "").split(";")[0].strip().lower()

    if lower_name.endswith(".pdf"):
        if not data.startswith(b"%PDF-"):
            raise AppError(400, "invalid_signature", "File content does not match a valid PDF signature.")
        if media and media not in (PDF_MIME, "application/octet-stream"):
            raise AppError(415, "invalid_mime", "Unsupported MIME type for PDF upload.")
        return ".pdf", PDF_MIME

    if lower_name.endswith(".docx"):
        if not data.startswith(b"PK\x03\x04"):
            raise AppError(400, "invalid_signature", "File content does not match a valid DOCX archive.")
        if media and media not in (DOCX_MIME, "application/octet-stream"):
            raise AppError(415, "invalid_mime", "Unsupported MIME type for DOCX upload.")
        return ".docx", DOCX_MIME

    raise AppError(415, "unsupported_type", "Only .pdf and .docx resumes are supported.")


def extract_docx_text(data: bytes) -> str:
    """Hardened in-memory DOCX text extraction blocking DTDs, XXE, entities, macros, and zip bombs."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise AppError(400, "docx_too_many_entries", "DOCX archive has too many entries.")
            total_uncompressed = 0
            for info in infos:
                name_lower = info.filename.lower()
                if info.flag_bits & 0x1:
                    raise AppError(400, "docx_encrypted", "Encrypted DOCX files are not supported.")
                if "vbaproject.bin" in name_lower:
                    raise AppError(400, "docx_macro", "Macro-enabled documents are not allowed.")
                if info.file_size < 0:
                    raise AppError(400, "docx_invalid", "Invalid DOCX entry size.")
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                    raise AppError(400, "docx_zip_bomb", "DOCX uncompressed size exceeds safety limits.")

            if "word/document.xml" not in archive.namelist():
                raise AppError(400, "docx_invalid", "Missing word/document.xml inside DOCX.")

            xml_bytes = archive.read("word/document.xml")
            if len(xml_bytes) > MAX_DOCX_XML_BYTES:
                raise AppError(400, "docx_xml_too_large", "DOCX document XML exceeds safety limit.")
    except zipfile.BadZipFile as exc:
        raise AppError(400, "docx_corrupt", "Uploaded file is not a valid DOCX archive.") from exc

    text_parts: list[str] = []
    depth = 0
    in_text = False

    def _reject(*_args, **_kwargs) -> None:
        raise AppError(400, "docx_unsafe_xml", "DOCX contains disallowed XML declarations or entities.")

    def _start(tag: str, _attrs: dict[str, str]) -> None:
        nonlocal depth, in_text
        depth += 1
        if depth > 64:
            raise AppError(400, "docx_too_deep", "DOCX XML nesting exceeds safety limit.")
        local = tag.split("}")[-1].split(":")[-1]
        if local == "t":
            in_text = True
        elif local in ("p", "br", "tr"):
            text_parts.append("\n")
        elif local == "tc":
            text_parts.append(" ")

    def _end(tag: str) -> None:
        nonlocal depth, in_text
        depth = max(0, depth - 1)
        local = tag.split("}")[-1].split(":")[-1]
        if local == "t":
            in_text = False

    def _char(chunk: str) -> None:
        if in_text:
            text_parts.append(chunk)

    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = _reject
    parser.ExternalEntityRefHandler = _reject
    parser.EntityDeclHandler = _reject
    parser.NotationDeclHandler = _reject
    parser.UnparsedEntityDeclHandler = _reject
    parser.StartElementHandler = _start
    parser.EndElementHandler = _end
    parser.CharacterDataHandler = _char

    try:
        parser.Parse(xml_bytes, True)
    except AppError:
        raise
    except expat.ExpatError as exc:
        raise AppError(400, "docx_malformed_xml", "Malformed XML inside DOCX document.") from exc

    return re.sub(r"\n{3,}", "\n\n", "".join(text_parts)).strip()


def extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise AppError(400, "pdf_encrypted", "Encrypted PDF files are not supported.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise AppError(400, "pdf_too_long", f"PDF exceeds maximum of {MAX_PDF_PAGES} pages.")
        pages = [(page.extract_text() or "") for page in reader.pages]
        return re.sub(r"\n{3,}", "\n\n", "\n\n".join(pages)).strip()
    except AppError:
        raise
    except Exception as exc:
        raise AppError(400, "pdf_parse_error", "Could not safely parse PDF text.") from exc


def detect_sections(text: str) -> list[str]:
    lower = (text or "").lower()
    return [sec for sec, pat in SECTION_PATTERNS.items() if re.search(pat, lower)]


def extract_skills_from_text(text: str) -> list[str]:
    lower = f" {(text or '').lower()} "
    found: list[str] = []
    for canonical, aliases in KNOWN_SKILL_TOKENS.items():
        for alias in aliases:
            escaped = re.escape(alias)
            # Boundary check that preserves punctuation like c++, c#, node.js
            pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
            if re.search(pattern, lower):
                found.append(canonical)
                break
    return sorted(set(found))


def analyze_resume_deterministic(
    *,
    text: str,
    target_skills: list[str],
    job_description: str = "",
) -> dict[str, object]:
    sections = detect_sections(text)
    detected_skills = extract_skills_from_text(text)

    jd_skills = extract_skills_from_text(job_description) if job_description.strip() else []
    reference_skills = sorted(set([s.lower() for s in target_skills] + jd_skills))
    if not reference_skills:
        reference_skills = ["python", "sql", "git", "dsa"]

    matched = sorted(set(detected_skills) & set(reference_skills))
    missing = sorted(set(reference_skills) - set(detected_skills))

    skill_ratio = len(matched) / max(1, len(reference_skills))
    section_score = min(1.0, len(sections) / 4.0)
    has_metrics = bool(re.search(r"\b\d+\s*(%|x|\+|ms|s|users|requests|projects|k|m)\b", text, re.IGNORECASE))
    word_count = len((text or "").split())
    length_score = 1.0 if 180 <= word_count <= 900 else (0.7 if 80 <= word_count <= 1200 else 0.4)

    ats_estimate = round(
        min(100.0, (skill_ratio * 55.0) + (section_score * 20.0) + (15.0 if has_metrics else 5.0) + (length_score * 10.0)),
        1,
    )

    suggestions: list[str] = []
    formatting_feedback: list[str] = []

    if missing:
        suggestions.append(f"Highlight genuine experience or projects covering: {', '.join(missing[:6])}.")
    if not has_metrics:
        suggestions.append("Add truthful quantified impact (e.g., latency reduced by 20%, 500+ test cases, 3 modules built).")
    if "projects" not in sections:
        formatting_feedback.append("Add a clearly labeled 'Projects' section with problem, tech stack, and outcome.")
    if "skills" not in sections:
        formatting_feedback.append("Add a dedicated 'Skills' section grouped by languages, frameworks, and tools.")
    if word_count < 150:
        formatting_feedback.append("Resume text appears short; expand project descriptions with your specific contributions.")
    elif word_count > 1000:
        formatting_feedback.append("Resume appears lengthy for a fresher/intern role; aim for a crisp one-page layout.")
    if not formatting_feedback:
        formatting_feedback.append("Good core section structure detected. Keep bullet points concise and consistent.")
    if not suggestions:
        suggestions.append("Strong keyword alignment with the target profile. Verify every claim before submitting.")

    return {
        "detected_sections": sections,
        "extracted_skills": detected_skills,
        "matched_keywords": matched,
        "missing_skills": missing,
        "ats_score_estimate": ats_estimate,
        "suggestions": suggestions,
        "formatting_feedback": formatting_feedback,
        "word_count": word_count,
        "disclaimer": "Estimated ATS compatibility score based on deterministic heuristics — not an official hiring-system score.",
    }
