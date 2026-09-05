"""Regression cases for supported object grammar and false-positive prevention."""

import unittest

from odia.speech.commands import ObjectCommandParser


class CommandRegressionTests(unittest.TestCase):
    def setUp(self):
        self.parser = ObjectCommandParser().__enter__()

    def names(self, text):
        return [item.yolo_class for item in self.parser.extract(text)]

    def test_korean_substrings_do_not_become_objects(self):
        for text in (
            "책상을 찾아줘",
            "개발자",
            "소프트웨어",
            "양말",
            "새로운",
            "사람들",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.names(text), [])

    def test_particles_and_longer_object_names(self):
        for text, expected in (
            ("사람과 자전거를 찾아줘", ["person", "bicycle"]),
            ("얼룩말과 말", ["zebra", "horse"]),
            ("핸드백과 백팩", ["handbag", "backpack"]),
            ("책, 사람, 의자", ["book", "person", "chair"]),
        ):
            with self.subTest(text=text):
                self.assertEqual(self.names(text), expected)

    def test_negation_rejects_the_entire_command(self):
        for text in (
            "사람 말고 의자를 찾아줘",
            "사람은 찾지 마",
            "사람을 찾아주지 마",
            "사람을 찾아 주지 마세요",
            "사람 제외",
            "no person",
            "NO person",
            "don't find person",
            "find chair without person",
        ):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "negative commands"):
                    self.parser.extract(text)

    def test_mixed_languages_keep_first_occurrence_order(self):
        self.assertEqual(
            self.names("person, 자전거, 사람, bicycle"), ["person", "bicycle"]
        )
        self.assertEqual(self.names("cat person 고양이"), ["cat", "person"])

    def test_english_word_boundaries_and_empty_input(self):
        self.assertEqual(self.names("scarf cat"), ["cat"])
        self.assertEqual(self.names(""), [])
        self.assertEqual(self.names("unknown object"), [])

    def test_matching_does_not_require_recompilation_per_command(self):
        self.assertEqual(self.names("PERSON"), ["person"])
        self.assertEqual(self.names("person"), ["person"])

    def test_non_string_input_keeps_the_validation_error(self):
        for text in (None, 123, ["person"]):
            with self.subTest(text=text):
                with self.assertRaisesRegex(RuntimeError, "string 이 아닌 데이터"):
                    self.parser.extract(text)
