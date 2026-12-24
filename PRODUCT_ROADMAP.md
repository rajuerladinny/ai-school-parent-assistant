# School Parent Assistant

## Circular to Action

Staff prepare a circular once. An administrator checks the intended class, extracted text, tasks, dates and translation before release. Parents receive an inbox entry without uploading anything.

| Milestone | Pilot scope | Remaining before release |
|---|---|---|
| M1 | Authenticated upload with a streaming size cap before form parsing, draft editing and stale review protection | Malware scanning and aggregate rate limits |
| M2 | Mixed PDF text and OCR, image dimensions and Linux worker limits, selectable OCR languages | Sandbox parsers, validate non-English packs and review OCR accuracy |
| M3 | Suggested dates, amounts and tasks with optional local model | Evaluate on fictional school examples, per-task dates and confidence checks |
| M4 | Admin review and publication, section membership, checklist, open and acknowledgement totals | Approved roster import and independent consent collection |
| M5 | Download a calendar event with an alarm | Managed reminders, opt-in delivery and cancellation of old reminders |
| M6 | Staff translation and optional draft in one selected language | Native-speaker validation, parent language selection and multilingual notices |
| M7 | Exact duplicate prevention and explicit replacement | Detect likely revisions, show changes and preserve history for staff |
| M8 | PostgreSQL migration 003, dedicated restricted pilot, tenant isolation tests, browser and restore checks | Production privacy approval, deployment and monitoring |

## Eight-feature pilot

| Feature | Working flow at /circulars | Remaining scope |
|---|---|---|
| Circular to Action | Upload or paste, review, publish and acknowledge | Release work listed above |
| Tomorrow’s bag | Combine manually entered timetable, homework and materials per notice and save packed items | Connect official timetable and homework feeds |
| Daily briefing | Today and tomorrow events, pending tasks, overdue work and acknowledgements | Scheduled push delivery |
| Missed school recovery | Select dates to build a dated catch-up plan from published lessons and notices | Attendance feed and classwork integrations |
| Report card analysis | Admin sends subject percentages to a family. Compare terms, show strengths and recommend practice. | Verified student identifiers, correction process and grading policy |
| Multilingual voice | Local recognition, source matching and read-aloud for supported languages with typed fallback | Device testing, speech pack availability and translation review |
| Meeting preparation | Editable questions based on the report, date and private follow-up notes | Teacher appointment integration |
| School communication insights | Admin sees aggregate seven-day escalation topics, delivery and acknowledgement counts and can prepare a FAQ outline | Evaluate topic coverage on fictional multilingual examples |

All eight flows are pilot implementations. The public demo and production gates remain unchanged. Only use fictional records. Parent uploads are outside the official workflow.

## M9 · Family and staff interface

The pilot now includes illustrated family navigation, clearer report and packing progress, and a redesigned staff workspace. The daily briefing combines events and outstanding tasks from the same circular on the same date. Earlier deadlines, separate notices and separate sections remain distinct. Calendar exports and notification delivery are unchanged.

Next milestone · M10 language and device validation. Test Kannada, Telugu and Hindi OCR against reviewed examples, check draft translations and verify speech recognition and typed fallback on a physical phone.

## M10 · Multilingual circulars and voice

The pilot suggests actions from common Kannada, Telugu and Hindi phrases. It withholds model translations with missing target script or mismatched numeric tokens. The family can review the transcript, stop audio, type questions without a microphone and read original notices without a published translation. See PROGRESS.md for the synthetic checks and outstanding device and language review.

Before wider use, review real-world scan quality with fictional low-light and skewed documents, verify live model translations with fluent reviewers and check local speech on Android. Keep staff approval in place.

## M11 · Evening reminders and circular search

The pilot suggests questions from the family's published notices, distinguishes an empty inbox from completed work and displays upcoming events with circular numbers. Each family can choose an evening hour, topics and delivery channels. Tomorrow's dated tasks, events and incomplete packing lists share one reminder per channel. Acknowledgement alone does not clear tasks. A checklist cannot verify payment or formal consent.

Before enabling external delivery, provision verified test contacts, review consent, configure approved providers and test a scheduled run with fictional data. Live delivery, provider receipts and production scheduling remain pending. M12 covers multiple children per parent, including verified student links and separate timelines.

## M12 · Multi-child family dashboard

