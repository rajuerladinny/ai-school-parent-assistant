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

## Verification

Run python -m unittest discover -s tests -p test_circulars.py. Three tests passed locally covering permissions, school and section boundaries, preview and file rejection, publication rollback, checklist and acknowledgement, duplicate and replacement handling, access removal, release guards and mocked model responses. Local generated English samples passed for PNG, JPEG, scanned PDF and text PDF. JavaScript syntax checked with Node.

Pending checks include live Ollama, translation quality, calendar client behaviour, mobile browser interaction and the full repository suite. The local Chromium launcher lacked its browser binary. See PRODUCT_ROADMAP.md for remaining release work.
