# Circular to Action pilot · 22 December 2026

Development only. The new page uses the existing FastAPI and HTML stack. It is disabled by default and unavailable in production, public demo mode and PostgreSQL mode. No existing school documents are imported.

## Local walkthrough

1. Use a fresh SQLite development database with fictional accounts and the existing setup described in README.md. Install Poppler utilities and Tesseract with English language data for file extraction. Paste works without either dependency.
2. Set SCHOOL_CIRCULARS=1 before startup. Optionally enable SCHOOL_CIRCULAR_OLLAMA=1 with a local Ollama model at 127.0.0.1 port 11434. OLLAMA_MODEL defaults to llama3.2:3b. Without the model the app uses keyword matching and manual translation.
3. Start with python -m uvicorn app.main:app and visit /circulars. Use the existing individual school_admin, staff and parent accounts. The shared key cannot publish. Development bootstrap endpoints are POST /api/staff-auth/accounts and POST /api/auth/parents.
4. As school admin, assign a fictional parent username to 5A. Keep another in 5B. Add each intended section separately. Membership changes apply to future publications. Removal deletes the class receipts including progress.
5. As staff, paste “Sports Day” followed by separate lines “Bring shoes” and “Pay INR 500 by 15 January 2027”. Check the suggested fields, set section 5A and select the deadline. Save for admin review. Uploads accept up to 5 MB and PDFs up to five pages. Original files are discarded. Verify the full text against the original.
6. As administrator, verify the draft and recipient count, then publish. To correct a published circular create a new draft with the same section and the previous notice number. Publication retires the previous notice and starts fresh receipts.
7. Sign in as the 5A parent, refresh the inbox, save tasks, acknowledge and import the calendar download. Check that 5B sees nothing. The calendar app controls alarms. Refresh the staff view to see acknowledgement totals.

## Review, packing and daily briefing

- Add a school day and optional books, homework or other materials. Staff enter the timetable and homework items manually. The UI deduplicates exact case-insensitive matches within a notice. Families get a dated packing list per notice. The briefing groups overdue, today and tomorrow items using Asia/Kolkata time and the notice deadline.
- Edit a saved draft as its author or a school administrator. Only an administrator can discard or publish. For API writes to an existing draft, send the digest returned by GET /api/circulars/staff as the If-Match header. A stale digest blocks the change. Refresh and review again.
- Opening the full notice, acknowledgement, packing and task progress are independent. Replacement notices get fresh receipts. Existing pilot SQLite files gain opened and packed fields on startup. Production and PostgreSQL circulars remain disabled.

## Verification

- Run python -m unittest discover -s tests -p test_circulars.py for five targeted API tests. The model test uses mocked responses. English extraction was checked with generated PNG, JPEG, scanned PDF and text PDF samples.
- For the mobile smoke test install Playwright and Chromium, then run python -m scripts.smoke_circulars. CHROMIUM_PATH can point to a local executable. A 390 px Chromium walkthrough passed including staff editing, publication, dated packing, saved progress, briefing, acknowledgement and calendar download.
- Combined offline run passed 243 tests with no skips using disposable PostgreSQL 16, SQLite and Chroma with deterministic embeddings. A subsequent focused run passed all three retrieval gate tests including a newly added offline regression. Set RAG_AUTO_LOAD=0 to prevent automatic embedding downloads in a fresh process. No production database settings changed. PostgreSQL checks cover existing database features, not PostgreSQL circulars.
- GitHub workflows are manual. Record hosted results separately. Remaining checks include live Ollama, native translation review, calendar import behaviour, upload hardening and production readiness.
