# NUTURA – Build Handover (Capstone I demo slice)

Use this file as the starting brief for building the NUTURA codebase, whether a team member or a coding assistant is doing the work. It summarises the decisions already made in the report and the team design playbook. When this file and the report disagree, the report wins. Note the difference here rather than guessing.

Demo date: **Monday 28 December 2026**
Lecturer's requirement: some functional modules to show. They don't have to be complete, but must work end to end.

---

## 1. What NUTURA is (one paragraph)

NUTURA is a mobile app for family caregivers of people with dementia in the Klang Valley.
- **Module A (resource matching):** the caregiver answers short onboarding questions by voice or tap, in English or Bahasa Melayu. A rule-based and weighted engine then recommends dementia-care services from a curated directory, each with a score out of 100 and plain-language reasons.
- **Module B (home safety, optional):** the caregiver photographs rooms, a vision model flags *possible* hazards, and the caregiver confirms or dismisses them. Confirmed concerns can only *boost* relevant services in Module A, never remove or lower one.

The app is decision support only. It gives no diagnosis, no guaranteed eligibility and no "your home is safe".

---

## 2. Demo scope

### Must work (Module A, end to end)
1. Sign in with an email one-time code (Supabase Auth), then the general consent screen.
2. Onboarding, using the Part A / Part B question set in Section 6:
   - every question can be answered by tap;
   - voice on at least a few questions, in English;
   - read-back ("Is this right?") before saving a spoken answer;
   - two failed tries switch the question to tap.
3. Check your answers, then **Save and see services**. This saves a profile version and runs the engine automatically.
4. The For you screen:
   - **Matches** and **To check** tabs;
   - each card shows the service name, type, approximate distance, score /100, two short reasons and "Details checked [date]";
   - a "Why this suggestion" panel.
5. A service detail page with Call and WhatsApp buttons (deep links).
6. A seed directory of 20–30 Klang Valley services, loaded by SQL or CSV. Mark demo data as demo data.

### Nice to show (Module B, minimal)
- Upload 2–3 photos of one room.
- Run pretrained YOLO (COCO weights, no fine-tuning) on the CPU, plus 1–2 rules. For example: toilet detected and no grab bar detected gives a possible NO_GRAB_BAR concern.
- The caregiver confirms the concern. The results are marked out of date, then Refresh shows a home-modification or rehab service boosted, with the reason "Suggested because of your home check".
- It can run synchronously for the demo. The queue and worker can come later.

### Out of the demo (say "planned for Capstone II")
- 3D reconstruction
- Whisper speech fallback
- Curator console UI (seed by SQL or CSV instead)
- Map view
- Comparison
- Offline mode
- Bahasa Melayu voice (the BM interface text is fine if time allows)
- Feedback
- Data export and delete
- Room history and 30-day staleness

---

## 3. Tech stack (agreed in the playbook)

| Layer | Choice |
|---|---|
| Mobile app | React Native + Expo, TypeScript |
| Curator console (later) | React + Vite |
| API | FastAPI (Python 3.11+), a modular monolith. The recommendation engine is an internal library inside it |
| Data | Supabase: PostgreSQL + PostGIS, Auth (email OTP), Storage (private buckets), row-level security |
| Jobs (later) | Supabase Queues + a separate Python CV worker. The Redis + RQ alternative is not used unless Queues fails |
| Vision | OpenCV, Ultralytics YOLO (COCO-pretrained for the demo) |
| Voice | On-device speech recognition (e.g. `expo-speech-recognition`); `expo-speech` for read-aloud |
| Localisation | i18next, EN + BM |
| Tests | pytest (API, engine), Jest + React Native Testing Library (app) |
| CI | GitHub Actions: lint, typecheck, tests |
| Hosting (later) | Render or Railway for the API. Expo Go or a dev build for the demo |

---

## 4. Repository structure (monorepo)

