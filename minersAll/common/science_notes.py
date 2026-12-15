from __future__ import annotations

from typing import TypedDict

from django.utils.translation import gettext_lazy as _


class ScienceNote(TypedDict):
    question: str
    text: str
    source: str
    url: str


SCIENCE_NOTES: dict[str, ScienceNote] = {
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

