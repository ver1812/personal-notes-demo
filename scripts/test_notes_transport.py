"""Database-free tests for response decompression in the 2A acceptance client."""

import gzip
import json
import unittest
from email.message import Message
from types import SimpleNamespace

import brotli
from notes_check import load_brotli_decoder, note_request


class StubResponse:
    status = 200

    def __init__(self, payload, encoding):
        self.payload = payload
        self.headers = Message()
        self.headers["Cache-Control"] = "no-store, no-transform"
        self.headers["Content-Encoding"] = encoding

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class StubOpener:
    def __init__(self, response):
        self.response = response
        self.request = None

    def open(self, request, timeout):
        self.request = request
        return self.response


class NotesTransportTests(unittest.TestCase):
    def request_with(self, payload, encoding, decoder=None):
        opener = StubOpener(StubResponse(payload, encoding))
        browser = SimpleNamespace(
            origin="https://notes.example.test",
            csrf="csrf-test-token",
            opener=opener,
            brotli_decoder=decoder,
        )
        result = note_request(browser, "")
        return result, opener.request

    def test_gzip_response_decodes_before_json(self):
        body = {"notes": [{"id": "gzip-note"}]}
        payload = gzip.compress(json.dumps(body).encode())

        (decoded, _headers), request = self.request_with(payload, "gzip")

        self.assertEqual(decoded, body)
        self.assertIsNone(request.get_header("Accept-encoding"))

    def test_brotli_response_decodes_and_requests_brotli(self):
        body = {"notes": [{"id": "brotli-note"}]}
        encoded_json = json.dumps(body).encode()

        (decoded, _headers), request = self.request_with(
            brotli.compress(encoded_json), "br", load_brotli_decoder()
        )

        self.assertEqual(decoded, body)
        self.assertEqual(request.get_header("Accept-encoding"), "gzip, br")

    def test_unsupported_response_encoding_is_clear(self):
        with self.assertRaisesRegex(ValueError, "Unsupported Content-Encoding: compress"):
            self.request_with(b"payload", "compress")


if __name__ == "__main__":
    unittest.main()
