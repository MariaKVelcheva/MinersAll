# Backlog

Decisions and to-dos collected while building, so nothing gets lost between sessions.
To-do sections use `- [ ]`: tick them (`- [x]`) or delete them when done.
Decisions and science records use plain `- ` lines.

## Front end

Front-end pass done (December 2026): periodic table layout, readings details, reasons for missing targets and limits, phone layout. Science gems pass done (December 2026). Display rules are under "Decisions taken".

## Logic and data

- [x] Fonts served from the app instead of Google Fonts (December 2026).
- [ ] A "download my data" button, and a rule for accounts left unused for a long time.
- [x] Vitamin E: checked in the CIQUAL 2025 documentation (alpha-tocopherol, or unspecified forms for some foods; `DATA_NOTES`).
- [x] Supplements step: form-specific and added-only limits (magnesium, niacin, folic acid).
- [ ] Niacin UL in pregnancy: SCF found the data inadequate; adult rows are applied for now.
- [ ] Conditions have no history: a past day uses today's pregnancy or breastfeeding status. Fixing it needs dated conditions (start and end dates), not just the current set.
- [ ] Optional: niacin estimate from protein as a second, clearly labelled reading (tryptophan ≈ 1% of protein is a textbook estimate, not an official value).
- [ ] Biotin: CIQUAL has no biotin column, so it is not seeded. EFSA AIs are ready if a sourced dataset turns up: 35 µg (15–17), 40 µg (adults, pregnancy), 45 µg (lactation).
- [ ] Pregnancy: optional trimester or due date, so the energy increment can follow EFSA's values per trimester (deferred).

## Roadmap additions

- [x] Macronutrients and energy (December 2026). Decisions under "Decisions taken".
- [ ] Macronutrients, later: check the macro tiles' position once deployed; saturated fat if ever wanted (EFSA: as low as possible, so a "no target" tile like sugars).
- [x] Supplements: forms, products, logging, summary, per-form limits (December 2026).
- [ ] Later: Compl'Alim import (products sold in France), DSLD import (US products, IU conversion for vitamins A, D and E), photo pre-fill of the product form.
- [x] Supplement pairs that compete or help (December 2026, `journal/interactions.py`).
- [x] Vitamins grouped as water- and fat-soluble (December 2026).
- [x] Science gems pass and the "About the numbers" page (December 2026).
- [ ] Folate: EFSA (2022) proposes a DFE factor of 2 for methylfolate at 400 µg/day and above; the app uses 1.7 throughout, so high-dose methylfolate is slightly under-counted toward the target.
- [ ] Glycemic index warnings (`show_high_gi_warnings`): CIQUAL has no GI column, so this needs a separate, sourced GI dataset mapped to CIQUAL foods. Sugars can't stand in for GI. EFSA (2010) found the evidence on GI inconclusive: the science note must say so.
- [x] README (rewritten December 2026, including supplements).
- [ ] French translation (every user-facing text is already wrapped in `_()` or `{% translate %}`).
- [x] Deployment: Render (web) and Neon (database), live since December 2026.

## Decisions taken (for the README later)

- Demo accounts (`journal/demo.py`): one temporary account per visitor, no password, 24 hours, 200 at most. No scheduled jobs on free Render, so starting a demo deletes the old ones first.
- Consent to store health data is dated (`HealthUser.health_data_consent_at`), asked once in the profile form. Withdrawing it means deleting the account.

### Data

