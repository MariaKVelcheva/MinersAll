# Backlog

Decisions and to-dos collected while building, so nothing gets lost between sessions.
To-do sections use `- [ ]`: tick them (`- [x]`) or delete them when done.
Decisions and science records use plain `- ` lines.

## Front end

Front-end pass done (December 2026): periodic table layout, readings details, reasons for missing targets and limits, phone layout. Display rules are under "Decisions taken".

## Logic and data

- [ ] Vitamin E: check in the CIQUAL documentation whether "Vitamin E" is alpha-tocopherol (EFSA's AI) or alpha-tocopherol equivalents.
- [ ] Supplements step: form-specific and added-only limits (magnesium, niacin, folic acid); niacin UL in pregnancy (SCF: inadequate data, adult rows applied for now).
- [ ] Squash the nutrient migrations before deployment.
- [ ] Conditions have no history: a past day uses today's pregnancy or breastfeeding status. Fixing it needs dated conditions (start and end dates), not just the current set.
- [ ] Optional: niacin estimate from protein as a second, clearly labelled reading (tryptophan ≈ 1% of protein is a textbook estimate, not an official value).
- [ ] Biotin: CIQUAL has no biotin column, so it is not seeded (a tile with no data, ever, would only be noise). EFSA AIs are ready if a sourced dataset turns up: 35 µg (15–17), 40 µg (adults, pregnancy), 45 µg (lactation).
- [ ] Pregnancy: optional trimester or due date, so the energy increment can follow EFSA's values per trimester (deferred).

## Roadmap additions

- [x] Macronutrients and energy (December 2026): schema, seed (0024, 0025), import, summary, display, extra energy note rewritten. Decisions under "Decisions taken".
- [ ] Macronutrients, later: check the macro tiles' position once deployed (below the vitamins for now); saturated fat if ever wanted (EFSA: as low as possible, so a "no target" tile like sugars).
- [ ] Supplements (in progress; design settled, see "Decisions taken"):
  - [x] `NutrientForm` (folic acid, methylfolate, nicotinic acid, nicotinamide, preformed vitamin A, beta-carotene) and `UpperLimit.form` (migrations 0026-0028).
    - [x] `supplements` app: `Product`, `ProductIngredient`, `SupplementLog` (models, admin, tests).
    - [x] Pages: my products (add, edit, delete), log a supplement on the day page, repeat the day before.
  - [x] Summary: supplement amounts, "supplements only" and per-form limits checked at last.
  - [ ] Later: Compl'Alim import (products sold in France), DSLD import (US products, IU conversion for vitamins A, D and E), photo pre-fill of the product form.
- [ ] Folate: EFSA (2022) proposes a DFE factor of 2 for methylfolate at 400 µg/day and above; the app uses 1.7 throughout, so high-dose methylfolate is slightly under-counted toward the target.
- [ ] Glycemic index warnings (`show_high_gi_warnings`): CIQUAL has no GI column, so this needs a separate, sourced GI dataset mapped to CIQUAL foods. Sugars can't stand in for GI. EFSA (2010) found the evidence on GI inconclusive: the science note must say so.
- [ ] README.
- [ ] Science gems pass (list below).
- [ ] French translation.
- [ ] Deployment (around late December).

## Decisions taken (for the README later)

### Data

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
- Pregnancy and breastfeeding add energy (`EnergyIncrement`, EFSA 2013): +2.1 MJ/day for both. Pregnancy uses the third-trimester value because the app does not know the trimester (too high is safer than too low for a target). With two increments, the higher one applies, not both.
- A past day uses the age the user was on that day (`HealthUser.age_on`, and an `on=` date on the reference-value querysets). Without `on=`, the querysets use today's age, as before.
- Personal extra energy: increases only, 0 to 1000 kcal/day. No increment or extra creates an energy value where EFSA has none (over 79, very active teenagers).
- Macronutrients are `Nutrient` rows (kind `macro`, unit g), so import, summing and rounding are shared with minerals and vitamins. Energy is a `Nutrient` row too (kind `energy`, unit kJ), with no tile.
- Energy uses CIQUAL's Regulation (EU) No 1169/2011 column (the value on food labels), in kJ. kcal is calculated (÷ 4.184), never imported.
- Protein uses CIQUAL's "Protein, crude, N x 6.25" column, not "Protein" (Jones' factors): EFSA's PRI defines protein as total nitrogen × 6.25.
- Protein targets are EFSA's g/day PRIs at reference body weights (protein opinion 2012, Table 12). Body weight is not stored. Pregnancy uses the third-trimester increment (+28 g), breastfeeding the first-six-months one (+19 g), as for energy.  EFSA adds them to each age group's PRI, so the condition rows are split too (18–59 and 60+).
- Carbohydrate and fat targets are reference intake ranges in % of energy, stored in `IntakeRange`, not `NutrientRequirement`: a range is compared with the energy eaten that day, not a fixed amount. No condition column (EFSA's ranges don't change with conditions).
- Fibre: AI 25 g/day for adults; 2 g/MJ for 15–17 (per-MJ basis, like thiamin).
- Supplement forms: a form exists only where EFSA's rules depend on it. Folate (folic acid, methylfolate: × 1.7 toward DFE), niacin (nicotinic acid, nicotinamide: one limit each), vitamin A (preformed counts toward retinol and its limit, beta-carotene doesn't). Magnesium needs no form: its limit covers all supplement forms. Vitamin E needs none for EU labels, already in mg α-tocopherol equivalents.
- Supplement products: user-made products are private to their owner. Imported products are unique on (source, external ID). Ingredient amounts are stored as printed on the label; conversion happens in one place, with `NutrientForm.factor`.  A logged product can't be deleted on its own (`RESTRICT`), but deleting a user deletes their products and logs together (`PROTECT` would block that).
- Sugars: imported, no target (EFSA gives no number). CIQUAL's column is total sugars, while EFSA's "as low as possible" is about added and free sugars: the reason says so. Saturated fat: not imported for now.
- Shares of energy use the energy factors of Regulation 1169/2011, Annex XIV (carbohydrate 17 kJ/g, fat 37 kJ/g), the same rule as CIQUAL's energy column. Only nutrients with a range get a share.

