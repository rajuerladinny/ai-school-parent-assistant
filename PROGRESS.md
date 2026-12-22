# Circular to Action pilot · 22 December 2026

Development only. The new page uses the existing FastAPI and HTML stack. It is disabled by default and unavailable in production, public demo mode and PostgreSQL mode. No existing school documents are imported.

## Local walkthrough

1. Use a fresh SQLite development database with fictional accounts and the existing setup described in README.md. Install Poppler utilities and Tesseract with English language data for file extraction. Paste works without either dependency.
2. Set SCHOOL_CIRCULARS=1 before startup. Optionally enable SCHOOL_CIRCULAR_OLLAMA=1 with a local Ollama model at 127.0.0.1 port 11434. OLLAMA_MODEL defaults to llama3.2:3b. Without the model the app uses keyword matching and manual translation.
3. Start with python -m uvicorn app.main:app and visit /circulars. Use the existing individual school_admin, staff and parent accounts. The shared key cannot publish. Development bootstrap endpoints are POST /api/staff-auth/accounts and POST /api/auth/parents.
4. As school admin, assign a fictional parent username to 5A. Keep another in 5B. Add each intended section separately. Membership changes apply to future publications. Removal permanently deletes the class receipts, associated reports and saved meeting plans in this pilot.
5. As staff, paste “Sports Day” followed by separate lines “Bring shoes” and “Pay INR 500 by 15 January 2027”. Check the suggested fields, set section 5A and select the deadline. Save for admin review. Uploads accept up to 5 MB and PDFs up to five pages. Original files are discarded. Verify the full text against the original.
6. As administrator, verify the draft and recipient count, then publish. To correct a published circular create a new draft with the same section and the previous notice number. Publication retires the previous notice and starts fresh receipts.
7. Sign in as the 5A parent, refresh the inbox, save tasks, acknowledge and import the calendar download. Check that 5B sees nothing. The calendar app controls alarms. Refresh the staff view to see acknowledgement totals.

## Review, packing and daily briefing

- Add a school day and optional books, homework or other materials. Staff enter the timetable and homework items manually. The UI deduplicates exact case-insensitive matches within a notice. Families get a dated packing list per notice. The briefing groups overdue, today and tomorrow items using Asia/Kolkata time and the notice deadline.
- Edit a saved draft as its author or a school administrator. Only an administrator can discard or publish. For API writes to an existing draft, send the digest returned by GET /api/circulars/staff as the If-Match header. A stale digest blocks the change. Refresh and review again.
- Opening the full notice, acknowledgement, packing and task progress are independent. Replacement notices get fresh receipts. Existing pilot SQLite files gain opened and packed fields on startup. Production and PostgreSQL circulars remain disabled.

## Family and school walkthrough

- Sign in as an administrator. Assign a fictional parent to a section before sending results. In Send a report card enter the same fictional student label consistently across terms. Use one subject per line, e.g. Maths, 76, Fractions. Confirm the recipient before sending. Each term is unique per parent, student label and section.
- The Report card tab calculates an unweighted average. The change is shown only when both subject sets match. Practice suggestions use the lowest-scoring subject and the staff-supplied topic. Meeting prep provides editable questions and notes per report. This does not create a teacher appointment.
- Give notices an event date or add a lesson date and notes for catch-up. My day uses India time. Catch-up groups by lesson date, falling back to the publication date when absent. Parent-selected dates do not update attendance.
- Ask by voice searches only notices delivered to the account, including supplied translations. Start each translation with its language name on a separate line. English, Kannada, Telugu, Tamil and Hindi are supported. Use typed questions if on-device recognition is unavailable. The audio controls require a compatible local language pack and user interaction. No audio is uploaded by the application.
- In School inbox, only an administrator sees the previous seven days of authenticated parent escalation totals by keyword topic. Counts exclude public questions and retired notice deliveries. Replace the FAQ outline with verified guidance for review.
- Report analysis, briefing, catch-up, question suggestions and topic grouping use deterministic rules. Optional local Ollama is confined to circular extraction and translation. No model is required for normal pilot use.

## Verification

- Run python -m unittest discover -s tests -p test_circulars.py for seven tests of scoped access, approval and family features. The model check uses simulated responses.
- Install Playwright and Chromium, then run python -m scripts.smoke_circulars. Set CHROMIUM_PATH for a local executable. The 390 px test covers all eight tools including Hindi text search, a calendar download, meeting edits and packing progress.
- Use TEST_POSTGRES_URL only with a disposable local PostgreSQL instance. The existing PostgreSQL tests are separate from the SQLite-only circular pilot. Offline tests use deterministic Chroma embeddings and disable automatic model loading.
- Live speech recognition and output, live Ollama quality and production deployment remain unverified. GitHub Actions results are tracked separately from local results.
- 22 December 2026. Combined offline run passed 246 tests with no skips and three deprecation warnings. The expanded Chromium smoke test passed separately.