- Vitamin E import: CIQUAL 2025 has two columns that never overlap. Alpha-tocopherol is read first, "Vitamin E" (unspecified forms) only when it is empty (`FALLBACK_COLUMNS`). Until 28 December 2026 only the second was read, so 1,734 foods had no vitamin E.
- Pregnancy and breastfeeding rows start at 18: EFSA lists them next to the adult values. Pregnant or breastfeeding teenagers get the teen values.
- A condition row exists only when EFSA's value differs from the general one.
- Two conditions matching one nutrient: the target takes the higher amount, the limit the lower one.
- Zinc uses EFSA's 600 mg/day phytate level (as the Nordic Nutrition Recommendations 2023 do). A `phytate_level` column could come later.
- Copper: SCF UL for adults applies in pregnancy too, based on the EFSA Scientific Committee (2023). The 2023 ADI is per kg of body weight, which the app does not store.
- Sodium: 2.0 g/day is seeded twice, as target and as limit (safe and adequate intake). Salt is not imported; it is calculated from sodium.
- Chloride is not tracked: it comes almost entirely with sodium.
- Niacin: CIQUAL has no tryptophan, so food niacin is a lower bound of niacin equivalents. Accepted on purpose in `ACCEPTED_UNIT_DIFFERENCES`.
- Vitamin A uses CIQUAL's "vitamin A activity" column, which follows EFSA's RE definition. The UL covers preformed vitamin A only, so retinol is imported as a hidden component (`Nutrient.component_of`) and the limit is measured on it (`UpperLimit.measured_on`).
- Vitamin E UL cites EFSA's 2024 opinion, which kept the SCF values (changed by a new migration, 0017, not by editing 0014).
- Vitamin E: CIQUAL 2025 gives alpha-tocopherol alone (as EFSA 2015), or, for some foods, a vitamin E content of unspecified forms, with no flag saying which. The readings say so (`DATA_NOTES` in `foods/ciqual.py`).
- Biotin is not tracked: CIQUAL has no biotin column.
- Pregnancy and breastfeeding add energy (`EnergyIncrement`, EFSA 2013): +2.1 MJ/day for both. Pregnancy uses the third-trimester value because the app does not know the trimester. With two increments, the higher one applies, not both.
- A past day uses the age the user was on that day (`HealthUser.age_on`, and an `on=` date on the reference-value querysets).
- Personal extra energy: increases only, 0 to 1000 kcal/day. No increment or extra creates an energy value where EFSA has none (over 79, very active teenagers).
- Macronutrients are `Nutrient` rows (kind `macro`, unit g). Energy is a `Nutrient` row too (kind `energy`, unit kJ), with no tile.
- Energy uses CIQUAL's Regulation (EU) No 1169/2011 column, in kJ. kcal is calculated (÷ 4.184), never imported.
- Protein uses CIQUAL's "Protein, crude, N x 6.25" column, not "Protein" (Jones' factors): EFSA's PRI defines protein as total nitrogen × 6.25.
- Protein targets are EFSA's g/day PRIs at reference body weights (2012, Table 12). Body weight is not stored. Pregnancy +28 g (third trimester), breastfeeding +19 g (first six months), split by age group (18–59 and 60+).
- Carbohydrate and fat targets are reference intake ranges in % of energy (`IntakeRange`), compared with the energy eaten that day.
- Fibre: AI 25 g/day for adults; 2 g/MJ for 15–17.
- Supplement forms exist only where EFSA's rules depend on them: folate (folic acid, methylfolate: × 1.7 toward DFE), niacin (nicotinic acid, nicotinamide: one limit each), vitamin A (preformed counts toward retinol and its limit, beta-carotene doesn't).
- Supplement products: user-made products are private to their owner. Imported products are unique on (source, external ID). Ingredient amounts are stored as printed on the label; conversion happens in one place (`NutrientForm.factor`). A logged product can't be deleted on its own (`RESTRICT`), but deleting a user deletes their products and logs together.
- Sugars: imported, no target. CIQUAL's column is total sugars, while EFSA's "as low as possible" is about added and free sugars. Saturated fat: not imported for now.
- Shares of energy use the energy factors of Regulation 1169/2011, Annex XIV. Only nutrients with a range get a share.
- Sources are unique on (title, year): the same paper under a second link (EFSA page vs DOI) slipped past `get_or_create(url=...)` once. Migration 0029 merged that duplicate (EFSA 2013 energy); 0030 adds the constraint.
- Which vitamins are fat-soluble is a constant (`Nutrient.FAT_SOLUBLE`), not a field: a fixed fact of chemistry that nobody edits in the admin.
- Supplement pairs are a constant (`SUPPLEMENT_INTERACTIONS` in `journal/interactions.py`), not a model: four fixed, sourced pairs; translatable; no extra queries (each `NutrientTotal` already has `supplement_amount`). Move to a model if the list grows or needs admin editing.
- Nutrient migrations are not squashed: Django can't optimise across `RunPython`, so 40 operations only became 39, and the 22 seed functions would need copying by hand.
- Demo accounts (`journal/demo.py`): one temporary account per visitor, no password, 24 hours, 200 at most. No scheduled jobs on free Render, so starting a demo deletes the old ones first.
- Consent to store health data is dated (`HealthUser.health_data_consent_at`), asked once in the profile form. Withdrawing it means deleting the account.

