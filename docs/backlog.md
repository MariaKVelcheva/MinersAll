# Backlog

Decisions and to-dos collected while building, so nothing gets lost between sessions.
Tick items off (`- [x]`) or delete them when done.

## Front end (after all nutrients are in)

- [X] Tile layout: with all minerals and vitamins, the tile rows are wider than the readings table on desktop. Design for the final count (phone width already wraps well).
- [X] Legend says "Over the upper limit", which is wrong for sodium: its limit is a *safe and adequate intake*, not a UL.
- [ ] Form-specific limits (niacin) are shown in the nutrient's unit ("10 mg NE"). They are in plain mg of one form: show the form (`form_note`) and mg.
- [ ] Unit labels are too long in the table ("mg NE (niacin equivalents)"). Short label in the table, long one in a tooltip or gem.
- [ ] Round amounts by size: "516.05 mg", "9.30 mg" (from the handoff).
- [ ] Sodium: show the salt equivalent next to it (salt = sodium × 2.5).
- [ ] Niacin: mark the value as a lower bound (tryptophan not counted).
- [ ] Niacin has two form limits (nicotinic acid, nicotinamide); the table shows only the stricter one.
- [ ] Show whether a target is a PRI, an AI or a safe and adequate intake.
- [ ] "—" in the limit column means different things: no data to set a UL (most), or no defined adverse effects (B12).
- [ ] "No target" tiles should say why: over 79, or very active teenager (from the handoff).
- [ ] Vitamin A: show the retinol amount next to the UL (the limit is checked on retinol, not on the RE total shown in the row). `NutrientTotal.limited_amount` already holds it.
- [ ] Vitamin D: note on the tile or in the readings that the target assumes little sun exposure (the need from food is lower with sun, or even zero).
- [ ] Day page: show the energy breakdown used for B1 and B3 (EFSA base + pregnancy or breastfeeding + personal extra), from `EnergyRequirement.objects.breakdown_for(user)`. Not on the profile page: `accounts` must not import `nutrients`.
- [ ] Profile: the extra energy science note sits right under the help text with no spacing; check spacing in the form styles.
- [ ] Phone: the readings table fits at 390 px but wraps a lot (four columns). Consider one stacked block per nutrient below 600 px.

## Logic and data

- [ ] Energy in pregnancy and breastfeeding: per-MJ targets (thiamin, niacin) use the energy need of a non-pregnant woman. Add EFSA's energy increments.
- [ ] Vitamin E: check in the CIQUAL documentation whether "Vitamin E" is alpha-tocopherol (EFSA's AI) or alpha-tocopherol equivalents.
- [ ] Supplements step: form-specific and added-only limits (magnesium, niacin, folic acid); niacin UL in pregnancy (SCF: inadequate data, adult rows applied for now).
- [ ] Squash the nutrient migrations before deployment.
- [ ] Summary uses today's age for past days (known shortcut, from the handoff).
- [ ] Optional: niacin estimate from protein as a second, clearly labelled reading (tryptophan ≈ 1% of protein is a textbook estimate, not an official value).
- [ ] Biotin: CIQUAL has no biotin column. Not seeded (a tile with no data, ever, would only be noise). EFSA AIs are ready if a sourced dataset turns up: 35 µg (15–17), 40 µg (adults, pregnancy), 45 µg (lactation).


## Roadmap additions

- [ ] Macronutrients and energy (after front end and supplements): CIQUAL has energy, protein, fat, carbohydrates, sugars and fibre. Design questions: EFSA's macro targets are ranges in % of energy; protein is per kg of body weight (not stored); a visible calorie figure must never reward eating less.   When calories are added, update the extra energy science note ("Miner's All doesn't count calories").


## Decisions taken (for the README later)

- Pregnancy and breastfeeding rows start at 18: EFSA lists them next to the adult values. Pregnant or breastfeeding teenagers get the teen values.
- A condition row exists only when EFSA's value differs from the general one.
- Zinc uses EFSA's 600 mg/day phytate level (as the Nordic Nutrition Recommendations 2023 do). A `phytate_level` column could come later.
- Copper: SCF UL for adults applies in pregnancy too, based on the EFSA Scientific Committee (2023). The 2023 ADI is per kg of body weight, which the app does not store.
- Sodium: 2.0 g/day is seeded twice, as target and as limit (safe and adequate intake). Salt is not imported; it is calculated from sodium.
- Chloride is not tracked: it comes almost entirely with sodium.
- Niacin: CIQUAL has no tryptophan, so food niacin is a lower bound of niacin equivalents. Accepted on purpose in `ACCEPTED_UNIT_DIFFERENCES`.
- Vitamin A uses CIQUAL's "vitamin A activity" column, which follows EFSA's RE definition. The UL covers preformed vitamin A only, so retinol is imported as a hidden component (`Nutrient.component_of`) and the limit is measured on it (`UpperLimit.measured_on`).
- Pregnancy and breastfeeding add energy (`EnergyIncrement`, EFSA 2013): +2.1 MJ/day for both. Pregnancy uses the third-trimester value because the app does not know the trimester (too high is safer than too low for a target). With two increments, the higher one applies, not both.
- [ ] Day page: show the energy breakdown used for B1 and B3 (EFSA base + pregnancy or breastfeeding + personal extra), from `EnergyRequirement.objects.breakdown_for(user)`. Not on the profile page: `accounts` must not import `nutrients`.
- [ ] Profile: the extra energy science note sits right under the help text with no spacing; check spacing in the form styles.
- 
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
- [ ] Folate: dietary folate equivalents, and why folic acid counts 1.7 times (absorbed better than natural folate).
The pregnancy target is an AI, not a PRI.
- [ ] Vitamin E UL cites EFSA's 2024 opinion, which kept the SCF values (changed by a new migration, 0017, not by editing 0014).
- [ ] Vitamin A: carotenoids (carrots) vs preformed vitamin A (liver); why only preformed counts for the UL; EFSA's 2024 UL also covers postmenopausal women (the SCF had advised 1500 µg).
- [ ] Biotin: CIQUAL has no biotin column. Not seeded (a tile with no data, ever, would only be noise). EFSA AIs are ready if a sourced dataset turns up: 35 µg (15–17), 40 µg (adults, pregnancy), 45 µg (lactation).
- [ ] Vitamin D: the only vitamin the skin makes; EFSA's AI assumes almost none is made, which is why it's the same for everyone from 11 years.
- [ ] Biotin (B7): why there is no tile. EFSA has a target (40 µg/day for adults), but CIQUAL doesn't measure biotin, so the app can't track it. Find a sourced fact on biotin in food for the gem itself before writing it.
- [ ] Energy in pregnancy: EFSA's extra need is small at first (70 kcal/day) and grows to 500 kcal/day in the third trimester; why thiamin and niacin targets grow with it.