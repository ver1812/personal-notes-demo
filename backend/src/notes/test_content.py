import copy
import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .content import EMPTY_DOCUMENT, MAX_JSON_BYTES, encoded_size, valid_link, validate_content

FIXTURES = Path(__file__).resolve().parents[3] / "shared" / "editor-fixtures.json"


def document(text):
    return {
        "type": "doc",
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


class ContentContractTests(SimpleTestCase):
    def test_shared_editor_fixtures_and_default_match_server(self):
        fixtures = json.loads(FIXTURES.read_text())
        self.assertEqual(fixtures["empty_document"], EMPTY_DOCUMENT)
        for fixture in fixtures["valid"]:
            with self.subTest(name=fixture["name"]):
                original = copy.deepcopy(fixture["document"])
                canonical, text = validate_content(original)
                self.assertEqual(text, fixture["plain_text"])
                self.assertEqual(validate_content(canonical), (canonical, text))
                self.assertEqual(original, fixture["document"])
        for fixture in fixtures["invalid"]:
            with self.subTest(name=fixture["name"]), self.assertRaises(ValidationError):
                validate_content(fixture["document"])

    def test_text_character_and_node_limits_at_boundary(self):
        self.assertEqual(validate_content(document("x" * 10000))[1], "x" * 10000)
        with self.assertRaises(ValidationError):
            validate_content(document("x" * 10001))
        self.assertEqual(validate_content(document("🌿" * 10000))[1], "🌿" * 10000)
        valid = {"type": "doc", "content": [{"type": "paragraph"} for _ in range(1999)]}
        validate_content(valid)
        valid["content"].append({"type": "paragraph"})
        with self.assertRaises(ValidationError):
            validate_content(valid)

    def test_byte_limit_is_checked_on_input_and_canonical_document(self):
        value = document("Link")
        mark = {"type": "link", "attrs": {"href": "https://example.com/"}}
        value["content"][0]["content"][0]["marks"] = [mark]
        mark["attrs"]["href"] += "x" * (MAX_JSON_BYTES - encoded_size(value))
        self.assertEqual(encoded_size(value), MAX_JSON_BYTES)
        validate_content(value)
        mark["attrs"]["href"] += "x"
        with self.assertRaises(ValidationError):
            validate_content(value)

    def test_twenty_editor_levels_allowed_but_not_twenty_one(self):
        node = {"type": "paragraph"}
        for _ in range(9):
            node = {
                "type": "bulletList",
                "content": [{"type": "listItem", "content": [{"type": "paragraph"}, node]}],
            }
        value = {"type": "doc", "content": [node]}
        validate_content(value)
        deepest = node
        for _ in range(9):
            deepest = deepest["content"][0]["content"][1]
        deepest["content"] = [{"type": "text", "text": "Too deep"}]
        with self.assertRaises(ValidationError):
            validate_content(value)

    def test_malformed_values_remain_validation_errors(self):
        malformed = [None, [], {}, {"type": []}, document("\0"), document("\ud800")]
        for kind in [[], {}, None, "unsupported"]:
            value = document("text")
            value["content"][0]["content"][0]["marks"] = [{"type": kind}]
            malformed.append(value)
        duplicate = document("text")
        duplicate["content"][0]["content"][0]["marks"] = [{"type": "bold"}] * 2
        malformed.append(duplicate)
        for value in malformed:
            with self.subTest(value=repr(value)[:80]), self.assertRaises(ValidationError):
                validate_content(value)

    def test_absolute_links_and_deceptive_or_malformed_urls(self):
        for href in [
            "https://example.com/path?q=a&b=c",
            "http://localhost:8080/",
            "https://[2001:db8::1]/",
            "https://例え.テスト/記事",
        ]:
            with self.subTest(href=href):
                self.assertTrue(valid_link(href))
        for href in [
            "javascript:alert(1)",
            "//example.com",
            "/relative",
            "mailto:a@b.test",
            "https://user:secret@example.com",
            "https://example.com/a b",
            "https://example.com/\u200b",
            "https://example.com/\ud800",
            "https://example.com:99999/",
            "https://%65xample.com/",
            "https://[fe80::1%25eth0]/",
            "https://[v1.future]/",
            "https://bad_host/",
            "https://example.com\\evil",
        ]:
            with self.subTest(href=repr(href)):
                self.assertFalse(valid_link(href))
