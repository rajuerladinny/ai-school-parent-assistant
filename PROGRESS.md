# Circular to Action pilot · 22 December 2026

The authenticated pilot is development only. The new page uses the existing FastAPI and HTML stack. Disabled by default and unavailable in production or public demo mode. PostgreSQL uses a separate local pilot entry point. No existing school documents are imported.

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
- Opening the full notice, acknowledgement, packing and task progress are independent. Replacement notices get fresh receipts. Existing pilot SQLite files gain opened and packed fields on startup. The normal application still refuses PostgreSQL startup.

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
- Use TEST_POSTGRES_URL only with a disposable local PostgreSQL instance. The PostgreSQL family tests run the separate pilot application with a restricted login. Offline tests use deterministic Chroma embeddings and disable automatic model loading.
- Live speech recognition and output, live Ollama quality and production deployment remain unverified. GitHub Actions results are tracked separately from local results.
- 22 December 2026. Combined offline run passed 246 tests with no skips and three deprecation warnings. The expanded Chromium smoke test passed separately.

## PostgreSQL and document-processing milestone

The development-only server exposes login, logout, the family UI and circular endpoints. The main application's production checks are unchanged. Only use synthetic fixtures. No hosting settings or real databases need to change.

1. Install requirements.txt and psycopg[binary] 3.x. Use a disposable PostgreSQL 16 instance and matching version 16 backup tools. Configure SCHOOL_POSTGRES_ADMIN_DSN for migration commands only.
2. Run python -m scripts.postgres_migrations against an empty database or an existing versioned schema. An untracked, exact legacy 001+002 schema requires the existing --adopt-existing process before migration. Version 003 adds family tables. This upgrade does not import earlier SQLite pilot records.
3. Run python -m scripts.postgres_runtime_role --role school_family --family-only. Grant this group to a dedicated non-owner login with no other grants. Supply its connection string as SCHOOL_POSTGRES_DSN. Do not pass the admin DSN to the server. The app does not create accounts. For a self-contained walkthrough use the automated test below.
4. Set SCHOOL_ENV=development, SCHOOL_CIRCULARS=1 and SCHOOL_DATABASE_BACKEND=postgres. Run python -m uvicorn app.postgres_pilot:app --host 127.0.0.1 and open /circulars. The pilot rejects owner privileges and excludes the shared-key administration routes.
5. For the automatic synthetic walkthrough set TEST_POSTGRES_URL to a disposable PostgreSQL server with database and role creation privileges. Install Playwright and Chromium, set SCHOOL_TEST_MOBILE=1 and optionally CHROMIUM_PATH. Run python -m pytest -q tests/test_postgres_family.py. This creates temporary databases, provisions restricted logins, exercises the UI and checks an actual dump and restore.

Preview checks reject oversized requests before form parsing. The maximum file is 5 MiB with 128 KiB additional form overhead. Images are limited to 16 megapixels and 10,000 pixels per side. Mixed PDFs combine selectable text with OCR from rendered pages. Exact repeated OCR lines are filtered. Verify every amount and date before publishing. Install Poppler, Tesseract and the language packs eng, hin, kan, tam or tel as needed. Linux prlimit caps parser CPU, address space and file size when installed. These controls do not replace malware scanning. The parser runs without application credentials in its environment.

English OCR was tested with real synthetic PDF, PNG and JPEG files including a mixed page. Other language packs, live Ollama and physical audio are unverified.
Local verification passed 254 tests with no failures or skips, including the PostgreSQL mobile workflow and backup restore. Three deprecation warnings remain.

## M9 · 22 December 2026

Updated the family and staff screens with responsive navigation, inline illustrations, labelled progress indicators and a compact daily briefing. A circular with an event and pending tasks on the same day appears once in the briefing. Outstanding tasks still appear after acknowledgement. Completed tasks disappear after saving. A different deadline retains its own reminder.

- Seven focused circular tests passed. The SQLite Playwright walkthrough passed including the combined reminder, overdue and separate section examples, Hindi typed search and horizontal overflow checks on staff and parent pages at 320, 390 and 768 CSS pixels.
- Captured nine views in Chromium with fictional data. Mobile device speech, live translations and production activation remain outside this milestone.
- All 14 local vector tests passed separately with deterministic embeddings.
- The offline suite passed 241 tests including PostgreSQL mobile and restore checks, with four deprecation warnings. All 13 skips required Chroma and passed in the separate vector run above. Across both runs 254 distinct tests passed.

## M10 · 23 December 2026

