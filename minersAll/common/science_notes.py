from django.utils.translation import gettext_lazy as _

SCIENCE_NOTES = {
    "date_of_birth": {
        "question": _("Why your date of birth?"),
        "text": _(
            "Official nutrient tables are published by age group, because "
            "needs change across life. Storing your date of birth lets the "
            "app move you to the right group on its own as the years pass."
        ),
        "source": _("EFSA, Dietary Reference Values"),
        "url": "https://www.efsa.europa.eu/topics/topic/dietary-reference-values",
    },
    "sex": {
        "question": _("Why biological sex?"),
        "text": _(
            "Nutrient requirements vary with age and sex, so the European "
            "Food Safety Authority publishes separate reference values for "
            "women and men."
        ),
        "source": _("EFSA, Dietary Reference Values"),
        "url": "https://www.efsa.europa.eu/topics/topic/dietary-reference-values",
    },
    "activity_level": {
        "question": _("What is a PAL?"),
        "text": _(
            "Scientists measure activity as a Physical Activity Level (PAL): "
            "roughly how much energy you burn in a day compared with resting. "
            "EFSA uses a PAL of 1.6 for a moderately active lifestyle. It "
            "mainly changes your energy needs, not your vitamins and minerals."
        ),
        "source": _("EFSA, Dietary Reference Values for energy"),
        "url": "https://www.efsa.europa.eu/en/press/news/130110",
    },
    "extra_energy_kcal": {
        "question": _("What does extra energy change?"),
                "text": _(
            "Thiamin (B1) and niacin (B3) help your body turn food into energy, "
            "so EFSA sets them per megajoule of energy you use. Your activity "
            "level gives EFSA's estimate; if you know you burn more (heavy "
            "physical work, intense training), add it here. It raises those two "
            "targets only, and fibre under 18, which EFSA also sets per megajoule. "
            "Miner's All shows the energy you eat, but never as a goal to reach "
            "or stay under. Pregnancy and breastfeeding are already added for "
            "you, from EFSA's values."
        ),
        "source": _("EFSA, Dietary Reference Values: Summary report"),
        "url": "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    },
    "conditions": {
        "question": _("Why ask about life stages?"),
        "text": _(
            "Some needs change with life stage. Iron is a clear example: "
            "EFSA sets 16 mg a day for women before menopause, to cover "
            "menstrual losses, and the same 11 mg as men after menopause. "
            "During pregnancy and breastfeeding, iron stays at the "
            "premenopausal level, but other needs rise."
        ),
        "source": _("EFSA, Dietary Reference Values for iron"),
        "url": "https://www.efsa.europa.eu/en/efsajournal/pub/4254",
    },
    "show_high_gi_warnings": {
        "question": _("What counts as high GI?"),
        "text": _(
            "The glycemic index ranks carbohydrate foods by how quickly they "
            "raise blood sugar. A GI of 55 or less is low; 70 or more is high."
        ),
        "source": _("University of Sydney, Glycemic Index"),
        "url": "https://glycemicindex.com/about-gi",
    },
}


# Gems in the day page's readings table: by nutrient code, then by cell, at
# most one per cell. Each sits at the end of the line it explains: "eaten" on
# the lower-bound or data-note line, "target" after the target (or its note),
# "limit" after the last limit (or its note).
READING_CELLS = ("eaten", "target", "limit")

READING_NOTES = {
    "niacin": {
        "eaten": {
            "question": _("Why is niacin a lower bound?"),
            "text": _(
                "Your body also makes niacin from tryptophan, an amino acid in "
                "protein: about 60 mg of tryptophan gives 1 mg of niacin. That is "
                "why the target is in niacin equivalents (NE). Food tables list the "
                "niacin in food but not this extra, so your real intake is higher "
                "than shown."
            ),
            "source": _("EFSA, Dietary Reference Values for niacin"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/3759",
        },
        "limit": {
            "question": _("Why two limits for niacin?"),
            "text": _(
                "Niacin comes in two forms that act differently in large doses. "
                "Nicotinic acid widens blood vessels and causes flushing (hot, "
                "red, itchy skin) at fairly low doses, so its limit is far lower. "
                "Nicotinamide doesn't cause flushing. Both limits are about the "
                "forms added to supplements, so each is compared with your "
                "supplements of that form."
            ),
            "source": _("EFSA, Summary of Tolerable Upper Intake Levels"),
            "url": "https://www.efsa.europa.eu/sites/default/files/2024-05/ul-summary-report.pdf",
        },
    },
    "folate": {
        "target": {
            "question": _("Why does folic acid count extra?"),
            "text": _(
                "The target is in dietary folate equivalents (DFE). Folic acid, "
                "the form in supplements and fortified foods, is absorbed better "
                "than the folate in food, so each microgram counts as 1.7 µg DFE. "
                "Miner's All uses the same factor for methylfolate in supplements."
            ),
            "source": _("EFSA, Dietary Reference Values for folate"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/3893",
        },
        "limit": {
            "question": _("Why is the limit only on supplements?"),
            "text": _(
                "Large amounts of folic acid can hide a lack of vitamin B12: they "
                "correct the anaemia it causes while nerve damage can go on "
                "unnoticed. The limit covers folic acid and the methylfolate "
                "salts allowed in supplements, not the folate naturally in food. "
                "EFSA reviewed it in 2023 and kept it."
            ),
            "source": _("EFSA, Tolerable Upper Intake Level for folate"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/8353",
        },
    },
    "magnesium": {
        "limit": {
            "question": _("Why doesn't food magnesium count?"),
            "text": _(
                "The limit protects against diarrhoea, caused by magnesium salts "
                "such as magnesium oxide taken in supplements, water or fortified "
                "foods. Magnesium naturally in food hasn't been linked to it, so "
                "only your supplements are compared with the limit."
            ),
            "source": _("EFSA, Summary of Tolerable Upper Intake Levels"),
            "url": "https://www.efsa.europa.eu/sites/default/files/2024-05/ul-summary-report.pdf",
        },
    },
    "zinc": {
        "target": {
            "question": _("Why does zinc depend on phytate?"),
            "text": _(
                "Phytate, found in whole grains, legumes and nuts, binds zinc in "
                "the gut, so less of it is absorbed. EFSA gives four zinc targets "
                "for adults, for phytate intakes from 300 to 1200 mg a day. "
                "Miner's All uses the one for 600 mg, in the middle of that range. "
                "If most of your meals are whole grains and legumes, your real "
                "need is likely higher."
            ),
            "source": _("EFSA, Dietary Reference Values for zinc"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/3844",
        },
    },
    "sodium": {
        "target": {
            "question": _("What does safe and adequate mean?"),
            "text": _(
                "EFSA couldn't work out an exact sodium requirement, so it chose "
                "an intake it is confident is both enough and safe: 2 g a day for "
                "adults, linked to a lower risk of heart disease and stroke. That "
                "is 5 g of salt. Most European adults eat more."
            ),
            "source": _("EFSA, Dietary Reference Values for sodium"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/5778",
        },
    },
    "sugars": {
        "target": {
            "question": _("Why is there no target for sugars?"),
            "text": _(
                "In 2022, EFSA looked for a safe upper amount of sugars but "
                "couldn't set one. Its advice: keep added and free sugars "
                "(including honey, syrups and fruit juices) as low as possible in "
                "a nutritionally adequate diet. The number here is total sugars, "
                "which also counts the sugars naturally in fruit, vegetables and milk."
            ),
            "source": _("EFSA, Tolerable upper intake level for dietary sugars"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/7074",
        },
    },
    "vitamin_d": {
        "target": {
            "question": _("Why does the target assume little sun?"),
            "text": _(
                "Your skin makes vitamin D in sunlight. EFSA's target assumes "
                "you make almost none, so that it holds everywhere in Europe and "
                "in every season. With regular sun on your skin, you need less "
                "from food, and possibly none."
            ),
            "source": _("EFSA, Dietary Reference Values for vitamin D"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/4547",
        },
    },
    "vitamin_e": {
        "eaten": {
            "question": _("Which vitamin E counts?"),
            "text": _(
                "Vitamin E is a family of compounds, but EFSA counts only "
                "alpha-tocopherol, the form recognised as essential. CIQUAL "
                "measures alpha-tocopherol too, but for a few foods its value may "
                "include other forms, so your total could be slightly high."
            ),
            "source": _("EFSA, Dietary Reference Values for vitamin E"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/4149",
        },
    },
    "vitamin_a": {
        "limit": {
            "question": _("Why doesn't beta-carotene count?"),
            "text": _(
                "The limit is for preformed vitamin A (retinol), found in liver, "
                "fish oils and supplements. EFSA based it on the risk of birth "
                "defects, and it applies to all adults. Beta-carotene from plants "
                "is turned into vitamin A only as needed, so it isn't counted; "
                "EFSA advises taking it as a supplement only to meet vitamin A needs."
            ),
            "source": _("EFSA, Tolerable Upper Intake Level for vitamin A"),
            "url": "https://www.efsa.europa.eu/en/efsajournal/pub/8814",
        },
    },
}


# Gems below the day page's tables: they explain a term or a number that
# appears in many rows, so each is shown once instead of on every row.
SUMMARY_NOTES = {
    "targets": {
        "question": _("What do PRI, AI and RI mean?"),
        "text": _(
            "A PRI (population reference intake) is the amount that meets the "
            "needs of almost all healthy people. When the data are too thin for "
            "that, EFSA sets an AI (adequate intake) instead: an amount healthy "
            "people are seen to eat without signs of lacking anything. An AI is "
            "an informed estimate, so falling a little short of one says less "
            "than falling short of a PRI. An RI (reference intake range) is a "
            "range of shares of energy, used for carbohydrates and fat."
        ),
        "source": _("EFSA, Dietary Reference Values for nutrients: summary report"),
        "url": "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    },
    "safe_level": {
        "question": _("What is a safe level of intake?"),
        "text": _(
            "A UL marks the intake above which the risk of harm starts to rise. "
            "When the data are too thin to find that point, EFSA sets a safe "
            "level of intake instead: an amount it is confident does no harm. "
            "Going above a safe level doesn't necessarily mean a risk, but nobody "
            "can say where the risk begins. Iron and manganese have safe levels."
        ),
        "source": _("EFSA, Tolerable upper intake level for iron"),
        "url": "https://www.efsa.europa.eu/en/efsajournal/pub/8819",
    },
    "energy_need": {
        "question": _("Why do some targets follow your energy need?"),
        "text": _(
            "Thiamin (B1) and niacin (B3) work in turning food into energy, so "
            "EFSA sets their targets per megajoule (MJ) of energy you need: "
            "0.1 mg of thiamin and 1.6 mg of niacin per MJ. The more active you "
            "are, the higher they go. For teenagers, fibre works the same way, "
            "at 2 g per MJ."
        ),
        "source": _("EFSA, Dietary Reference Values for nutrients: summary report"),
        "url": "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    },
    "macro_shares": {
        "question": _("Why don't the shares add up to 100%?"),
        "text": _(
            "Only carbohydrates and fat show a share of energy, because EFSA's "
            "advice for them is a range of shares. Protein's target is in grams, "
            "based on body weight. The rest of your energy comes from protein, "
            "fibre and, if you drink it, alcohol. Energy is counted with the EU "
            "labelling factors: 17 kJ per gram of carbohydrate or protein, 37 for "
            "fat, 8 for fibre and 29 for alcohol."
        ),
        "source": _("EU Regulation 1169/2011 on food information, Annex XIV"),
        "url": "https://eur-lex.europa.eu/eli/reg/2011/1169/oj",
    },
}