```
nutura/
  README.md
  HANDOVER.md                 # this file
  .github/workflows/ci.yml
  contracts/
    openapi.yaml              # generated from FastAPI, committed
    codes/                    # single source of truth for codes
      categories.json
      options.json            # onboarding question + option codes
      reasons.json            # reason codes + EN/BM templates
      concerns.json           # concern codes + category mapping + advice
  api/
    pyproject.toml
    app/
      main.py
      core/                   # config, auth (JWT verify), errors
      modules/
        profile/              # routers, services, repositories, schemas
        directory/
        recommendations/
        home/                 # Module B demo endpoints
      domain/
        engine/               # filters.py scoring.py boost.py reasons.py relax.py
        mapper/               # voice transcript → option code
    tests/
      engine/                 # rule + scoring + worked-example tests
  db/
    migrations/               # SQL, numbered
    seed/
      services.csv            # made-up demo services -> seed.sql
      services_real.csv       # real services -> seed_real.sql
      seed_base.sql           # postcodes and ranking config
  app/                        # Expo app
    app.json
    src/
      api/                    # typed client (generated types)
      i18n/en.json, ms.json
      screens/                # SignIn, Consent, BeforeQuestions, Question, Review,
                              # ForYou, ServiceDetail, SafetyCheck
      components/             # QuestionCard, OptionList, VoiceButton, ReadBack,
                              # ServiceCard, ScoreBadge, ReasonList, ProvenanceTag
      state/                  # onboarding draft store
  worker/                     # Module B (demo: called synchronously by the API)
    detect.py rules.py
  recheck/                    # finds services and rechecks the real ones
  scripts/                    # generates seeds and the contract, checks a database
```

Rules:
- Codes (categories, options, reasons, concerns) are defined **once** in `contracts/codes`, and both the app and the API read them.
- The engine has **no database access** and is a pure function.
- Never commit secrets. `.env.example` lists the variables.

---

## 5. Contracts (freeze these on day 1)

### 5.1 Matching profile (what onboarding produces)
```json
{
  "schema_version": "1.0",
  "area": { "postcode": "47301" },
  "distance_limit_km": 10,
  "can_escort": "SOMETIMES",
  "caregiver_break": "YES",
  "categories_sought": ["DAY_CARE"],
  "budget_band": "RM500_1500",
  "schedule_slots": ["WEEKDAY_DAY"],
  "age_band": "A75_PLUS",
  "mobility": "NEEDS_HELP_OR_AID",
  "recent_fall": "YES",
  "wandering": "SOMETIMES",
  "supervision_need": "SHORT_TIME",
  "personal_care": "SOME",
  "nursing_need": "NO",
  "languages": ["MANDARIN", "HOKKIEN"],
  "diagnosis_status": "YES",
  "referral_status": "HAS_LETTER",
  "stage": "NOT_SURE",
  "citizenship": "MALAYSIAN",
  "oku_status": "NO",
  "income_band": "M40",
  "input_modes": { "distance_limit_km": "VOICE" }
}
```
"Not sure" is stored as `NOT_SURE` and "Prefer not to say" as `NOT_DISCLOSED`. Never use `null` for these.

### 5.2 Recommendation request and response
```
POST /v1/recommendations
{ "profile_version_id": "uuid", "approved_categories": ["DAY_CARE","RESPITE","REHAB"] }

201
{ "run_id": "uuid", "status": "current", "config_version": 1, "algorithm_version": "0.1.0",
  "confirmed":   [ { "service_id": "uuid", "rank": 1, "display_score": 86, "base_score": 0.864,
                     "boost": 0.0, "distance_km": 4.2,
                     "reasons": [ {"code":"MATCHED_CATEGORY","params":{"category":"DAY_CARE"}} ] } ],
  "unconfirmed": [ ... same shape ... ],
  "suggested_categories": [ {"code":"EQUIPMENT_HOME_MOD","because":"HOME_CONCERN"} ],
  "relaxation_options": [] }
```