- Ran python -m scripts.check_circular_languages with Playwright Chromium, Noto Sans Kannada, Telugu and Devanagari, and Tesseract with eng, kan, tel and hin language packs. Set TESSDATA_PREFIX if using a separate model directory and CHROMIUM_PATH for a custom Chromium. Each of three clean fictional PNG notices matched its reference text, date and water bottle task. This small sample does not establish accuracy on phone photos.
- Seven focused circular tests and four language tests passed. Translation tests use simulated model replies. Ordered numeric tokens allow local decimal digits. Reformatting or reordering numbers can trigger manual review. Passing this check cannot establish meaning or completeness.
- The SQLite mobile walkthrough passed. The browser test uses synthetic on-device recognition and synthesis callbacks, including cancellation, ignoring late results, missing voice and typed fallback. Hindi search uses a staff-entered translation. Telugu and Kannada callback tests use fictional browser fixtures.
- With a configured local Ollama model, run SCHOOL_CIRCULAR_OLLAMA=1 python -m scripts.check_circular_languages --model. Have fluent reviewers check each draft against the event, date, required item and no-payment instruction. No live Ollama model was available here.
- Physical Android test pending. Use a fictional family and an approved notice in each language. On the phone, select a language, speak the sample question and check the transcript before searching. Confirm the source, date, pronunciation and stop control. Repeat with microphone permission denied and a missing language pack. Confirm typed search still works. Never use real student records for this pilot.
- Combined offline suite passed 258 tests including PostgreSQL mobile and restore checks and deterministic vector integration. No skips, three warnings. The separate live-model probe returned no drafts for any language because no local model was running.

## M11 · 23 December 2026

- Start with a disposable pilot. SQLite creates the new tables during setup. PostgreSQL requires migration 004 and refreshed family role grants. Use a newly provisioned restricted pilot role as described above. Both backends scope settings by the authenticated school and parent.
- From My day, open Evening reminders. Select topics, a local hour from 4 to 8 PM India time and opt in to email or WhatsApp. Both channels start off. Save with both unchecked to unsubscribe. These preferences control evening alerts only. The day's briefing and existing calendar downloads remain available.
- Run python -m scripts.family_reminders with the same pilot database and environment to preview counts. This command defaults to no network delivery and records no claims. A scheduler can invoke it hourly from 16 through 20 Asia/Kolkata. It considers only active families with current published receipts and tomorrow's dates. No system scheduler was installed. The selected time is the earliest eligible hour, with catch-up until 9 PM.
- Delivery requires SCHOOL_REMINDER_DELIVERY=1 and an explicit --send flag. Use only operator-verified fictional test contacts in SCHOOL_VERIFIED_REMINDER_CONTACTS, a JSON map keyed by school ID and parent ID joined with a colon. Each value can include email and whatsapp (international digits). Rebuild the map for each database and remove revoked or changed contacts. Do not commit contact information or credentials.
- Email uses SCHOOL_SMTP_HOST, SCHOOL_SMTP_FROM, SCHOOL_SMTP_USER and SCHOOL_SMTP_PASSWORD with implicit TLS on port 465. WhatsApp uses SCHOOL_WA_VERSION, SCHOOL_WA_PHONE_ID, SCHOOL_WA_TOKEN, SCHOOL_WA_TEMPLATE and SCHOOL_WA_LANGUAGE. Use an approved generic reminder template with no parameters. No circular, student name or amount is included in the provider payload.
- A committed claim prevents repeat attempts for the same school, family, channel and Indian date. Provider acceptance is not proof of receipt. A timeout or interrupted process can leave an uncertain or claimed row. Reconcile against provider records before manual follow-up. This pilot intentionally avoids automatic retries after an ambiguous result.
- The SQLite browser walkthrough passed with a fictional Annual Day notice and a Sports Day question. The assistant reported no match and supplied no unrelated date. All eight focused circular tests passed. Provider calls were mocked. No messages were sent.
- The full offline suite passed 261 tests with no skips and three deprecation warnings. This included PostgreSQL migration and restore, mobile browser checks, restricted family access and deterministic vector integration.

## M12 · 23 December 2026

1. Use fictional data. SQLite creates family_children and child_progress during pilot setup. For PostgreSQL apply migration 005 and provision the updated restricted family role before opening the dashboard. Both tables participate in backup verification.
2. As a school admin, open Manage class recipients. Verify the roster offline. Enter the parent username, section, exact student label and school student code. Confirm the link. Repeat for each sibling. Codes are unique per school and family. Give same-section siblings distinct labels. Blank student fields preserve class-only access. Removing a class removes all child links and progress for that family in the class, including reports and notes.
3. The first linked child in a class inherits previously saved class checklists and packing progress. Additional siblings start with empty lists. Notices are scoped to existing family receipts. The new dashboard endpoint is the source for child progress. The older mine endpoint retains its original family receipt format.
4. Publish school work with a deadline and tasks, and exams with an event date. Use the exact linked name, code and class for new report cards. Prior reports are matched by exact label and class. Review historical names before linking. Parent users can switch between Everyone and individual children. This is a filter within one parent account, not separate child logins.
5. The family calendar groups event, deadline and packing details by child, notice and day. Each child's evening reminder inclusion saves immediately. Family-wide channels and delivery hour still require Save reminders. Delivery remains off by default. No live contacts or messages were used.

