# Miner's All

> **Live:** [minersall.onrender.com](https://minersall.onrender.com/). Press **Try the demo** to open a filled-in day without signing up (free hosting: the first visit can take about a minute to load). Food and supplement logging, nutrient targets and limits, and the day view are built and tested (325 tests).

**Miner's All** is a Django nutrition tracker that puts vitamins and minerals first. You log what you eat and the supplements you take, and the app compares your day with the official European reference values for your age, sex, activity level and life stage: how close you are to each target, and whether you went over a safety limit. Every number comes from a cited source, and the app explains the science behind it.

## Why this project?

Most people only look at calories, protein, carbs and fat, but deficiencies in nutrients like iron, magnesium, vitamin B12 or folate are common. They matter even more for groups such as pregnant or breastfeeding women.

I use nutrition tracking apps myself and noticed two gaps:

- Detailed micronutrient tracking is often behind a paywall.
- When an app shows a number, it rarely says where the number comes from or what it means.

Miner's All makes micronutrients the main focus rather than an extra, and shows its sources instead of hiding them.

## Features

- **Sign-up and onboarding:** a guided health profile (date of birth, sex, activity level, pregnancy or breastfeeding, optional extra energy).
- **Science gems:** small notes next to profile questions that explain why the app asks, each with a source link.
- **Food search and logging:** search more than 3,000 foods from the French CIQUAL table, in English or French, and log them by weight for any past day. Adding and removing foods updates the page without a reload (HTMX).
- **Supplements:** add each product once from its label (with the form where it matters, such as folic acid or nicotinamide), then log it on any day, with a button that repeats the day before. Products are private to their owner.
- **The day page:**
  - 11 minerals laid out as a periodic table, 12 vitamins and 5 macronutrients as tiles.
  - Each tile fills toward the target and turns rust when an upper limit is crossed.
  - A readings table gives every amount, target and limit, with the type of each value (PRI, AI, safe and adequate intake), how much came from supplements, and a reason whenever a target or a limit is missing.
- **Personal targets:** EFSA reference values chosen by age, sex and condition, for the age you were on the day you look at. Thiamin, niacin and teenage fibre follow your estimated energy need. Protein uses EFSA's values at reference body weights.
- **Macronutrients without calorie counting:** carbohydrates and fat are shown as a share of the day's energy against EFSA's ranges. Energy eaten is shown as plain information, never as a goal.
- **Phone layout:** the day page and the supplement pages stack into a readable layout on small screens.

## Tech stack

| Technology | Why |
|---|---|
| **Python 3.12 / Django 6.1** | A strong ORM for relational reference data, data migrations for seeding it, and a built-in admin |
| **PostgreSQL** | The production database from the start, so development matches deployment |
| **HTMX** | Partial page updates when logging food and supplements, without writing a JavaScript front end |
| **openpyxl** | Reads the CIQUAL Excel table in the import command |
| **python-dotenv** | Keeps secrets and database settings out of the code |

### Data sources

- **Food composition:** the [CIQUAL table](https://ciqual.anses.fr/) published by ANSES, the French food safety agency, free to reuse under the French Open Licence.
- **Targets and limits:** EFSA's Dietary Reference Values and EFSA's overview of tolerable upper intake levels, plus individual EFSA opinions where a value was updated.
- **Supplement forms:** EFSA's opinions on folate (2014, and methylfolate in 2022), niacin (2014) and vitamin A (2015) for how each form counts.
- **Salt and energy factors:** EU Regulation 1169/2011 on food information to consumers.
- **Supplement products:** entered by each user from the label.

## Design decisions

### Data and science

- **Reference values as data, not calculations.** Targets, upper limits, energy requirements and intake ranges are rows seeded by data migrations, each with its source. A correction goes in a new migration, never in an edit to an applied one, so the history of every value stays visible.
- **Conditions only where the science differs.** Pregnancy and breastfeeding are conditions because EFSA gives different values for them. A condition row exists only for nutrients where EFSA's value actually changes.
- **When the food data and the science don't match, the app says so.** CIQUAL doesn't measure tryptophan, which the body turns into niacin, so the niacin tile is a lower bound and is marked "≥". For some foods, CIQUAL's vitamin E value may include forms EFSA doesn't count, and the readings say so. Biotin isn't tracked at all, because a tile with no data would only be noise.
- **The right column, not the obvious one.** CIQUAL's "Protein" column uses food-specific conversion factors, but EFSA defines protein as nitrogen × 6.25. The app imports the "crude protein" column so food and target are measured the same way.
- **No body weight stored.** EFSA's protein target is per kilogram, but the app uses EFSA's own values at reference body weights rather than asking for a weight, which would pull the app toward dieting features.
- **Past days use the age you were then.** Someone who turned 18 last week still sees a 17-year-old's targets on the days before their birthday.

### Supplements and limits

- **A form only where EFSA's rules depend on it.** Folic acid and methylfolate count 1.7 times toward folate (dietary folate equivalents). Nicotinic acid and nicotinamide each have their own limit. Preformed vitamin A counts toward the retinol limit, beta-carotene doesn't. Every other nutrient is a plain amount, so users are never asked a question that changes nothing.
- **Every limit is compared with its own amount.** A limit on all sources uses food plus supplements. A "supplements and fortified foods" limit (folic acid, magnesium) uses the supplements as labelled: 800 µg of folic acid is under its 1,000 µg limit even though it counts as 1,360 µg toward the folate target. Each niacin limit uses its own form. The readings show the amount each of these limits checks ("yours: 400 µg"), and only the limit that is exceeded says "over".
- **Label amounts are stored as printed.** Conversion happens in one place, with each form's factor, so the stored number always matches the bottle.
- **Private products, safe deletion.** A user's products are visible only to them. A product that has been logged can't be deleted on its own, but deleting an account removes its products and logs together.

### Never reward eating less

- Carbohydrate and fat tiles show a share of the day's energy, so eating less doesn't change their status. A test checks this.
- Energy eaten has no target, no progress bar and no "remaining", and it is placed away from the energy need note so the two are not read as "eaten vs need".
- Being outside a range is shown in a neutral style, never in the warning colour used for safety limits.

### Architecture

- **One-way dependencies between apps:** `accounts` ← `nutrients` ← `foods` and `supplements` ← `journal`. `nutrients` knows nothing about CIQUAL, `supplements` never imports `journal`, and `accounts` never imports `nutrients`.
- **A constant number of queries.** The day summary runs the same small number of queries however many nutrients or supplements there are. Tests check that adding more doesn't add queries.
- **Rules in the database where possible.** Check and unique constraints guard the data itself (a product is either private or imported, never both; a nutrient appears once per product), and model validation covers the rules that span tables.
- **Custom user model from the start,** with the health fields directly on `HealthUser`: the app needs them for every user, so a separate profile table would only add a query.
- **Date of birth, not age.** Age changes; a date of birth doesn't.
- **High-GI warnings as a preference, not a diagnosis.** The app asks whether you want warnings rather than whether you have diabetes, so it never stores a diagnosis, which is sensitive health data under GDPR.
- **Behaviour keyed on codes, never on names,** so renaming or translating a nutrient or a condition cannot break the logic.

## Getting started

### Prerequisites

- Python 3.12
- PostgreSQL
- Git
- The CIQUAL table in Excel format, English version, downloaded from [ciqual.anses.fr](https://ciqual.anses.fr/)

### Installation

```bash
git clone https://github.com/MariaKVelcheva/MinersAll.git
cd MinersAll

python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in `SECRET_KEY` and `DB_PASSWORD`. Then create the database (here with PostgreSQL's `createdb`) and set everything up:

```bash
createdb -U postgres minersall_db
python manage.py migrate                                  # creates the tables and seeds all reference values
python manage.py import_ciqual "path/to/ciqual.xlsx"      # imports foods and their nutrient values
python manage.py createsuperuser                          # optional, for the admin
python manage.py runserver
```

The app runs at `http://127.0.0.1:8000/`.

### Tests

```bash
python manage.py test
```

## Roadmap

- [x] User model, sign-up, onboarding and science gems
- [x] Nutrients, targets, upper limits and energy requirements seeded from EFSA
- [x] CIQUAL import and food search
- [x] Food logging and the day page
- [x] Macronutrients and energy
- [x] Supplements, with limits that apply to added forms only
- [ ] More science gems
- [ ] French translation
- [x] Deployment

Ideas for later: importing supplement labels from Compl'Alim (products declared in France) and the NIH Dietary Supplement Label Database (US products), dated pregnancy and breastfeeding periods so past days use the right life stage, glycemic index warnings (they need a sourced GI dataset, which CIQUAL doesn't have), a weekly view, and food suggestions for what is missing.

## Disclaimer

Miner's All is a personal learning project. It is not medical advice and does not replace a doctor or a registered dietitian.

## Author

**Maria Velcheva**
