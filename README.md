# Miner's All

> **Status: In progress** 🚧 — early development. The user model and health profile are built; nutrient data and food tracking are next.

**Miner's All** is a nutrition tracking web app built with Django. Most food trackers focus on calories and macronutrients. Miner's All goes further. It tracks vitamins, minerals, water intake and glycemic index, and it shows users where they fall short or go over their daily and weekly needs.

## Why this project?

Most people only look at calories, protein, carbs and fat, but deficiencies in nutrients like iron, magnesium, vitamin B12 or folate are common. They matter even more for groups such as pregnant or breastfeeding women.

I use nutrition tracking apps myself and noticed two gaps:

- Detailed micronutrient tracking is often behind a paywall.
- When an app finds a deficiency, it rarely helps you fix it with concrete food suggestions.

Miner's All aims to make micronutrients the main focus rather than an extra, and to explain the science behind its numbers instead of hiding it.

## Features

### Built
- Django project setup with environment variables for secrets
- Custom user model (`HealthUser`, extending `AbstractUser`) with a health profile:
  - date of birth (age is calculated, never stored)
  - biological sex, used to match official reference values
  - four activity levels, each mapped to a scientific Physical Activity Level (PAL) value
  - life-stage conditions that change nutrient needs (pregnancy, breastfeeding)
- Display preferences: metric or imperial units, and optional warnings for high glycemic index foods
- Customized Django admin for users and conditions
- Translation-ready: all user-facing text is wrapped for Django's translation system

### Planned
- **Sign-up and onboarding:** account creation, then a guided profile form
- **Science gems:** small, clickable notes next to form fields that explain the science behind a question, with a source link
- **Personalized requirements:** daily nutrient needs and upper limits matched to each user's profile
- **Food logging:** record meals and portions by date
- **Nutrient dashboard:** daily and weekly progress for vitamins, minerals, water and more, with clear deficiency and excess indicators
- **High-GI warnings:** for users who turn them on
- **Progress levels:** a rank based on real population statistics (e.g. "you log more consistently than 96% of people"), rewarding regular tracking and staying within healthy ranges, never eating less
- **Food suggestions:** foods that help cover what is missing
- **Shopping list:** built from suggested foods
- **Multiple languages**
- **Responsive design:** usable on mobile like an app

## Tech stack

| Technology | Why |
|---|---|
| **Python / Django** | Strong ORM for relational data (users, foods, nutrients, requirements) and a built-in admin for managing reference data |
| **JavaScript** | Interactive charts and a smoother food-logging experience |
| **SQLite → PostgreSQL** | SQLite for local development, PostgreSQL planned for deployment |
| **python-dotenv** | Keeps secret keys and settings out of the code |

### Planned data sources
- [USDA FoodData Central](https://fdc.nal.usda.gov/): free, public-domain food composition data
- [Open Food Facts](https://world.openfoodfacts.org/): better coverage of European products
- Official European nutrient reference values (EFSA or ANSES) for daily requirements and upper limits

## Design decisions

- **Custom user model from the start.** Django links every foreign key to the user model from the first migration, so changing it later is difficult. Starting with a custom model means profile fields can be added at any time.
- **One user model, no separate profile.** The health fields are needed by the app's core logic for every user, so they live directly on `HealthUser`. This avoids an extra table, an extra query and code to keep two models in sync.
- **Nutrient requirements as data, not calculations.** Official bodies already publish requirement tables. Instead of computing needs in code, they are stored in a `NutrientRequirement` table (nutrient, sex, age range, optional condition, amount, upper limit, unit) and looked up for each user. This keeps the logic simple and the values easy to check against their sources.
- **Conditions only where the science differs.** A condition exists only if official tables give different values for it. That is why pregnancy and breastfeeding are conditions, while diet choices (e.g. vegan) will affect food suggestions instead of requirements.
- **High-GI warnings as a preference, not a diagnosis.** Instead of asking users whether they have diabetes, the app asks whether they want high glycemic index warnings. This includes anyone who wants them (prediabetes, both types of diabetes, low-carb diets...) and avoids storing a medical diagnosis, which is sensitive health data under GDPR.
- **Behaviour stored as data or constants, not compared names.** The code checks fields and values, never text like a condition's name, so renaming or translating something cannot silently break the logic.
- **Scientific constants in code.** PAL values are fixed scientific references, so they live in the code as `Decimal` values (exact, unlike floats) rather than in an editable database table.
- **Date of birth instead of age.** Age changes; a date of birth doesn't.

## Getting started

### Prerequisites
- Python 3.10+
- Git

### Installation

```bash
# Clone the repository
git clone https://github.com/MariaKVelcheva/MinersAll.git
cd MinersAll

# Create and activate a virtual environment
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
SECRET_KEY=your-secret-key
DEBUG=True
```

Then run:

```bash
python manage.py migrate
python manage.py createsuperuser   # asks for a username, an email and a password
python manage.py runserver
```

The app will be available at `http://127.0.0.1:8000/`. Conditions (e.g. Pregnant, Breastfeeding) can be added in the admin at `/admin/`.

## Roadmap

- [x] Project setup and custom user model
- [x] User health profile (date of birth, sex, activity level with PAL values, conditions)
- [x] Display preferences (units, high-GI warnings)
- [ ] Sign-up, login and onboarding form
- [ ] Science gems
- [ ] Nutrient and `NutrientRequirement` models, seeded from official data
- [ ] Food data integration (USDA FoodData Central, Open Food Facts)
- [ ] `FoodLog` model and logging interface
- [ ] Daily and weekly nutrient dashboard
- [ ] Science-based progress levels: users rise from "top 100%" towards "top 0.0001%" based on consistent tracking, with every level tied to a sourced population statistic
- [ ] Food suggestions for deficiencies
- [ ] Shopping list
- [ ] Translations
- [ ] Deployment

## Disclaimer

Miner's All is a personal learning project. It is not medical advice and does not replace a doctor or a registered dietitian.

## Author

**Maria Velcheva**