Nine focused SQLite tests passed, including cross-school, cross-family, wrong-class and same-class sibling checks. The mobile walkthrough switches from the combined agenda to an individual report, then verifies the other child's report and packing progress. The profile switch waits for preferences before replacing the visible family data.
Combined offline suite passed 262 tests with no skips and three deprecation warnings, including PostgreSQL restricted access, the mobile walkthrough and backup restore. No production changes were applied.

## M13 and M14 · 23 December 2026

- M12 merged via PR 49. PR 50 enabled all three workflows on pull requests and pushes to main. Verified successful push runs 51229678095, 51229678097 and 51229678154 on 4fd6cee. Manual dispatch remains enabled.
- /api/ready checks for a readable active school and, when configured, a responding scanner. /api/health still reports the current mode. Configure SCHOOL_CLAMD_SOCKET as a local Unix socket with current signatures and a stream limit above 5 MiB. SCHOOL_REQUIRE_SCAN=1 enables fail-closed behaviour even when no socket is configured. Production always requires the scanner. A positive result rejects the upload before content extraction. An unavailable or malformed scanner response prevents parsing. Protocol tests use simulated responses. Live scanner behaviour and signature freshness need operational verification.
- Validation errors omit submitted values on both API surfaces. The school.operations logger records API write outcomes with route templates and request IDs. Configure a protected INFO log sink and retention policy before real use. This is operational telemetry, not a complete identity audit.
- python -m scripts.check_demo_release runs a temporary fictional demo, checks isolation and makes 80 in-process requests with 8 workers. Local p95 was 135.3 ms. This is a regression check only. It excludes Render cold start, production networking and real-school traffic.
- Nine focused circular tests and 268 combined offline tests passed with no skips and three warnings. This includes disposable PostgreSQL, restore, Chromium mobile flows and deterministic vector tests.
- For the existing demo, sync the Blueprint or verify the same settings in Render. Check the deployed SHA against the successful main run, /api/ready for ready with demo_mode true and /circulars for HTTP 404. If checks fail, retain or restore the last verified demo release and inspect service logs. Do not use production secrets or school data in this environment.
- Production remains blocked by the main database compatibility gate. The restricted PostgreSQL pilot is for development only. Do not bypass the gate or enable student records on the ephemeral demo. Complete startup and route validation against a restricted PostgreSQL role, provision TLS Redis and vetted scanner infrastructure, and verify recovery and privacy controls before a real launch.

## M15 · 23 December 2026

The demo homepage now uses the family components with fictional data. Choose Try as School Admin, suggest action items for the sample, save and publish. Switch to Try as Parent to see the class notice. Reload to reset. Ask AI opens the existing assistant separately. Real school APIs remain disabled in demo mode. The release rehearsal checks both pages and CI exercises role switching, class filtering, reset and the chat link in Chromium.

## M16–M20 · 23 December 2026

Extended the public dashboard with the shared assistant panel, contextual suggestions, reviewed actions, guided language support and prioritised next steps. The pilot and production authentication requirements are unchanged. The additional code runs only in demo mode. No school operations are sent by the demo actions.

Local checks passed for nine circular tests, 80 rehearsal requests and the Chromium flow at mobile and desktop widths. The flow covers disabling the background in full screen, conversation recovery, the school API, profile and role resets, meeting draft, calendar download, reminder confirmation, translated and original text, and task completion. Run python -m scripts.smoke_showcase with CHROMIUM_PATH set to Chrome. Hardware microphone input, speech output and external calendar import were not tested. The full integration suite runs in GitHub Actions.

## M21–M22 · Fictional PostgreSQL service

Isolated entry point app.school_pilot with restricted role, no shared-key routes, text-only previews, PostgreSQL login budget and single-use activation. Nine circular tests and an isolated PostgreSQL activation test passed locally. Production startup restrictions are unchanged. No real enrolment.

## M23–M25 · Onboarding and teaching

Use python -m scripts.pilot_setup --help with a separate operator login after applying pilot/schema.sql, pilot/runtime.sql and pilot/grants.sql. Use pilot/sample.csv only for the rehearsal. CSV preview and commit target existing parent accounts in the administrator's school. Teacher drafts are class-bound and require an administrator to publish. Reports require a verified child link. Two PostgreSQL tests passed, including cross-school, cross-class, replay and restart cases.

## M26–M28 · Account-backed family tools

