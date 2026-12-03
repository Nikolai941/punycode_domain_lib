import unittest

from punycode_domain_lib import (
    DecodeError,
    decode_domain,
    decode_label,
    is_ace_label,
)


class TestIsAceLabel(unittest.TestCase):
    def test_plain_label(self):
        self.assertFalse(is_ace_label("example"))

    def test_ace_prefix_lowercase(self):
        self.assertTrue(is_ace_label("xn--bcher-kva"))

    def test_ace_prefix_uppercase(self):
        self.assertTrue(is_ace_label("XN--BCHER-KVA"))

    def test_mixed_case_prefix(self):
        self.assertTrue(is_ace_label("Xn--bcher-kva"))

    def test_too_short(self):
        self.assertFalse(is_ace_label("xn-"))

    def test_empty(self):
        self.assertFalse(is_ace_label(""))

    def test_non_string(self):
        self.assertFalse(is_ace_label(None))


class TestDecodeLabel(unittest.TestCase):
    def test_plain_label_passthrough(self):
        self.assertEqual(decode_label("example"), "example")

    def test_known_ace_label(self):
        # bcher-kva is the RFC 3492 example for bücher.
        self.assertEqual(decode_label("xn--bcher-kva"), "bücher")

    def test_uppercase_ace_label(self):
        self.assertEqual(decode_label("XN--BCHER-KVA"), "bücher")

    def test_pure_basic_payload(self):
        # A label with no extended characters: the payload is empty after
        # the trailing delimiter, so the result is the basic part.
        self.assertEqual(decode_label("xn--abc-"), "abc")

    def test_cyrillic_label(self):
        self.assertEqual(decode_label("xn--80akhbyknj4f"), "испытание")

    def test_empty_payload_raises(self):
        with self.assertRaises(DecodeError):
            decode_label("xn--")

    def test_invalid_digit_raises(self):
        with self.assertRaises(DecodeError):
            decode_label("xn--bcher-kv!")

    def test_lone_digit_decodes(self):
        # A single digit with no terminator is a complete, valid
        # Punycode sequence: it encodes one code point.
        self.assertEqual(decode_label("xn--a"), "\x80")

    def test_non_string_raises(self):
        with self.assertRaises(DecodeError):
            decode_label(123)

    def test_decoded_label_too_long_raises(self):
        # 64 'a' characters exceeds the 63-octet DNS label limit.
        payload = "a" * 64 + "-"
        with self.assertRaises(DecodeError):
            decode_label("xn--" + payload)


class TestDecodeDomain(unittest.TestCase):
    def test_mixed_labels(self):
        self.assertEqual(
            decode_domain("xn--bcher-kva.example"),
            "bücher.example",
        )

    def test_all_ascii(self):
        self.assertEqual(decode_domain("example.org"), "example.org")

    def test_trailing_dot_preserved(self):
        self.assertEqual(decode_domain("example.org."), "example.org.")

    def test_empty_string(self):
        self.assertEqual(decode_domain(""), "")

    def test_empty_labels_preserved(self):
        # 'a..b' has an empty middle label; the DNS wire format permits it
        # and we pass it through rather than rejecting it.
        self.assertEqual(decode_domain("a..b"), "a..b")

    def test_invalid_label_propagates(self):
        with self.assertRaises(DecodeError):
            decode_domain("xn--!.example")

    def test_non_string_raises(self):
        with self.assertRaises(DecodeError):
            decode_domain(None)

    def test_multiple_ace_labels(self):
        self.assertEqual(
            decode_domain("xn--bcher-kva.xn--bcher-kva"),
            "bücher.bücher",
        )


if __name__ == "__main__":
    unittest.main()