### Display

- Limits on one form (niacin forms, folic acid, retinol) or on added nutrients only are shown in plain mass of that form, never in equivalents.
- Every limit is compared with its own amount. A nutrient is "over" if any of its limits is, and only that limit row says so. Supplements-only and form limits show the amount they check ("yours: 400 µg").
- Amounts are rounded by size and drop trailing zeros (`amount` filter).
- Targets show their type (PRI, AI, safe and adequate); missing targets and missing limits say why.
- The energy breakdown is shown on the day page, not the profile: `accounts` must not import `nutrients`.
- Macronutrient limit notes come from each nutrient's own opinion: protein (2012), sugars (2022).
- Energy eaten is a plain line (kJ and kcal): no tile, bar, colour, "remaining" or "% of need". Nothing may reward eating less.
- Range tiles show "E%", rounded like the readings. Outside a range is dotted and neutral, never rust.
- Macronutrients have their own readings table. Rows come from one partial (`_reading_row.html`).
- Supplement pages: one "Ingredient" dropdown that includes the form ("Folate: Folic acid · µg"). Logging views live in `journal`; product pages live in `supplements`, which never imports `journal`.
- Energy eaten sits under the macronutrients table, away from the energy need note.
- The readings tables have fixed column widths above 600 px (19 / 27 / 22 / 32 %), so an opened gem wraps in its cell instead of shifting the table.
- Vitamins show in two labelled groups (water-soluble: B1–B12, C; fat-soluble: A, D, E, K) with one gem. Tiles are `aria-hidden` per group (they repeat the readings table); gems between them stay reachable.
- Science gems:
  - One partial, `common/partials/_science_note.html`, built on `<details>`/`<summary>` (keyboard, screen readers, works without JavaScript). Drawings defined once per page (`_gem_defs.html`, included in `base.html`).
  - Texts live in `common/science_notes.py`: `SCIENCE_NOTES` (profile), `READING_NOTES` (readings cells), `SUMMARY_NOTES` (below the tables), `ABOUT_SECTIONS` (About page). Ids come from dictionary keys, never from text.
  - Placement: at most one gem per cell, at the end of the line it explains. Terms used in many rows get one gem below the tables. Background that explains no single row goes on the About page. Profile gems keep visible questions; table gems are compact (question as tooltip and first line).
  - Animation (`static/js/gems.js`): a rock pick knocks twice, the gem cracks and splits, then the note opens (700 ms). Reduced motion opens directly. Near the right edge the scene is mirrored. The stage is `display: none` until it plays, so it never widens the page.
  - Opened gems are remembered per browser (`localStorage`, key `minersAll.openedGems`), not per account: they stay cracked, dim, and open without the knock.
  - Blue (`--sapphire`) is used for gems only.