Authenticated families can use saved circulars, profile progress, marks, meeting notes and reminder preferences. The shared panel retrieves authorised records. Policy answers use the session school and active keyword matches only. Notification previews read saved email and WhatsApp preferences. A browser test notification requires an explicit click and browser permission. External email, WhatsApp and background push delivery are disabled for the fictional rehearsal. Four PostgreSQL tests passed locally including the signed-in Chromium walkthrough and recovery session invalidation.

## M29–M30 · Fictional rehearsal

Restricted database audit trigger, activation expiry, login budget, recovery, logout and isolated backup restore checks. The fixture covers one administrator, two teachers and 20 families. Rehearse activation, sign-in, review, publishing, scoped answers and a second session. See pilot/README.md for operator setup, limitations and rollback. M30 real-school enrolment awaits school approval.

## M31 · 24 December 2026

Chromium at 390 and 1440 pixels passed the fictional teacher, director and parent walkthrough against disposable PostgreSQL. Drafts stayed hidden until review. Checklist completion persisted across sign-out without implicitly acknowledging a notice. An explicit acknowledgement appeared in the staff receipt count. Run SCHOOL_TEST_MOBILE=1 python -m pytest -q tests/test_school_pilot.py with TEST_POSTGRES_URL and a Chromium executable. Hosted account testing remains separate.

## M32 · 24 December 2026

Admin setup supports the display name, three built-in logo choices and section suggestions. It changes neither the login slug nor teacher assignments. Profile isolation and 390/1440 Chromium tests passed against local PostgreSQL.

## M33 · 24 December 2026

Paste a selection from Excel or choose a UTF-8 CSV. Direct workbook uploads are excluded. New accounts use a separate flow from existing links and receive single-use codes shown to the administrator. The integration test verified siblings, repeated imports, staff restrictions, two schools and redemption against a disposable database. No invitations sent.

## M34 · 24 December 2026

The pilot register records Present, Absent or Late for a linked child. Families see an in-app absence count for today and the last 31 days of marks. No external alerts. Restricted PostgreSQL tests covered corrections, class assignments and unrelated schools.

## M35 · 24 December 2026

Per-student assignments accept one text response and one staff review. The integration test checked access, repeat submissions and visibility. Browser tests use fictional students only. Install pilot/classroom.sql before enabling this version.

## M36–M37 · 24 December 2026

Parent-only weekly review shows assessment dates, score differences and a local linear trend after three dates. No predicted grades. A saved weekly focus and session length use the next homework deadline or lowest subject as an editable suggestion. Scoped API tests and both browser sizes passed.

## M38 · 24 December 2026

A family and its assigned teaching team share the latest 50 in-app messages for a child. A teacher offers a 15-minute appointment in India time. Only the linked family can book. Tested cross-class and cross-school denial and duplicate reservation handling. No external calendar or message is sent.

## M39 · 24 December 2026

Channel-specific previews do not include student details. Rehearsed a successful email and an uncertain WhatsApp outcome using an injected fake provider. The second pass produced no duplicate delivery. No external traffic, background push service or verified recipient directory. Real provider activation remains pending.

## M40 · 24 December 2026

Pilot readiness checks cover every new table and required enrolment functions. On a disposable PostgreSQL cluster the restore test found all six new tables. Two focused restore and delivery tests passed. The pilot remains fictional. School approval, signed-off retention periods, real provider checks and an operational recovery drill remain open.

## M41–M43 · 24 December 2026

The weekly review flags a negative trend and a declining latest score after three dates. Five-question printable maths practice supports unit fractions, multiplication and subtraction. Hints are generated locally from the question. Both browser sizes passed the answer and hint flow after giving study-plan fields unique identifiers. These are deterministic teaching aids.

## M44–M46 · 24 December 2026

Admins post a family-specific bus stage and current fee balance. Families can refresh and see the update timestamp and due status. No GPS feed, transactions or external alerts. Attendance and due-homework prompts support English, Hindi, Telugu and Kannada. Free-form translation is outside scope. The test checks a Telugu response and another school and family.

## M47–M49 · 24 December 2026

Teachers can generate a timed lesson outline from a learning goal and copy it to the review form. The template never publishes directly. The administrator overview separates seven-day circular opening and acknowledgement counts from all-time homework submissions, today's attendance and upcoming appointments. Counts refer to linked student profiles and families. Test the approval path and overview with the PostgreSQL Chromium job.

## M50 · Android rehearsal

The Android WebView client loads only the fictional pilot origin. The Android workflow builds a test APK, checks its debug signature and lints the app. The release bundle has no store signature. See android/README.md for device acceptance and remaining limitations. No Play Store submission.

Final local Python regression including PostgreSQL and Chromium at both viewport sizes passed 269 tests. The 13 tests requiring Chroma were skipped locally and run in the separate vector workflow. The repository action allowlist excludes artifact uploads. Android CI checks the debug signature and bundle integrity on the runner without publishing binaries.