### Display

- Limits on one form (niacin forms, folic acid, retinol) or on added nutrients only are shown in plain mass of that form, never in equivalents.
- Every limit is compared with its own amount: limits on all sources with food + supplements, "supplements only" limits (folate, magnesium) with the supplements as labelled (µg folic acid, not DFE), each niacin limit with its own form, vitamin A's with retinol from food and preformed supplements. A nutrient is "over" if any of its limits is, and only that limit row says so. Supplements-only and form limits show the amount they check ("yours: 400 µg"), since it differs from the total.
- Amounts are rounded by size and drop trailing zeros (`amount` filter).
- Targets show their type (PRI, AI, safe and adequate); missing targets and missing limits say why.
- The energy breakdown is shown on the day page, not the profile: `accounts` must not import `nutrients`.
- Macronutrient limit notes come from each nutrient's own opinion, never from the UL overview: protein (2012: too little data, twice the PRI safe for adults), sugars (2022: no safe level). The others show none.
- Energy eaten is a plain line in the readings (kJ and kcal): no tile, bar, colour, "remaining" or "% of need". Nothing may reward eating less.
- Range tiles show the share as "E%" (not "%", which means "of the target" on every other tile), rounded like the readings (`amount`), so a tile never shows "35" for 35.2 % while marked above. Within the range fills the tile; outside it is dotted and neutral, never rust: being outside a range is not being over a limit.
- Macronutrients have their own readings table; the "Readings" table keeps minerals and vitamins only. Rows come from one partial (`_reading_row.html`).
- Supplement pages: one "Ingredient" dropdown that already includes the form ("Folate: Folic acid · µg"), so a nutrient can't be paired with another nutrient's form. Logging views live in `journal` (they re-render the day); product pages live in `supplements`, which never imports `journal`. "Repeat the day before" skips products already logged that day.
- Energy eaten is shown under the macronutrients table, where it explains the shares, and away from the energy need note, so the two are not read as "eaten vs need".
- Carbohydrate and fat tiles show the share of the day's energy against EFSA's range (below, within, above). The shares don't add up to 100%: the regulation's energy also counts fibre, alcohol, polyols and organic acids.

## Science to re-check

- CIQUAL 2025 table (published by ANSES on 19 November 2025, English Excel version): no biotin, no tryptophan, the vitamin E definition, the vitamin A activity definition. A new CIQUAL release may add or change columns: the import's column and unit checks will fail loudly if it does.
Suggested check: twice a year. Last checked: December 2026.
How: compare the version or year below with the source's current page. A change goes in a new migration, never in an edit to an applied one. 
Sugars: EFSA 2022 (no UL, no safe level; added and free sugars as low as possible). Lives in `journal/summary.py` (`NO_TARGET_NOTES`, `MACRO_NO_LIMIT_NOTES`).

### Upper limits

