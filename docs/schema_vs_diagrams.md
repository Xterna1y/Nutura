# Database and the figures

Since 25 December 2026, Figures 4.1 to 4.5 and 4.8 in `NUTURA_KiHurn_Figures_updated.drawio` match the live database (migrations 0001 to 0015): all 45 tables, every column and type. The older `NUTURA_KiHurn_Figures_aligned.drawio` does not show the additions below, so do not use its pictures of these six figures.

When a migration changes a table or column, update the figure too.

## What the updated figures added, and why the database needs it

| Figure | What was added | Why |
|---|---|---|
| 4.1, 4.4 | `service_schedule (service_id, slot_code)` | The schedule score matches these slots against the caregiver's times. `opening_hours` is for display |
| 4.1, 4.4 | `service_coverage_area (service_id, area_code)` | The distance rule uses it for services that come to the home. `coverage_radius_km` sits next to it until Yusri picks one |
| 4.1, 4.4 | `service_fact` | Where each draft's facts came from, with a quote. The app cannot read it |
| 4.4 service | `also_provides`, `area_name`, `transport`, `nursing_care`, `dementia_trained`, `secure_environment`, `personal_care`, `stages_served`, `subsidy_accepted`, `source_type`, `source_url`, `is_demo` | The engine scores them, or the drafts and seed files need them. `subsidy_accepted` is yes, no or unknown since 0014 |
| 4.4 service | `availability` also allows `draft` | 163 places found in registers wait as drafts. Figure 4.8 now has a Draft state: approving a draft makes it Verified, and rejecting it makes it Retired. Since 0016 the app also lists drafts from an official register as places to call, not verified, so the figure's "hidden from caregivers" needs changing |
| 4.4 service | `photos` | Addresses of hand-picked pictures on the provider's own website. The app shows them with a credit |
| 4.4 provider | `whatsapp`, `social_links` | Contact details and links shown in the app |
| 4.4 postcode_area | `area_code` | Coverage areas are matched by it |
| 4.4 eligibility_rule | `value` is jsonb. `operator` can be `unknown` | A rule lists several values (B40, M40). `data_status` is worked out from `operator` |
| 4.2 care_profile_version | `is_current`, `schema_version`, `budget_band`, `any_language`, `input_modes` | `budget_band` keeps the exact answer, because "over RM3,000" and "not sure" have no top. `any_language` keeps "Any language", which is not a language. `input_modes` records voice or tap |
| 4.3 recommendation_run | `suggested_categories` | The suggested service types shown with a result |
| 4.3 recommendation_item | `distance_km` | The distance the caregiver saw. `score_breakdown` also keeps the base score and the 0 to 100 score as shown |
| 4.3 item_reason | `position` | Reasons are shown in order |
| 4.5 room | one room per type per home | The API looks rooms up by type. `label` is there for when two bedrooms are needed |
| 4.5 detection | `assessment_id` | Its access rule checks it |

Codes are the ones in `contracts/codes`, such as `MALAY` and `CANTONESE` for languages and `DAY_CARE` for categories.

Two details the figures do not show: `consent_record.status` is worked out from `withdrawn_at`, so the two cannot disagree, and columns that the photo worker fills later, such as `assessment.model_version`, are optional.

## Figures that show more than is built

These six were not changed. They show the full planned system.

| Figure | What is different today |
|---|---|
| 3.1, 3.2 | The curator console, comparison, data export and the photo worker are planned |
| 4.6 | The code uses `/v1`, not `/api/v1`, and has 10 endpoints. `contracts/openapi.yaml` lists them |
| 4.7 | The shortlist it uses as an example has a table but no endpoint |
| 4.9 | The curator import is not built. Services are loaded with `db/seed` and `recheck` |
| 4.10 | The storage buckets, job queue and daily cleanup job are not set up |

## Teammates

- **Contracts:**
  - `reasons.json` says `HOME_CONCERN`, but decision 8 says `BOOST_HOME_CONCERN`.
  - `concerns.json` has the 8 hazards that can be detected. The 4 a caregiver reports still need codes before they can go into `hazard_class`: slippery floor, unsecured exit door, medicines or sharp items in reach, cooking or fire risk.
- **Reo:**
  - `hazard_rule` is empty, ready for his room rules.
  - `media_upload` now takes an upload before the assessment exists (decision 1).
  - The storage buckets, the `assessment_jobs` queue and the daily cleanup job (Figure 4.10) are Supabase settings, not tables, and are not set up yet.
- **Yusri:**
  - 0007 to 0013 left the engine unchanged. After 0014 it gets `subsidy_accepted` as yes, no or unknown (question 9 in `DECISIONS.md`).
  - The API gives it the same fields as before, for example `home_based` worked out from `delivery_mode`.
- **API contract and app:**
  - 0007 to 0013 changed nothing here. The repositories rename columns back to the API's names.
  - 0014 makes `subsidy_accepted` yes, no or unknown in the API too, and adds the reason `UNKNOWN_SUBSIDY`.
  - The API still says `home_photo`, and the database says `home_media`.