### 5.3 Demo endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | /v1/health | health check |
| GET | /v1/onboarding/schema | question set with EN/BM labels |
| POST | /v1/voice/interpret | `{question_id, transcript, language}` → `{option_codes, confidence, alternatives}` |
| POST | /v1/profile/versions | validate and save the profile; returns `profile_version_id` |
| POST | /v1/recommendations | create a run (5.2) |
| GET | /v1/recommendations/current | latest run + whether it is outdated |
| GET | /v1/services/{id} | service detail with provenance and unknown values |
| POST | /v1/assessments | (Module B) upload photos for a room, returns possible concerns |
| PATCH | /v1/concerns/{id} | `{action: confirm\|dismiss}`; marks the current run outdated |

Errors always use this envelope:
`{ "error": { "code": "VALIDATION_FAILED", "message": "...", "fields": [ {"field":"postcode","code":"POSTCODE_NOT_IN_AREA"} ] } }`

---

## 6. Onboarding question set (Part A → Part B)

"Required" means the question must be answered before Next. "Not sure" or "Prefer not to say" counts as an answer.

**Part A: about you and the help you need**

| ID | Question | Option codes | Notes |
|---|---|---|---|
| A1 | What kind of help are you looking for? (multi) | MEMORY_CLINIC, HOME_CARE, DAY_CARE, RESPITE, NURSING_HOME, REHAB, NGO_SUPPORT, PATIENT_TRANSPORT, EQUIPMENT_HOME_MOD, SUGGEST | no "not sure" (use SUGGEST) |
| A2 | Do you need a break or support for yourself? | YES, LATER, NO | |
| A3 | How far can you travel for care? | KM_5, KM_10, KM_20, ANY | no "not sure" |
| A4 | Can you take them to appointments yourself? | YES, SOMETIMES, NO | can drop if onboarding runs long |
| A5 | What is your monthly budget for care? | FREE_ONLY, U500, RM500_1500, RM1500_3000, O3000, NOT_SURE | monthly bands only |
| A6 | When do you need help? (multi) | WEEKDAY_DAY, EVENING, WEEKEND, OVERNIGHT, H24, FLEXIBLE | skip if A1 is only MEMORY_CLINIC and/or EQUIPMENT_HOME_MOD |

**Part B: about the person you care for**

| ID | Question | Option codes | Notes |
|---|---|---|---|
| B1 | Where do they live? | postcode or area | must be a Klang Valley postcode |
| B2 | How old are they? | U60, A60_64, A65_74, A75_PLUS, NOT_DISCLOSED | |
| B3 | How do they get around? | WALKS_ALONE, NEEDS_HELP_OR_AID, WHEELCHAIR, MOSTLY_BED, NOT_SURE | |
| B4 | Have they fallen in the last 6 months? | YES, NO, NOT_SURE | |
| B5 | Do they wander or get lost? | NEVER, SOMETIMES, OFTEN, NOT_SURE | |
| B6 | Can they be left alone safely? | FEW_HOURS, SHORT_TIME, NOT_AT_ALL, NOT_SURE | |
| B7 | Help with bathing, dressing or the toilet? | NONE, SOME, FULL, NOT_SURE | |
| B8 | Nursing care (tube feeding, wounds, injections)? | YES, NO, NOT_SURE | |
| B9 | Which languages are they most comfortable with? (multi) | MALAY, ENGLISH, MANDARIN, TAMIL, CANTONESE, HOKKIEN, ANY | |
| B10 | Has a doctor said they have dementia? | YES, AWAITING, WORRIED, NOT_SURE | |
| B11 | Do you have a referral letter? | HAS_LETTER, NO_LETTER, NOT_SURE | only if B10 = YES or AWAITING |
| B12 | What stage did the doctor say? | EARLY, MIDDLE, LATE, NOT_SURE, (skip) | optional; only if B10 = YES |
| B13 | Is the person a Malaysian citizen? | MALAYSIAN, PR, OTHER, NOT_SURE, NOT_DISCLOSED | |
| B14 | Do they have an OKU card? | YES, APPLYING, NO, NOT_SURE, NOT_DISCLOSED | |
| B15 | Which income group is their household in? | B40, M40, T20, NOT_SURE, NOT_DISCLOSED | ringgit ranges still to be confirmed with the client |

