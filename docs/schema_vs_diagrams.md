# Database vs the aligned figures

After migrations 0007 to 0014, the tables follow Figures 4.1 to 4.5 in `NUTURA_KiHurn_Figures_aligned.drawio`: every table, column name, type and allowed value. This page lists the few places where the database still differs. For each one, either the figure needs a change or a teammate needs to decide.

## The figures should add these

| Where | What the database has | Why |
|---|---|---|
| 4.1, 4.4 | `service_schedule (service_id, slot_code)` | The schedule score matches these slots against the caregiver's times. `opening_hours` is for display |
| 4.1, 4.4 | `service_coverage_area (service_id, area_code)` | The distance rule uses it for services that come to the home. `coverage_radius_km` sits next to it until Yusri picks one |
| 4.1, 4.4 | `service_fact` | Where each draft's facts came from, with a quote. The app cannot read it |
| 4.4 service | `also_provides`, `area_name`, `transport`, `nursing_care`, `dementia_trained`, `secure_environment`, `personal_care`, `stages_served`, `subsidy_accepted`, `source_type`, `source_url`, `is_demo` | The engine scores them, or the drafts and seed files need them. `subsidy_accepted` is yes, no or unknown since 0014 |
| 4.4 service | `availability` also allows `draft` | 163 places found in registers wait as drafts. Figure 4.8 needs a Draft state before Unverified |
| 4.4 service | `photos` | Addresses of hand-picked pictures on the provider's own website. The app shows them with a credit |
| 4.4 provider | `whatsapp`, `social_links` | Contact details and links shown in the app |
| 4.4 postcode_area | `area_code` | Coverage areas are matched by it |
| 4.4 eligibility_rule | `value` is jsonb. `operator` can be `unknown` | A rule lists several values (B40, M40). `data_status` is worked out from `operator` |
| 4.2 care_profile_version | `is_current`, `schema_version`, `budget_band`, `any_language`, `input_modes` | `budget_band` keeps the exact answer, because "over RM3,000" and "not sure" have no top. `any_language` keeps "Any language", which is not a language. `input_modes` records voice or tap |
| 4.2 consent_record | `status` | Worked out from `withdrawn_at`, so the two cannot disagree |
| 4.3 recommendation_run | `suggested_categories` | The suggested service types shown with a result |
| 4.3 recommendation_item | `distance_km` | The distance the caregiver saw. `score_breakdown` also keeps the base score and the 0 to 100 score as shown |
| 4.3 item_reason | `position` | Reasons are shown in order |
| 4.5 room | one room per type per home | The API looks rooms up by type. `label` is there for when two bedrooms are needed |
| 4.5 detection | `assessment_id` | Its access rule checks it |
| 4.5 | `assessment.model_version`, `assessment.finished_at`, `media_upload.quality_status` and similar | Same as the figure, but optional where the worker fills them later |

## Values that are codes

Codes are the ones in `contracts/codes`: `MALAY` and `CANTONESE`, not `ms` and `yue`, and `DAY_CARE` for categories. Figure 4.2's examples should use these.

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