- EFSA overview of upper limits, version 11 (August 2025). Decides the "no limit" reasons: "no adequate data" for all, except B12, which has "no defined adverse effects". Lives in `journal/summary.py` (`NO_LIMIT_NOTES`). EFSA says more re-evaluations are ongoing: a new version number is the first signal to look.
- Recently re-evaluated ULs: vitamin D (2023), vitamin B6 (2023), selenium (2023), folic acid (2023), manganese safe level (2023), vitamin A (2024, including postmenopausal women), vitamin E (2024), iron safe level (2024). Lives in the nutrient seed migrations.
- Older SCF limits still in use (most likely to be revised next): niacin forms (SCF 2002, no pregnancy data), copper, zinc, iodine, magnesium. Lives in the nutrient seed migrations.
- Copper in pregnancy: based on the EFSA Scientific Committee (2023).

### Targets and energy

- Energy requirements and pregnancy/breastfeeding increments: EFSA 2013. Decides per-MJ targets (thiamin, niacin), the third-trimester choice, and the missing energy values (over 79, very active teenagers). Lives in the energy seed migrations and `nutrients/querysets.py`.
- Sodium safe and adequate intake: EFSA 2019.
- Vitamin D AI assumes minimal skin synthesis: EFSA 2016. Lives in `TARGET_NOTES` too.
- Folate: DFE and the 1.7 factor for folic acid, EFSA 2014.
- Zinc phytate level: EFSA 2014 values, phytate level chosen as in the Nordic Nutrition Recommendations 2023.
- Protein PRI, reference body weights and pregnancy/breastfeeding increments: EFSA 2012 (Table 12).
- Carbohydrate and fat reference intake ranges, fibre AI: EFSA 2010.

### Food data

- CIQUAL table (the release used by the import command): no biotin, no tryptophan, the vitamin E definition, the vitamin A activity definition. A new CIQUAL release may add or change columns: the import's column and unit checks will fail loudly if it does.
- Salt = sodium × 2.5: EU Regulation 1169/2011, Annex I. A legal rule, unlikely to change.
- CIQUAL energy and protein columns: the Regulation 1169/2011 energy (kJ) and crude protein (N × 6.25). Check the names and definitions in each new release.

## Science gems

- [ ] Zinc and phytate: why plant-heavy diets need more zinc.
- [ ] AI vs PRI: an adequate intake is an estimate, not a measured requirement (magnesium, potassium…).
- [ ] Teenagers need more phosphorus than adults (bone growth).
- [ ] How EFSA re-checks old limits: copper (2023), selenium and B6 (lower ULs since 2023).
- [ ] "No UL" does not mean "no risk": no adequate data (potassium, phosphorus, vitamin C…).
- [ ] Magnesium: the UL counts supplements and fortified foods only; food magnesium is not the concern.
- [ ] Sodium: a "safe and adequate" intake; most European adults eat more; salt equivalent.
- [ ] Chloride rides along with salt.
- [ ] Manganese: a safe level of intake is not a UL (no threshold for harm identified).
- [ ] Iron: safe level of intake (already seeded).
- [ ] Vitamin B12: found almost only in animal foods.
- [ ] Niacin and pellagra: tryptophan, maize, and why the B3 tile is a lower bound.
- [ ] Form-specific limits: nicotinic acid's UL is 90 times lower than nicotinamide's.
- [ ] Per-MJ targets: why thiamin and niacin depend on how much energy you need.
- [ ] Vitamin E: EFSA counts alpha-tocopherol only.
- [ ] Folate: dietary folate equivalents, and why folic acid counts 1.7 times (absorbed better than natural folate). The pregnancy target is an AI, not a PRI.
- [ ] Vitamin A: carotenoids (carrots) vs preformed vitamin A (liver); why only preformed counts for the UL; EFSA's 2024 UL also covers postmenopausal women (the SCF had advised 1500 µg).
- [ ] Vitamin D: the only vitamin the skin makes; EFSA's AI assumes almost none is made, which is why it's the same for everyone from 11 years.
- [ ] Biotin (B7): why there is no tile. EFSA has a target (40 µg/day for adults), but CIQUAL doesn't measure biotin, so the app can't track it. Find a sourced fact on biotin in food for the gem itself before writing it.
- [ ] Energy in pregnancy: EFSA's extra need is small at first (70 kcal/day) and grows to 500 kcal/day in the third trimester; why thiamin and niacin targets grow with it.
- [ ] Protein: women over 60 get a higher target than younger women. Same 0.83 g/kg, heavier reference body weight.
- [ ] Protein: two ways to count it (N × 6.25 or food-specific factors), and why the app uses the one EFSA uses.
- [ ] Why the shares of energy from protein, fat and carbohydrates don't add up to 100%.
- [ ] Sugars vs glycemic index: two different measures (white bread has little sugar but a high GI).