After Part B:
1. If A1 = SUGGEST, show the "These types may help" screen. The caregiver approves suggestions here.
2. Check your answers.
3. Save and see services.

Suggestions (shown for approval, never applied silently):

| Answer | Suggested types |
|---|---|
| Fall (B4 = YES) | REHAB, EQUIPMENT_HOME_MOD |
| Wanders (B5 = SOMETIMES or OFTEN) | DAY_CARE, RESPITE, NGO_SUPPORT |
| Mobility needs help, wheelchair or mostly in bed (B3) | REHAB, EQUIPMENT_HOME_MOD, plus PATIENT_TRANSPORT if A4 ≠ YES |
| Can't be left alone for long (B6 = SHORT_TIME or NOT_AT_ALL) | DAY_CARE, HOME_CARE, RESPITE |
| Needs personal care (B7 = SOME or FULL) | HOME_CARE |
| Nursing care (B8 = YES) | HOME_CARE, NURSING_HOME |
| Needs a break (A2 = YES) | RESPITE, NGO_SUPPORT |
| Worried, not diagnosed (B10 = WORRIED) | MEMORY_CLINIC |

---

## 7. Voice rules (onboarding)

- **Recognition:** on-device only for the demo. English (`en-MY` or `en-US`).
- **Timing:**
  - stop listening if there is no speech within 8 s;
  - stop 2–2.5 s after speech ends;
  - 10 s maximum overall;
  - the "I have finished" button stops immediately.
- **Answer mapper (server, `/v1/voice/interpret`):**
  1. normalise the transcript (lower case, remove fillers);
  2. check for global commands ("not sure", "repeat", "back");
  3. parse numbers ("ten km" → KM_10);
  4. match each option against its phrase list;
  5. fuzzy match;
  6. decide on confidence:
     - ≥ 0.85: read back;
     - 0.60–0.85: ask "Did you mean A or B?";
     - < 0.60: the attempt fails.
- **What counts as a failed attempt:**
  - no speech;
  - a recogniser error;
  - confidence below 0.60;
  - the user says **No** at read-back.
  - Two failed attempts on a question switch it to tap only for that question. Voice is offered again on the next question.
- **Not failed attempts:**
  - mic permission denied: hide the voice button and show one line about Settings;
  - speech service unavailable: show "Please tap your answer";
  - the user tapping "Tap an answer instead".
- **Privacy:** no audio is ever stored. Only option codes, input mode and confidence are saved.

---

## 8. Recommendation engine spec

Pipeline:
1. pre-filter (DB);
2. mandatory filters with outcomes PASS / FAIL / UNKNOWN / NOT_APPLIED;
3. group;
4. weighted score;
5. home boost;
6. rank;
7. reasons.

**Grouping rule:**
- any FAIL means the service is excluded and never shown;
- otherwise, any UNKNOWN puts it in **To check** (unconfirmed);
- otherwise it goes in **Matches** (confirmed).

A caregiver answer of NOT_SURE or NOT_DISCLOSED means the criterion is NOT_APPLIED. This adds an `ASK_x` reason and never excludes the service.

**Mandatory criteria**

| ID | Rule | Never relaxed? |
|---|---|---|
| MC-01 | Service is active, verified and not stale (verified within 6 months), and has a description and a phone, WhatsApp or website | yes |
| MC-02 | Category is in the approved set | relax only with permission |
| MC-03 | Within the distance limit (straight line from the postcode centroid), or a home service covering the area | relax only with permission |
| MC-04 | Eligibility rules (age, citizenship, income, OKU, diagnosis or referral) | yes |
| MC-05 | Wheelchair or mostly in bed: the venue is step-free, or the service is home-based or provides transport | yes |
| MC-06 | Nursing need means nursing care is provided; wanders OFTEN means secure dementia care (residential or day services) | yes |
| MC-07 | Budget FREE_ONLY means the service is free or subsidised | — |

