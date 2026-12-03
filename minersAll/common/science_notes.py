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
    "conditions": {
        "question": _("Why pregnancy and breastfeeding?"),
        "text": _(
            "Some needs rise during these life stages. For iodine, for "
            "example, EFSA sets an adequate intake of 150 µg a day for "
            "adults and 200 µg a day during pregnancy and breastfeeding."
        ),
        "source": _("EFSA, Dietary Reference Values for iodine"),
        "url": "https://efsa.onlinelibrary.wiley.com/doi/10.2903/j.efsa.2014.3660",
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
