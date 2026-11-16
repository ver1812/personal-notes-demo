"""Exercise the 2A private-notes API with two disposable fictional accounts."""

import argparse
import gzip
import importlib
import json
import secrets
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode, urlsplit

from account_check import Browser


def load_brotli_decoder():
    try:
        brotli = importlib.import_module("brotli")
    except ImportError as failure:
        raise RuntimeError(
            "--brotli requires the pinned Brotli dev dependency; install the project dev group"
        ) from failure
    return brotli.decompress


def decode_payload(raw, content_encoding, brotli_decoder=None):
    encoding = (content_encoding or "identity").strip().lower()
    if encoding in {"", "identity"}:
        return raw
    if encoding == "gzip":
        return gzip.decompress(raw)
    if encoding == "br":
        if brotli_decoder is None:
            raise RuntimeError(
                "Received Brotli content without a decoder; install the pinned dev dependency "
                "and rerun with --brotli"
            )
        return brotli_decoder(raw)
    raise ValueError(f"Unsupported Content-Encoding: {encoding}")


def note_request(browser, path, method="GET", data=None, *, expected=200, headers=None):
    route, separator, query = path.partition("?")
    route = route.strip("/")
    url_path = f"{route}/" if route else ""
    if separator:
        url_path += "?" + query
    outgoing = {"Accept": "application/json"}
    if getattr(browser, "brotli_decoder", None) is not None:
        outgoing["Accept-Encoding"] = "gzip, br"
    if method != "GET":
        outgoing.update(
            {
                "Content-Type": "application/json",
                "Origin": browser.origin,
                "X-CSRFToken": browser.csrf,
            }
        )
    outgoing.update(headers or {})
    request = urllib.request.Request(
        browser.origin + "/api/notes/" + url_path,
        method=method,
        headers=outgoing,
        data=None if data is None else json.dumps(data).encode(),
    )
    try:
        response = browser.opener.open(request, timeout=60)
    except urllib.error.HTTPError as failure:
        response = failure
    with response:
        raw = decode_payload(
            response.read(),
            response.headers.get("Content-Encoding", "identity"),
            getattr(browser, "brotli_decoder", None),
        )
        try:
            body = json.loads(raw) if raw else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise AssertionError("API returned a non-JSON response") from None
        if response.status != expected:
            raise AssertionError(
                f"{method} notes endpoint returned {response.status}; expected {expected}"
            )
        directives = {part.strip() for part in response.headers.get("Cache-Control", "").split(",")}
        if not {"no-store", "no-transform"} <= directives:
            raise AssertionError("Notes response must prohibit caching and transformation")
        return body, response.headers


def pass_stage(name):
    print(f"PASS {name}", flush=True)


def create_accounts(origin, created):
    browsers = [Browser(origin), Browser(origin)]
    credentials = [
        {"username": "notecheck_" + secrets.token_hex(6), "password": secrets.token_urlsafe(32)}
        for _ in range(2)
    ]
    for browser, credential in zip(browsers, credentials, strict=True):
        browser.bootstrap()
        browser.request("signup", "POST", credential, expected=201)
        created.append((browser, credential))
        browser.bootstrap()
        assert browser.signed_in()
    pass_stage("two disposable accounts signed in")
    return browsers


def cleanup_accounts(created):
    cleanup_errors = []
    for browser, credential in created:
        try:
            browser.bootstrap()
            if not browser.signed_in():
                browser.request("login", "POST", credential)
                browser.bootstrap()
            browser.request(
                "account",
                "DELETE",
                {"current_password": credential["password"], "confirm": True},
            )
        except Exception as failure:
            cleanup_errors.append(type(failure).__name__)
    return cleanup_errors


