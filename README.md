# Miner's All

> **Status:** working app, not yet deployed. Food logging, nutrient targets and limits, and the day view are built and tested (211 tests). Deployment is planned for late December 2026.

**Miner's All** is a Django nutrition tracker that puts vitamins and minerals first. You log what you eat, and the app compares your day with the official European reference values for your age, sex, activity level and life stage: how close you are to each target, and whether you went over a safety limit. Every number comes from a cited source, and the app explains the science behind it.

![The day page: minerals laid out as a periodic table, vitamins and macronutrients below](docs/screenshots/day.png)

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
- **The day page:**
  - 11 minerals laid out as a periodic table, 12 vitamins and 5 macronutrients as tiles.
  - Each tile fills toward the target and turns rust when an upper limit is crossed.
  - A readings table gives every amount, target and limit, with the type of each value (PRI, AI, safe and adequate intake) and a reason whenever a target or a limit is missing.
- **Personal targets:** EFSA reference values chosen by age, sex and condition. Thiamin, niacin and teenage fibre follow your estimated energy need. Protein uses EFSA's values at reference body weights.
- **Macronutrients without calorie counting:** carbohydrates and fat are shown as a share of the day's energy against EFSA's ranges. Energy eaten is shown as plain information, never as a goal.
- **Phone layout:** the day page stacks into a readable layout on small screens.

![The macronutrients table on a phone](docs/screenshots/phone.png)

## Tech stack

| Technology | Why |
|---|---|
| **Python 3.12 / Django 6.1** | A strong ORM for relational reference data, data migrations for seeding it, and a built-in admin |
| **PostgreSQL** | The production database from the start, so development matches deployment |
| **HTMX** | Partial page updates when logging food, without writing a JavaScript front end |
| **openpyxl** | Reads the CIQUAL Excel table in the import command |
| **python-dotenv** | Keeps secrets and database settings out of the code |

### Data sources

- **Food composition:** the [CIQUAL table](https://ciqual.anses.fr/) published by ANSES, the French food safety agency, free to reuse under the French Open Licence.
- **Targets and limits:** EFSA's Dietary Reference Values and EFSA's overview of tolerable upper intake levels, plus individual EFSA opinions where a value was updated.
- **Salt and energy factors:** EU Regulation 1169/2011 on food information to consumers.

## Design decisions

### Data and science

- **Reference values as data, not calculations.** Targets, upper limits, energy requirements and intake ranges are rows seeded by data migrations, each with its source. A correction goes in a new