A school administrator confirms the roster before linking a student name and school code to a family and class. Everyone combines the household's published updates in a daily briefing and dated agenda. Individual views filter homework, exams, packing, catch-up, search, reports and meetings. Child checklists are independent even for the same section. Opening and acknowledging a circular remain shared family actions. A family can exclude individual children from the evening digest.

The pilot supports one school per parent account. Student links are entered manually, with no automated student information system verification. The calendar is an agenda of dates supplied by staff. Standalone homework and exam feeds are outside this version. M13 covers privacy review and release readiness.

## M13 · Release controls

Validation errors no longer echo inputs. Write events record matched route templates, status and server request IDs without payloads. The file scanner uses a local ClamAV socket. The fictional demo has a concurrent access rehearsal. Remaining work includes scanner integration with current signatures, operational alerting and retention, a privacy review, realistic capacity testing and approval before use with school records.

## M14 · Automatic CI and deployment

GitHub checks run on pull requests targeting main and pushes to main. Manual runs remain available. The Render Blueprint targets only the read-only fictional demo. It requests deployment after checks pass and probes /api/ready. Confirm the active service configuration and running commit separately. Real-school production remains closed until the application runtime can use PostgreSQL without test overrides and the remaining release checks are met.

## M15 · Public interactive dashboard

Demo mode opens the shared family UI at / with two fictional roles. Ask AI opens /chat. Admin publication, reports and family actions are simulated in memory, with no storage, file processing or outbound reminders. The authenticated pilot remains isolated. Test the public homepage with python -m scripts.smoke_showcase before release.

## M16–M20 · Dashboard assistant

| Step | Public demo experience | Limits |
|---|---|---|
| M16 | Open the same panel from either dashboard role or /chat. Expand on desktop or use full screen on phones. | The school portal remains accessible separately. History lives in this page only. |
| M17 | Suggestions follow the current view. Profile and role changes clear chat. | Structured answers use fictional records locally. General questions use the existing school policy API. |
| M18 | Review a revision plan, add a meeting question, set a demo reminder time or download a calendar entry. | Users import calendar files themselves. No delivery service is activated. |
| M19 | Guided circular questions in English, Telugu, Kannada, Hindi and Tamil. | Speech depends on browser support. Missing school translations show the original. Free-form multilingual generation is outside this demo. |
| M20 | Show a relevant task, packing item or unacknowledged circular and link to it. | Rules use the selected family, dates and saved progress. Dismissals last until reload. |

## School Pilot Release · fictional rehearsal only

M21 isolates PostgreSQL behind an authenticated service. M22 adds expiring invitation and recovery codes. M23–M25 cover school setup, roster import and class-scoped teaching. M26–M28 connect family actions, school answers and notification previews. M29 checks isolation and recovery. M30 rehearses one fictional school before a separate enrolment decision. The public showcase stays disposable.

### Acceptance and exclusions

See pilot/README.md for the authenticated fictional rehearsal and launch conditions. Real parent invitations, external notification providers, production compliance and the 30-day school trial remain outside this rehearsal.

## Phase 4 · School readiness

| Milestone | Acceptance |
|---|---|
| M31 | Teacher draft, school approval, family checklist and explicit receipt verified on phone and desktop. |
| M32 | Admin configures school identity, logo and class sections. |
| M33 | Admin previews a spreadsheet, creates family accounts and links students atomically. |
| M34 | Teachers record attendance for assigned classes. Families see absences. |
| M35 | Assign homework and accept submissions with review. |
| M36 | Explain weekly subject trends using available assessment evidence. |
| M37 | Offer a study plan parents can adjust. |
| M38 | School-scoped conversations and meeting reservations. |
| M39 | Opt-in delivery, provider checks and retry handling. Keep real sends disabled for rehearsal. |
| M40 | Isolation, data retention, recovery and pilot readiness review. |

## Phase 5 · Learning and school operations

M41 early warnings, M42 practice worksheets, M43 guided tutoring, M44 bus updates,
M45 fees and reminders, M46 English, Hindi, Telugu and Kannada, M47 lesson planning,
M48 parent engagement, M49 management analytics and M50 Android readiness.
Use only synthetic records until a school confirms participation. No paid provider or real outbound messages.

### Pilot boundaries after M50

The test release uses local calculations, lesson templates and guided maths exercises. School staff enter transport status and outstanding balances manually. Confirm a school, agree data and notification policies, validate transport and payment integrations, and complete physical Android testing before a real rollout. See PROGRESS.md for checks and exclusions.