Dementia stage is **never** a filter. It only adjusts need fit.

**Weighted score.** Each criterion score is 0–1. Normalise over the criteria that apply to the service:
`S = Σ w_i·s_i / Σ w_i`

| ID | Criterion | Weight | Score |
|---|---|---|---|
| WC-01 | Need fit | 0.30 | 0.7 × category coverage (sought = 1, approved suggestion = 0.5) + 0.3 × capability fit (yes 1 / unknown 0.5 / no 0) |
| WC-02 | Proximity | 0.20 | 1 − d/limit (50 km if ANY); 1 for a home service covering the area, or one with transport when A4 ≠ YES |
| WC-03 | Affordability | 0.20 | free = 1; monthly fee within the band = 1; one band over = 0.4; higher = 0; unknown or non-monthly unit = 0.5; +0.1 for B40 when subsidy accepted |
| WC-04 | Language | 0.15 | any match = 1; unknown = 0.5; none = 0 |
| WC-05 | Schedule | 0.10 | share of requested slots covered; unknown = 0.5; not applied to clinics and equipment |
| WC-06 | Verification recency | 0.05 | ≤ 2 months = 1; ≤ 4 months = 0.7; ≤ 6 months = 0.4 |

Weights are stored in a `ranking_config` table with a version number, not hard-coded. They are pending client sign-off.

**Home boost:**
`B = min(0.16, 0.08 × m)`, where `m` is the number of distinct confirmed concern codes in fresh rooms whose mapped categories include the service's category, *and* that category is approved.

- The boost can only add, never subtract.
- Ranking key: `S + B`. Tie-breaks: higher S, then shorter distance, then more recently verified, then service ID.
- `display_score = round(100 × min(1, S + B))`. The reason states the boost points.

**Worked example (use as a test).** The example profile is the one in 5.1. Approved categories are DAY_CARE (1), RESPITE (0.5) and REHAB (0.5). The caregiver has confirmed a TRIP_RUG concern.

| Service | Expected result |
|---|---|
| A: day care + respite, 4.2 km, RM900/month, Mandarin | S 0.864 → display 86, rank 1 |
| D: rehab, 6.0 km, RM120/session, Mandarin, referral required | S 0.578 + B 0.08 → display 66, rank 2 |
| B: day care, 7.8 km, RM60/day, Mandarin | S 0.609 → display 61, rank 3 |
| C: income rule B40 only | excluded |
| F: nursing home (category not approved) | excluded |
| E: day care, citizenship rule undetermined | To check, display 49 |

**Reason codes** (templates live in `contracts/codes/reasons.json`, EN + BM):
- MATCHED_CATEGORY, MATCHED_DISTANCE, MATCHED_HOME_BASED, MATCHED_BUDGET, MATCHED_FREE, MATCHED_LANGUAGE, MATCHED_SCHEDULE, MATCHED_DEMENTIA_CARE
- UNMET_BUDGET, UNMET_LANGUAGE, UNMET_SCHEDULE
- UNKNOWN_VERIFICATION, UNKNOWN_ACCESS, UNKNOWN_ELIGIBILITY, UNKNOWN_COST, UNKNOWN_COST_UNIT, UNKNOWN_LANGUAGE
- ASK_INCOME (and the other ASK_ codes)
- HOME_CONCERN (name still to confirm vs ENV_CONCERN)
- RELAXED_DISTANCE, VERIFIED_ON

The panel shows up to 3 matched reasons, all unmet reasons, then unknown and ask reasons under "Please check with the provider".

**No results.** Offer to widen the distance (5 → 10 → 20 → 30 km) or add a related category, but only if that would find something, and only with the caregiver's permission. Always show a verified support contact.

**Hard rule:** the engine never returns a service that fails a known mandatory rule. This is tested.

---

## 9. Database

The tables follow Figures 4.1 to 4.5 in `NUTURA_KiHurn_Figures_updated` (migrations 0001 to 0015), so names in the report and the database match. There are 45 tables. `docs/schema_vs_diagrams.md` explains what was added to the earlier figures, and which other figures show parts that are not built yet. `db/README.md` explains how to set up, update, back up and check the database.

