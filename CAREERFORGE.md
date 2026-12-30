# CareerForge local MVP

From the repository root in PowerShell, run the API in one terminal.

    $env:CAREERFORGE_MODE = "local"
    .\.venv\Scripts\python.exe -m uvicorn app:app --app-dir backend --host 127.0.0.1 --port 8000

In a second terminal from the same root, start the existing React app.

    Set-Location react-frontend
    node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort

Open http://127.0.0.1:5173 and register a synthetic student and a separate manager account. Passwords must have 15 to 128 characters. To grant the registered manager job management and student analytics access, run this from the root using the registered email, then sign in again.

    .\.venv\Scripts\python.exe backend/local_store.py manager@example.com

Use a single API process. Tokens expire in 30 minutes and become invalid on restart. Refreshing the browser requires login. The ignored backend/careerforge.sqlite3 stores accounts, reports, completion markers and jobs. Anyone with local database access can grant admin rights. Keep this development setup on loopback.

Review pasted resume text, confirm the extracted skills and enter a college to save an assessment. The latest report drives the roadmap and job highlights. Practicing a gap leaves the score unchanged until reassessment. Interview responses go to the local API for phrase checks and are discarded. Progress counts unique tasks.

Local SQLite is the default. The original PostgreSQL connection is opt-in with CAREERFORGE_MODE=postgres and requires its original configuration and schema. New preparation endpoints and roles are SQLite-only. Vite environment-file loading is disabled.

## Offline checks from the root

    .\.venv\Scripts\python.exe backend/smoke.py
    Set-Location react-frontend
    node resume.test.mjs
    node lessons.test.mjs
    node node_modules/eslint/bin/eslint.js src
    node node_modules/vite/bin/vite.js build --outDir ../.careerforge-check --emptyOutDir=false

## Interview practice

Write at least 15 words per prompt. The HR prompt checks for conflict, personal action, resolution and impact. The technical prompt checks for reproduction, cause, fix and verification. Each review shows the word count, detected cues and follow-up questions. Edit and resubmit to see how the guidance changes. A completed prompt counts once, regardless of retries.

The review uses regular expressions. It can miss paraphrases and count negated statements. It does not grade correctness, perform AI inference or record audio. Only the completion marker is stored. Feedback is temporary.

## Isolated browser check on Windows

After building the frontend with the command above, run from the repository root in a terminal that can launch Chrome.

    node tests/browser.mjs

The runner requires the installed Chrome at C:/Program Files/Google/Chrome/Application/chrome.exe and Node with built-in WebSocket support. It checks loopback ports 5173, 8000 and 9327 before launch and stops if any are occupied. It serves the built frontend, starts FastAPI with fresh in-memory SQLite, and launches headless Chrome with a separate temporary profile. It registers synthetic accounts and grants the manager role through the fixture process. No normal app server or existing database is needed. Chrome profile files may remain under the temporary directory with the forge-browser- prefix.

The script checks registration, login, job publishing, dashboard search, resume-to-assessment transfer, one roadmap step, both interview prompts, coding validation, saved jobs, progress after signing back in, separate admin history and job closure. A successful run ends with the browser and fixture shutdown check.

## Mobile browser checks

Use the same production build and isolated fixture as the desktop browser check. Run these commands separately from the repository root so the loopback ports are free for each run.

    node tests/browser.mjs 320
    node tests/browser.mjs 390 edge

These exercise Chrome at 320 × 568 and Edge at 390 × 844 CSS pixels. The Edge option uses the installed Windows browser under Program Files (x86). The runner enables touch emulation, scrolls targets into view, checks hit testing and dispatches touch events. Field values are supplied programmatically. It checks the sampled pages for horizontal overflow, clipped controls, targets below 44 CSS pixels tall, excessive collapsed header height and horizontal scrolling in report history.

On narrow screens use Menu for navigation and logout. Choosing a destination collapses the menu. Assessment history stacks labeled fields vertically.

These checks use desktop Chromium engines with mobile emulation. They do not test physical phones, virtual keyboard behavior, Firefox or Safari.

## Python practice

The bank in backend/coding.py contains 15 output-prediction exercises in three levels. Select a level or a particular exercise, trace the snippet, open the optional hint and submit the printed output without quotes. The API trims surrounding whitespace and compares case-sensitive text against a fixed key. It never executes a submitted answer or runs the displayed snippet. Correct responses unlock an explanation. Next unsolved exercise stays within the selected level.

Progress counts unique solved IDs across the entire bank. The first two IDs retain earlier completions. Each user can revisit solved explanations after signing in again. Wrong attempts, entered text and the selected filter are not stored.

## Roadmap and analytics

Each of the 12 supported skills has an offline concept note, portfolio exercise and self-check. The plan selects missing skills from the latest report and orders them by prerequisites. Weekly labels are suggested pacing. Marking practice is self-reported and does not verify mastery.

Admins can open Student analytics from navigation. The server checks the current account role on GET /prep/analytics. Figures exclude administrator accounts. The average and gap counts use one latest assessment per assessed student. Practice participation counts unique students with at least one completion in that category. Exercise totals count unique student and exercise pairs. Job interest counts saves for currently open jobs only. Reopen the page to refresh. The response contains aggregate counts and job details without student names, emails, answers or resumes.

## Local resume import

Pasted text stays in the browser. Selecting a DOCX sends the file to the authenticated local /prep/resume-docx endpoint. A successful import replaces the text area. Review extracted keywords before saving skills. The import does not store the document or extracted text. Saving a skill assessment persists the confirmed skill list and report as before.

The Python standard library reader processes only word/document.xml in memory. It ignores relationships, images, headers and footers. It accepts ordinary WordprocessingML body text in stored or deflated entries. Limits are 2 MiB per upload, 256 archive entries, 1 MiB of body XML, 64 XML levels and 100,000 text characters. Unsupported archives, DTDs and unreadable documents are rejected. This is a limited text importer, not a general document viewer. Layout, OCR and encrypted documents are unsupported.

No PDF text extraction library is installed in the project environment. Paste selectable PDF text manually. No cloud parser is used.

## Additional regression coverage

The API smoke test covers every coding key, wrong answers, explanation visibility, account isolation, repeat solves, analytics permissions and latest-report aggregation. It also checks synthetic DOCX input, malformed packages and size limits. The browser runner injects an in-memory synthetic DOCX into the file input, checks the extracted text, opens a roadmap self-check, tests a hint and a retry, solves Easy and Hard questions, signs back in and checks student progress and admin metrics.
