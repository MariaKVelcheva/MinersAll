import re
from datetime import date

from django.core.exceptions import FieldDoesNotExist
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse, reverse_lazy

from minersAll.accounts.models import HealthUser

from minersAll.common.science_notes import READING_CELLS, READING_NOTES, SCIENCE_NOTES, SUMMARY_NOTES, ABOUT_SECTIONS
from minersAll.journal.interactions import SUPPLEMENT_INTERACTIONS
from minersAll.nutrients.models import Nutrient


class HomeViewTests(TestCase):

    url = reverse_lazy("home")

    def test_visitor_is_invited_to_sign_up(self):
        response = self.client.get(self.url)
        self.assertContains(response, reverse("signup"))

    def test_incomplete_profile_is_asked_to_finish_it(self):
        user = HealthUser.objects.create_user("kiara", "kiara@example.com", "Graphite-Chalk-26")
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertContains(response, "Complete your profile")

    def test_complete_profile_is_not_asked_again(self):
        user = HealthUser.objects.create_user(
            "kiara",
            "kiara@example.com",
            "Graphite-Chalk-26",
            date_of_birth=date(1992, 5, 5),
            sex="F",
            activity_level="moderate",
        )
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertNotContains(response, "Complete your profile")

    def test_gem_drawings_are_in_the_page_once(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'id="gem-full"', count=1)
        self.assertContains(response, 'id="gem-pick"', count=1)


class ScienceNotesTests(SimpleTestCase):

    def test_every_note_explains_a_real_user_field(self):
        for field in SCIENCE_NOTES:
            with self.subTest(field=field):
                try:
                    HealthUser._meta.get_field(field)
                except FieldDoesNotExist:
                    self.fail(f"'{field}' is not a field of HealthUser")

    def test_every_note_is_complete_and_sourced(self):
        for field, note in SCIENCE_NOTES.items():
            with self.subTest(field=field):
                for key in ("question", "text", "source", "url"):
                    self.assertTrue(note.get(key), f"missing '{key}'")
                self.assertTrue(note["url"].startswith("https://"))


class ReadingNotesTests(TestCase):

    def test_every_reading_note_belongs_to_a_real_nutrient_and_cell(self):
        codes = set(Nutrient.objects.values_list("code", flat=True))
        for code, cells in READING_NOTES.items():
            with self.subTest(code=code):
                self.assertIn(code, codes)
                self.assertLessEqual(set(cells), set(READING_CELLS))

    def test_every_reading_note_is_complete_and_sourced(self):
        for code, cells in READING_NOTES.items():
            for cell, note in cells.items():
                with self.subTest(code=code, cell=cell):
                    for key in ("question", "text", "source", "url"):
                        self.assertTrue(note.get(key), f"missing '{key}'")
                    self.assertTrue(note["url"].startswith("https://"))


class SummaryNotesTests(SimpleTestCase):

    def test_every_summary_note_is_complete_and_sourced(self):
        for slot, note in SUMMARY_NOTES.items():
            with self.subTest(slot=slot):
                for key in ("question", "text", "source", "url"):
                    self.assertTrue(note.get(key), f"missing '{key}'")
                self.assertTrue(note["url"].startswith("https://"))
                
                
class AboutNumbersTests(TestCase):

    url = reverse_lazy("about_numbers")

    def test_page_is_open_to_visitors_and_shows_every_note(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        for _title, notes in ABOUT_SECTIONS:
            for slot, note in notes.items():
                with self.subTest(slot=slot):
                    self.assertContains(response, note["question"])

    def test_every_about_note_is_complete_and_sourced(self):
        for _title, notes in ABOUT_SECTIONS:
            for slot, note in notes.items():
                with self.subTest(slot=slot):
                    for key in ("question", "text", "source", "url"):
                        self.assertTrue(note.get(key), f"missing '{key}'")
                    self.assertTrue(note["url"].startswith("https://"))

    def test_every_page_links_to_it_in_the_footer(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, f'href="{self.url}"')


class GemIdTests(SimpleTestCase):

    def test_every_gem_has_its_own_id(self):
        notes = list(SCIENCE_NOTES.values()) + list(SUMMARY_NOTES.values())
        notes += [note for cells in READING_NOTES.values() for note in cells.values()]
        notes += [note for _title, section in ABOUT_SECTIONS for note in section.values()]
        notes += SUPPLEMENT_INTERACTIONS
        ids = [note["id"] for note in notes]
        self.assertEqual(len(ids), len(set(ids)))

    def test_ids_come_from_keys_not_text(self):
        self.assertEqual(READING_NOTES["niacin"]["limit"]["id"], "niacin-limit")
        self.assertEqual(SUMMARY_NOTES["targets"]["id"], "summary-targets")


class ScienceNotePartialTests(SimpleTestCase):

    template = "common/partials/_science_note.html"
    note = {
        "id": "test-why",
        "question": "Why ask?",
        "text": "Because the tables differ.",
        "source": "EFSA",
        "url": "https://www.efsa.europa.eu/",
    }

    def test_note_renders_as_a_gem_with_its_source(self):
        html = render_to_string(self.template, {"note": self.note})
        self.assertIn('<details class="gem" data-gem-id="test-why">', html)
        self.assertIn("Why ask?", html)
        self.assertIn("Because the tables differ.", html)
        self.assertIn('href="https://www.efsa.europa.eu/"', html)

    def test_gem_uses_the_shared_drawings(self):
        html = render_to_string(self.template, {"note": self.note})
        self.assertIn('href="#gem-small"', html)
        self.assertIn('href="#gem-pick"', html)

    def test_missing_note_renders_nothing(self):
        html = render_to_string(self.template, {"note": None})
        self.assertEqual(html.strip(), "")

    def test_compact_gem_hides_the_question_until_opened(self):
        html = render_to_string(self.template, {"note": self.note, "compact": True})
        self.assertIn('<details class="gem gem--compact" data-gem-id="test-why">', html)
        self.assertIn('title="Why ask?"', html)
        self.assertIn('<span class="gem__question visually-hidden">Why ask?</span>', html)
        self.assertIn('<p class="gem__heading" aria-hidden="true">Why ask?</p>', html)


class PrivacyPageTests(TestCase):
    def test_visitors_can_read_it_and_every_page_links_to_it(self):
        self.assertEqual(self.client.get(reverse("privacy")).status_code, 200)
        self.assertContains(self.client.get(reverse("home")), reverse("privacy"))

    def test_the_medical_disclaimer_is_in_the_footer(self):
        self.assertContains(self.client.get(reverse("home")), "not medical advice")


class NoOutsideRequestsTests(TestCase):

    def test_pages_load_nothing_from_other_sites(self):
        html = self.client.get(reverse("home")).content.decode()
        for tag in re.findall(r"<(?:link|script|img)[^>]*>", html):
            with self.subTest(tag=tag):
                self.assertNotIn("//", tag)