- **Account and profile (4.2):** `caregiver_account`, `consent_record` (`general | home_media`), `profile_draft`, `care_recipient`, `care_profile_version` (one column per answer; never updated except `is_current`), `profile_need`, `profile_service_type`, `profile_language`. `profile_answers(version_id)` turns a version back into the matching profile the API and engine use.
- **Directory and reference (4.4):** `provider`, `service` (`availability draft|active|retired`, `delivery_mode`, costs, `wheelchair_access` ...), `service_language`, `service_schedule`, `eligibility_rule`, `service_coverage_area`, `service_fact`, `postcode_area`, `service_category`, `language`, `need_category_map`, and the curator console's `curator`, `service_verification`, `import_batch`, `import_row_error`, `audit_change`.
- **Recommendations (4.3):** `ranking_config_version`, `recommendation_run`, `recommendation_item` (`service_snapshot`, `score`, `home_boost`), `item_reason`, `reason_code`, `run_concern`, `shortlist_item`, `feedback`.
- **Home (4.5):** `home_profile`, `room`, `assessment`, `media_upload`, `derived_media`, `detection`, `concern`, `concern_event`, `measurement`, `fix`, `hazard_class`, `hazard_rule`, `hazard_category_map`.

The repositories in `api/app/modules/*/repository.py` give columns the API's names where the two differ (for example `availability as status`), so that move did not change the API contract, the app or the engine. Migration 0014 does: `subsidy_accepted` is now yes, no or unknown everywhere.

Row-level security is on for **every** table:
- caregivers access only their own rows: `account_id = auth.uid()`, or through the parent row (a room through its home profile, an item through its run);
- caregivers can read services only where `availability='active'` and `verification_status='verified'`, plus drafts from an official register, which the app lists apart as places to call (0016);
- saved answers, results and consents cannot be rewritten (migration 0013);
- the curator tables and `service_fact` have no access from the app until the curator role exists;
- the API queries as the caller, so RLS applies.

**Real services.** `services_real.csv` holds 20 real services. 15 are verified, checked against public pages on 24 December 2026, and 5 are on hold and hidden. `seed_real.sql` loads them into Supabase.

**Demo directory** (`services.csv`, 24 made-up services for tests and memory mode). 20–30 services across at least day care, respite, home care, rehab, memory clinic, NGO support and equipment/home modification. Include:
- some unknown values (to exercise "To check");
- one B40-only service (to show exclusion);
- one per-day fee (to show the non-monthly unit);
- services in Petaling Jaya, Subang, Shah Alam, KL and Cheras, with real postcode centroids.

Set `is_demo = true` on any made-up record.

---

## 10. Module B demo slice

1. The app asks for **home-photo consent** (separate from general consent), then the room type, then 2–3 photos.
2. The app does a quick blur and brightness check, then uploads to a private Storage bucket via signed URL.
3. `POST /v1/assessments` runs synchronously for the demo, using the functions the real worker will later use:
   - YOLO with COCO weights;
   - rules (demo): toilet detected and no grab bar detected means a possible `NO_GRAB_BAR` concern (stairs and handrail are not in COCO, so stub that rule or use a manual report);
   - a manual report from a fixed list ("bathroom, no grab bar"), which starts as confirmed.
4. Show the result with the disclaimer, always visible:
   > "These are possible concerns found in your photos. This is not a professional home inspection and does not mean your home is safe."
5. Confirm or dismiss. On confirm:
   - the room becomes fresh;
   - the current run is marked outdated;
   - For you shows the "Refresh" banner.
6. Refresh builds a new run. NO_GRAB_BAR maps to EQUIPMENT_HOME_MOD and REHAB: if approved, those services are boosted; if not, they are suggested for approval.

Concern → category map:

