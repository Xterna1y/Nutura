# Who does what next

The tap flow already works from sign in to results, so each person can start without waiting for the others.
Search the code for `TODO(` to find the marked places.

| Member | Start in | Next tasks |
|---|---|---|
| Thomas (Mok Tien Yuen) | `app/src/screens`, `components`, `i18n` | Colours, voice and read aloud are built. Make a development build and try both on real phones. Have the BM text checked by a fluent speaker (list in `DECISIONS.md`). |
| Yusri | `api/app/domain` | Check the engine against the report, starting with questions 1 to 5 and 9 in `DECISIONS.md`. Add Bahasa Melayu phrases for the voice mapper in `contracts/codes/options.json`. Voice stays hidden in BM until then. |
| Ki Hurn | `db` (start with `db/README.md`), `api/app/modules` | Approve more of the 163 draft services. Check the 15 verified services again before 24 June 2027. |
| Wei Yi | `contracts`, `.github/workflows/ci.yml`, `app/src/api` | Protect `main` on GitHub and confirm CI passes. Confirm question 10 in `DECISIONS.md`. Write the demo script and test plan. Choose the demo account. |
| Reo | `worker`, `api/app/modules/home`, `app/src/screens/SafetyCheck.tsx`, `docs/BACKLOG.md` | Try `python -m worker.try_photos` on real photos and adjust the limits in `worker/quality.py`. Check the 4 new hazard codes. Build the upload-first flow with Ki Hurn (BACKLOG B-1). Keep the backlog. |

What each owner still has to change for the realignment of 21 December is in the last section of [DECISIONS.md](DECISIONS.md).

## Demo checklist (handover section 14)

| Item | State |
|---|---|
| Sign in by email code and give consent | Works in developer mode. Try a real email code with the Supabase project (README, "Connect Supabase") |
| Finish onboarding by tap | Works |
| At least 3 questions by voice, with read-back and fallback | Built, in English. Tested with a simulated microphone only. Needs a development build and a real phone, because Expo Go hides voice |
| Answers survive closing the app | Works in the browser. Check on a phone |
| Matches and To check, with scores and reasons | Works |
| Service for incomes of RM5,000 or less never shown to a higher-income profile | Tested with the demo services. No real service has this rule |
| Unknown wheelchair access goes to To check | Tested |
| Details checked date, Call and WhatsApp | Built. Check the buttons on a phone |
| Confirming a concern marks results outdated, and Refresh boosts | Tested, using sample detections |
| Engine tests pass in CI | CI runs them on every pull request. Check the latest run on GitHub |

A good demo profile is `contracts/fixtures/example_profile.json`. With the demo services it gives Matches, one To check service and the income exclusion (RM5,000 or less only). With the real services the results differ, so try them before the demo. To show the boost, approve Rehabilitation or Equipment before confirming the concern.
