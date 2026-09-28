# Miner's All

> **Status: In progress** 🚧 — early development. The project structure and user model are set up; core features are being designed and built.

**Miner's All** is a nutrition tracking web app built with Django. Most food trackers focus on calories and macronutrients. Miner's All goes further. It tracks vitamins, minerals, water intake and glycemic index, and it shows users where they fall short or go over their daily and weekly needs.

## Why this project?

Most people only look at calories, protein, carbs and fat, but deficiencies in nutrients like iron, magnesium, vitamin B12 or folate are common. They matter even more for groups such as pregnant or breastfeeding women.

I use nutrition tracking apps myself and noticed two gaps:

- Detailed micronutrient tracking is often behind a paywall.
- When an app finds a deficiency, it rarely helps you fix it with concrete food suggestions.

Miner's All aims to make micronutrients the main focus rather than an extra.

## Features

### Built
- Django project setup with environment variables for secrets
- Custom user model (extending `AbstractUser`), created before the first migration so it can grow with the app

### Planned
- **Personalized profiles:** nutrient needs based on age, sex, activity level and life circumstances (e.g. pregnancy, breastfeeding)
- **Food logging:** record meals and portions by date
- **Nutrient dashboard:** daily and weekly progress for vitamins, minerals, water and more, with clear deficiency and excess indicators
- **Food suggestions:** foods that help cover what is missing
- **Shopping list:** built from suggested foods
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
- Official nutrient reference values (e.g. ANSES, WHO) for daily requirements

## Design decisions

- **Custom user model from the start.** Django links every foreign key to the user model from the first migration, so changing it later is difficult. Starting with a custom model means demographic fields can be added at any time.
- **Nutrient requirements as data, not calculations.** Instead of computing needs with code for each profile type, requirements are stored in a `NutrientRequirement` table (nutrient, sex, age range, optional condition, amount, unit). This keeps the logic simple and makes the values easy to check against official sources.
- **Date of birth instead of age.** Age changes; a date of birth doesn't. The app calculates age when it needs it.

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
python manage.py createsuperuser
python manage.py runserver
```

The app will be available at `http://127.0.0.1:8000/`.

## Roadmap

- [x] Project setup and custom user model
- [ ] User profile fields (date of birth, sex, activity level, conditions, unit preference)
- [ ] Nutrient and `NutrientRequirement` models, seeded from official data
- [ ] Food data integration (USDA FoodData Central, Open Food Facts)
- [ ] `FoodLog` model and logging interface
- [ ] Daily and weekly nutrient dashboard
- [ ] Food suggestions for deficiencies
- [ ] Shopping list
- [ ] Deployment

## Disclaimer

Miner's All is a personal learning project. It is not medical advice and does not replace a doctor or a registered dietitian.

## Author

**Maria Velcheva** — [GitHub](https://github.com/MariaKVelcheva)