| Concern | Categories |
|---|---|
| TRIP_RUG, TRIP_CLUTTER, LEVEL_CHANGE, STAIRS_NO_HANDRAIL, NO_GRAB_BAR | EQUIPMENT_HOME_MOD, REHAB |
| TRIP_CABLE, LOW_LIGHT, OBSTRUCTED_PATH | EQUIPMENT_HOME_MOD |

---

## 11. App screens for the demo (names match the Figma prototype)

| Group | Screens |
|---|---|
| Sign in | Sign in → Enter code → Your permission (general consent) |
| Onboarding | Before the questions → Question (with states: idle / listening / is this right? / first failure / tap fallback) → These types may help → Check your answers |
| Results | For you: Finding services → Matches / To check (list), outdated banner, no match |
| Service | Service detail (why this suggestion, details checked on, unknowns to ask, Call / WhatsApp) |
| Module B | Safety check: consent → room → photos → result → confirm |

Bottom tabs: **Home · For you · Discover · Saved · Safety**. Discover and Saved can be placeholders for the demo.

Design rules:
- body text 18 pt;
- touch targets at least 48 × 48;
- colour is never the only signal;
- the score is shown as "86 /100 match", never as %;
- every result shows "Details checked [date]".

---

## 12. Build order

1. **Day 1:**
   - repo, CI and `.env.example`;
   - freeze the contracts in Section 5 and `contracts/codes`.
2. Supabase:
   - migrations and RLS;
   - the postcode centroid table;
   - seed services.
3. The engine as a pure library, plus pytest:
   - the rule test for each MC;
   - the worked-example test in Section 8.
4. API:
   - `/onboarding/schema`, `/profile/versions`, `/recommendations`, `/services/{id}`;
   - auth (verify the Supabase JWT).
5. App:
   - sign in, consent, onboarding by tap, review, save, For you, detail.
6. Voice on the question screen, plus `/voice/interpret`.
7. Module B demo slice.
8. Demo script and a demo account, with a fixed test profile that gives a good mix of Matches, To check and an exclusion.

---

## 13. Who does what (from the report's team split)

| Member | Demo work |
|---|---|
| Mok Tien Yuen (Thomas) | Expo screens: onboarding, voice states, For you, detail; i18n |
| Muhammad Yusri | Engine library and tests; answer mapper |
| Wong Ki Hurn | Supabase schema, RLS, seed data; FastAPI endpoints for profile, services, recommendations |
| Lee Wei Yi | Contracts, API client and typing, CI, wiring app to API, demo script and test plan |
| Tan Ming Reo | Module B slice (consent, upload, YOLO + rules, confirm → outdated → refresh); Product Owner: backlog and demo flow |

---

## 14. Demo acceptance checklist

- [ ] New user can sign in by email code and give consent.
- [ ] Onboarding can be finished entirely by tap. At least 3 questions work by voice, with read-back and the two-tries fallback.
- [ ] Closing the app mid-onboarding and reopening keeps the answers.
- [ ] Save and see services shows Matches and To check with scores and reasons.
- [ ] The B40-only service never appears for an M40 profile (shown in a test).
- [ ] An unknown wheelchair-access service appears under To check with "Wheelchair access not confirmed".
- [ ] The service detail shows "Details checked [date]", and the Call and WhatsApp buttons open the phone apps.
- [ ] (Module B) Confirming a concern marks the results out of date. Refresh boosts a related service with the HOME_CONCERN reason. No other score goes down.
- [ ] The engine tests pass in CI.

---

## 15. Open decisions (do not block the build; use the default)

| Decision | Default for now |
|---|---|
| Ranking weights and boost size | As in Section 8, pending client sign-off |
| Reason code name | HOME_CONCERN vs ENV_CONCERN; default HOME_CONCERN |
| B40 / M40 / T20 ringgit ranges | Leave labels without numbers until the client confirms |
| Questions to drop if onboarding exceeds 5 minutes | A4, then A2, then B12 |
| Supabase Queues vs Redis + RQ | Not needed for the demo |
| Ultralytics YOLO licence (AGPL-3.0) | Fine for the academic prototype; review before any distribution |
