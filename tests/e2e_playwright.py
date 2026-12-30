"""Live Playwright E2E verification against running CareerForge Docker Compose stack."""

from __future__ import annotations

import os
import sys
import uuid

from playwright.sync_api import sync_playwright

BASE_URL = os.getenv("E2E_BASE_URL", "http://127.0.0.1:8080")


def main() -> None:
    email = f"e2e.{uuid.uuid4().hex[:8]}@example.com"
    password = "E2eStrongPass!2026"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        console_errors: list[str] = []
        page.on("pageerror", lambda err: console_errors.append(str(err)))

        # 1. Load login page
        page.goto(BASE_URL, wait_until="networkidle")
        assert page.get_by_role("heading", name="CareerForge").is_visible()

        # 2. Register
        page.get_by_role("button", name="register").click()
        page.get_by_label("Full Name").fill("E2E Student")
        page.get_by_label("Email Address").fill(email)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Create account").click()
        page.get_by_role("status").wait_for(timeout=10000)

        # 3. Login
        page.get_by_label("Email Address").fill(email)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Sign in").click()
        page.get_by_role("heading", name="Placement Readiness Dashboard").wait_for(timeout=10000)

        # 4. Reload persists session via HttpOnly cookie
        page.reload(wait_until="networkidle")
        page.get_by_role("heading", name="Placement Readiness Dashboard").wait_for(timeout=10000)

        # 5. Skill Gap Analysis
        page.get_by_role("link", name="Skill Gap", exact=True).click()
        page.get_by_role("heading", name="Skill Gap Analysis").wait_for(timeout=10000)
        page.get_by_role("button", name="Analyze Skills").click()
        page.get_by_text("Ready", exact=False).first.wait_for(timeout=10000)

        # 6. Coding Practice (verify safe disabled-sandbox notice & solve first problem)
        page.get_by_role("link", name="Coding Practice", exact=True).click()
        page.get_by_text("disabled on the API host", exact=False).wait_for(timeout=10000)
        page.get_by_label("Expected Output").fill("14")
        page.get_by_role("button", name="Check Output").click()
        page.get_by_text("Correct!", exact=False).wait_for(timeout=10000)

        # 7. Jobs (verify DEMO DATA label)
        page.get_by_role("link", name="Jobs", exact=True).click()
        page.get_by_text("DEMO DATA", exact=False).first.wait_for(timeout=10000)

        # 8. Career RAG Assistant
        page.get_by_role("link", name="Career RAG", exact=True).click()
        page.get_by_label("Ask a career guidance question").fill("How should I prepare for technical interviews?")
        page.get_by_role("button", name="Ask").click()
        page.get_by_text("Citations", exact=False).wait_for(timeout=10000)

        # 9. Sign out
        page.get_by_role("button", name="Sign out").click()
        page.get_by_role("heading", name="CareerForge").wait_for(timeout=10000)

        browser.close()

    if console_errors:
        print("E2E PAGE ERRORS:", console_errors)
        sys.exit(1)

    print("PLAYWRIGHT_E2E_PASSED")


if __name__ == "__main__":
    main()
