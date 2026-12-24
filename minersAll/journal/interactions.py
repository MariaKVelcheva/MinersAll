"""Pairs of nutrients that affect each other when both come from supplements.

Food isn't checked: calcium-rich cheese with iron-rich lentils is ordinary
eating, and flagging it would only be noise. Each pair shows as a gem on the
day's supplements panel, competing pairs first.
"""
from decimal import Decimal

from django.utils.translation import gettext_lazy as _

COMPETES = "competes"
HELPS = "helps"

SUPPLEMENT_INTERACTIONS = [
    {
        "id": "pair-calcium-iron",
        "kind": COMPETES,
        "nutrients": ("calcium", "iron"),
        # The day's supplements must give at least this much (nutrient's unit).
        "min_amounts": {},
        "question": _("Calcium and iron on the same day?"),
        "text": _(
            "Calcium might lower how much iron your body absorbs, though this "
            "isn't firmly established. Some experts suggest taking calcium and "
            "iron supplements at different times of the day."
        ),
        "source": _("NIH Office of Dietary Supplements, Iron fact sheet"),
        "url": "https://ods.od.nih.gov/factsheets/Iron-HealthProfessional/",
    },
    {
        "id": "pair-iron-zinc",
        "kind": COMPETES,
        "nutrients": ("iron", "zinc"),
        "min_amounts": {"iron": Decimal("25")},
        "question": _("Iron and zinc together?"),
        "text": _(
            "Taking 25 mg of iron or more at the same time as a zinc supplement "
            "can lower how much zinc you absorb, and your supplements today give "
            "at least that much iron. Taking them at different times avoids it. "
            "The iron added to fortified foods doesn't have this effect."
        ),
        "source": _("NIH Office of Dietary Supplements, Zinc fact sheet"),
        "url": "https://ods.od.nih.gov/factsheets/Zinc-HealthProfessional/",
    },
    {
        "id": "pair-vitamin_c-iron",
        "kind": HELPS,
        "nutrients": ("vitamin_c", "iron"),
        "min_amounts": {},
        "question": _("Vitamin C with iron?"),
        "text": _(
            "A good pairing: vitamin C helps your body absorb non-heme iron, the "
            "form in plant foods, fortified foods and iron supplements."
        ),
        "source": _("NIH Office of Dietary Supplements, Iron fact sheet"),
        "url": "https://ods.od.nih.gov/factsheets/Iron-HealthProfessional/",
    },
    {
        "id": "pair-vitamin_d-calcium",
        "kind": HELPS,
        "nutrients": ("vitamin_d", "calcium"),
        "min_amounts": {},
        "question": _("Vitamin D with calcium?"),
        "text": _(
            "A good pairing: vitamin D helps your gut absorb calcium, and "
            "together they help protect older adults' bones."
        ),
        "source": _("NIH Office of Dietary Supplements, Vitamin D fact sheet"),
        "url": "https://ods.od.nih.gov/factsheets/VitaminD-HealthProfessional/",
    },
]


def supplement_interactions(totals):
    """The pairs that apply to a day, from its NutrientTotal rows (no queries)."""
    taken = {total.nutrient.code: total.supplement_amount for total in totals if total.supplement_amount}
    found = [
        pair for pair in SUPPLEMENT_INTERACTIONS
        if all(code in taken for code in pair["nutrients"])
        and all(taken[code] >= amount for code, amount in pair["min_amounts"].items())
    ]
    # Competing pairs first: they're the ones that change what you do.
    return sorted(found, key=lambda pair: pair["kind"] != COMPETES)