- Supplement pairs show as gems on the supplements panel, only for supplements (never food), competing pairs first. Iron–zinc needs 25 mg of iron or more. Zinc–copper is left out: it starts at 50 mg zinc, above the zinc UL.
- Medicines and illnesses are out of scope: it would be medical advice, and storing them means GDPR special-category health data. One About gem points to the pharmacist instead.

## Science to re-check

- CIQUAL 2025 table (published by ANSES on 19 November 2025, English Excel version): no biotin, no tryptophan, the vitamin E definition, the vitamin A activity definition. The import's column and unit checks fail loudly if a new release changes columns.
Suggested check: twice a year. Last checked: December 2026.
How: compare the version or year below with the source's current page. A change goes in a new migration, never in an edit to an applied one.
Sugars: EFSA 2022 (no UL, no safe level; added and free sugars as low as possible). Lives in `journal/summary.py`.

### Upper limits

- EFSA overview of upper limits, version 11 (August 2025). Decides the "no limit" reasons. A new version number is the first signal to look.
- Recently re-evaluated ULs: vitamin D (2023), vitamin B6 (2023, 12 mg/day for adults; EFSA's topic page says 12.5, but the opinion says 12, which the app uses), selenium (2023), folic acid (2023), manganese safe level (2023), vitamin A (2024), vitamin E (2024), iron safe level (2024).
- Older SCF limits still in use (most likely to be revised next): niacin forms (SCF 2002), copper, zinc, iodine, magnesium.
- Copper in pregnancy: based on the EFSA Scientific Committee (2023).

### Targets and energy

- Energy requirements and pregnancy/breastfeeding increments: EFSA 2013.
- Sodium safe and adequate intake: EFSA 2019.
- Vitamin D AI assumes minimal skin synthesis: EFSA 2016.
- Folate: DFE and the 1.7 factor for folic acid, EFSA 2014.
- Zinc phytate level: EFSA 2014 values, phytate level as in the Nordic Nutrition Recommendations 2023.
- Protein PRI, reference body weights and increments: EFSA 2012 (Table 12).
- Carbohydrate and fat reference intake ranges, fibre AI: EFSA 2010.

### Food data

- Salt = sodium × 2.5: EU Regulation 1169/2011, Annex I.
- CIQUAL energy and protein columns: the Regulation 1169/2011 energy (kJ) and crude protein (N × 6.25). Check the names in each new release.

### Gem and pair sources (living web pages, check once a year)

- NIH Office of Dietary Supplements fact sheets: Iron, Zinc (updated January 2026), Vitamin D, and "Dietary supplements: what you need to know". Consulted December 2026. Live in `journal/interactions.py` and `ABOUT_SECTIONS`.
- MSD Manual, Overview of vitamins (solubility gem). Consulted December 2026.

## Science gems

Done (December 2026): 25 gems.
- Readings cells: niacin (lower bound, two limits), folate (DFE, supplements-only limit), magnesium (limit), vitamin A (beta-carotene), zinc (phytate), sodium (safe and adequate), sugars (no target), vitamin D (little sun), vitamin E (alpha-tocopherol).
- Below the tables: PRI/AI/RI, safe level of intake, per-MJ targets, macro shares, vitamin solubility.
- About page: crude protein, biotin, chloride, protein at 60, phosphorus in teenagers, B12 and animal foods, third-trimester energy, medicines, how EFSA re-checks limits.
- Supplement pairs (4) use the same partial.
- Dropped on purpose: "No UL does not mean no risk" (the footnote already says it word for word).

Still open:
- [ ] Sugars vs glycemic index: wait until GI data exists (EFSA 2010 found GI evidence inconclusive).
- [ ] Vitamin A gem: add that EFSA's 2024 UL also covers postmenopausal women (check the source first).
- [ ] Folate gem: the pregnancy target is an AI, not a PRI.
- [ ] Niacin and pellagra (maize, history): About page candidate.
- [ ] Zinc limit gem: the UL is based on copper status (check the source first).