def check_note_access(browser, other, marker):
    formatted = {
        "type": "doc",
        "content": [
            {
                "type": "paragraph",
                "content": [
                    {"type": "text", "text": "Bold ", "marks": [{"type": "bold"}]},
                    {"type": "text", "text": "A" * 200},
                    {"type": "text", "text": marker},
                    {
                        "type": "text",
                        "text": " link",
                        "marks": [{"type": "link", "attrs": {"href": "https://example.com/"}}],
                    },
                ],
            },
            {
                "type": "heading",
                "attrs": {"level": 2},
                "content": [{"type": "text", "text": "Formatted heading"}],
            },
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [{"type": "text", "text": "List item"}],
                            }
                        ],
                    }
                ],
            },
        ],
    }
    created_note, created_headers = note_request(
        browser, "", "POST", {"title": "2A acceptance", "content": formatted}, expected=201
    )
    note_id = created_note.get("id")
    etag = created_headers.get("ETag")
    assert note_id and etag and etag.startswith('"') and etag.endswith('"')
    detail, detail_headers = note_request(browser, f"{note_id}")
    assert detail.get("content") == formatted
    assert detail_headers.get("ETag") == etag
    pass_stage("formatted note created and retrieved with strong ETag")

    listing, _ = note_request(browser, "")
    rows = listing.get("notes")
    assert isinstance(rows, list) and any(row.get("id") == note_id for row in rows)
    row = next(row for row in rows if row.get("id") == note_id)
    assert not {"content", "plaintext", "plain_text", "body"}.intersection(row)
    assert marker not in json.dumps(row)
    searched, _ = note_request(browser, "?" + urlencode({"q": marker}))
    assert any(item.get("id") == note_id for item in searched.get("notes", []))
    pass_stage("list summaries omit body and search matches body text")

    other_list, _ = note_request(other, "")
    assert all(row.get("id") != note_id for row in other_list.get("notes", []))
    other_search, _ = note_request(other, "?" + urlencode({"q": marker}))
    assert all(row.get("id") != note_id for row in other_search.get("notes", []))
    note_request(other, note_id, expected=404)
    note_request(other, note_id, "PATCH", {"title": "intrusion"}, expected=404)
    pass_stage("other account cannot list, search, read, or patch note")

    invalid_javascript = json.loads(json.dumps(formatted))
    invalid_javascript["content"][0]["content"][3]["marks"][0]["attrs"]["href"] = (
        "javascript:alert(1)"
    )
    invalid_shape = {
        "type": "doc",
        "content": [{"type": "image", "attrs": {"src": "https://example.com/x"}}],
    }
    ids_before = {row.get("id") for row in listing.get("notes", [])}
    for invalid in (invalid_javascript, invalid_shape):
        note_request(browser, "", "POST", {"title": "invalid", "content": invalid}, expected=400)
    note_request(
        browser,
        note_id,
        "PATCH",
        {"title": "invalid", "content": invalid_javascript},
        expected=400,
        headers={"If-Match": etag},
    )
    notes_after, _ = note_request(browser, "")
    ids_after = {row.get("id") for row in notes_after.get("notes", [])}
    assert ids_after == ids_before
    unchanged_detail, unchanged_detail_headers = note_request(browser, note_id)
    assert unchanged_detail.get("content") == formatted
    assert unchanged_detail_headers.get("ETag") == etag
    pass_stage("unsafe link and unsupported editor shape rejected without persistence")

    note_request(browser, note_id, "PATCH", {"title": "missing precondition"}, expected=428)
    unchanged, unchanged_headers = note_request(browser, note_id)
    assert unchanged.get("title") == "2A acceptance" and unchanged_headers.get("ETag") == etag
    pass_stage("missing If-Match rejected without changing note")
    check_race(browser, note_id, etag)


def check_race(browser, note_id, etag):
    barrier = threading.Barrier(2)

    def race(index):
        barrier.wait(timeout=15)
        try:
            _, headers = note_request(
                browser,
                note_id,
                "PATCH",
                {"title": f"race-{index}"},
                headers={"If-Match": etag},
            )
            return 200, headers.get("ETag")
        except AssertionError as failure:
            message = str(failure)
            if "returned 412" in message:
                return 412, None
            raise

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(race, (0, 1)))
    statuses = sorted(status for status, _ in outcomes)
    assert statuses == [200, 412], f"same-ETag race statuses were {statuses}"
    winning_etag = next(tag for status, tag in outcomes if status == 200)
    assert winning_etag and winning_etag != etag
    saved, saved_headers = note_request(browser, note_id)
    assert saved.get("title") in {"race-0", "race-1"}
    assert saved_headers.get("ETag") == winning_etag
    pass_stage("same-ETag race produced one save and one conflict; winner persisted")


def run(origin, brotli_decoder=None):
    created = []
    try:
        browsers = create_accounts(origin, created)
        for browser in browsers:
            browser.brotli_decoder = brotli_decoder
        check_note_access(browsers[0], browsers[1], "private-probe-" + secrets.token_hex(8))
    finally:
        original_failure = sys.exc_info()[0] is not None
        cleanup_errors = cleanup_accounts(created)
        if cleanup_errors:
            print(
                f"CLEANUP ERROR: account deletion failed for {len(cleanup_errors)} account(s)",
                flush=True,
            )
            if not original_failure:
                raise RuntimeError("Disposable-account cleanup incomplete")
    print("PASS cleanup: all created accounts deleted (notes cascade)")
    print("PASS 2A API acceptance complete; UI acceptance remains for 2B")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="HTTPS origin, or localhost HTTP for development")
    parser.add_argument(
        "--brotli", action="store_true", help="request gzip/Brotli responses for notes endpoints"
    )
    args = parser.parse_args()
    parsed = urlsplit(args.origin)
    if parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
        parser.error("Use an origin only")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        parser.error("HTTPS required except for localhost development")
    decoder = load_brotli_decoder() if args.brotli else None
    run(args.origin, decoder)
