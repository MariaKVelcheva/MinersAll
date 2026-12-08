from django.db.models import Case, IntegerField, Q, Value, When
from django.db.models.functions import Length

from minersAll.foods.models import Food

MIN_QUERY_LENGTH = 2
MAX_RESULTS = 20


def stem(word):
    word = word.lower()
    if len(word) <= 3:
        return word
    if word.endswith("ies"):
        return word[:-3]
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def search_foods(query):
    if len(query.strip()) < MIN_QUERY_LENGTH:
        return Food.objects.none()

    stems = [stem(word) for word in query.split()]
    foods = Food.objects.all()
    for part in stems:
        foods = foods.filter(Q(name_en__icontains=part) | Q(name_fr__icontains=part))

    return foods.annotate(
        starts_with_first_word=Case(
            When(name_en__istartswith=stems[0], then=Value(0)),
            default=Value(1),
            output_field=IntegerField(),
        ),
        name_length=Length("name_en"),
    ).order_by("starts_with_first_word", "name_length", "name_en")[:MAX_RESULTS]

