"""Exercise 1C with two disposable fictional accounts; never print credentials/cookies."""

import argparse
import http.cookiejar
import json
import secrets
import ssl
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from urllib.parse import urlsplit


class Browser:
    def __init__(self, origin):
        self.origin = origin
        self.jar = http.cookiejar.CookieJar()
        context = ssl.create_default_context()
        context.check_hostname = True
        context.verify_mode = ssl.CERT_REQUIRED
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=context),
        )
        self.csrf = ""

    def request(self, route, method="GET", data=None, *, expected=200, headers=None, token=True):
        outgoing = {"Accept": "application/json"}
        if method != "GET":
            outgoing.update({"Content-Type": "application/json", "Origin": self.origin})
            if token:
                outgoing["X-CSRFToken"] = self.csrf
        outgoing.update(headers or {})
        request = urllib.request.Request(
            self.origin + "/api/auth/" + route + "/",
            method=method,
            headers=outgoing,
            data=None if data is None else json.dumps(data).encode(),
        )
        try:
            response = self.opener.open(request, timeout=120)
        except urllib.error.HTTPError as failure:
            response = failure
        with response:
            body = json.loads(response.read())
            assert response.status == expected, (route, response.status, expected)
            assert response.headers["Cache-Control"] == "no-store"
            return body, response.headers

    def bootstrap(self):
        self.csrf = self.request("csrf")[0]["csrf_token"]

    def cookie(self, name):
        return next(cookie for cookie in self.jar if cookie.name == name)

    def signed_in(self):
        return self.request("session")[0]["authenticated"]


def concurrent_logins(browsers, credentials):
    barrier = Barrier(2)

    def signin(index):
        browser = browsers[index]
        browser.bootstrap()
        barrier.wait(timeout=15)
        start = time.monotonic()
        browser.request("login", "POST", credentials[index])
        elapsed = time.monotonic() - start
        browser.bootstrap()
        assert browser.signed_in()
        return round(elapsed, 3)

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(signin, [0, 1]))


def check_cookies(browser):
    session = browser.cookie("sessionid")
    assert session.secure and session.has_nonstandard_attr("HttpOnly")
    assert session.get_nonstandard_attr("SameSite") == "Lax"
    assert 0 < session.expires - time.time() <= 43200
    assert browser.cookie("csrftoken").secure


def check_csrf(browser, credential):
    for action in ["signup", "login"]:
        browser.request(action, "POST", credential, token=False, expected=403)
    browser.bootstrap()
    browser.request("signup", "POST", credential, headers={"X-CSRFToken": "x" * 64}, expected=403)
    browser.request(
        "signup", "POST", credential, headers={"Origin": "https://evil.invalid"}, expected=403
    )


def check_spoofed_addresses(origin):
    browser = Browser(origin)
    browser.bootstrap()
    bogus = {"username": "probe_" + secrets.token_hex(6), "password": secrets.token_urlsafe(32)}
    for index in range(6):
        browser.request(
            "login",
            "POST",
            bogus,
            expected=401 if index < 4 else 429,
            headers={
                "X-Forwarded-For": f"198.51.100.{index + 1}",
                "CF-Connecting-IP": f"203.0.113.{index + 1}",
            },
        )


def run(origin):
    browsers = [Browser(origin), Browser(origin)]
    credentials = [
        {"username": "check_" + secrets.token_hex(6), "password": secrets.token_urlsafe(32)}
        for _ in range(2)
    ]
    created = []
    summary = {"origin": origin, "started_at": datetime.now(UTC).isoformat()}
    try:
        check_csrf(browsers[0], credentials[0])
        for browser, credential in zip(browsers, credentials, strict=True):
            browser.bootstrap()
            old_csrf = browser.cookie("csrftoken").value
            browser.request("signup", "POST", credential, expected=201)
            created.append((browser, credential))
            assert browser.cookie("csrftoken").value != old_csrf
            browser.bootstrap()
            assert browser.signed_in()
            browser.request("logout", "POST", {}, token=False, expected=403)
            browser.request("logout", "POST", {})
            assert not browser.signed_in()
        summary["concurrent_signin_seconds"] = concurrent_logins(browsers, credentials)
        for browser in browsers:
            if origin.startswith("https://"):
                check_cookies(browser)
        second_session = Browser(origin)
        second_session.bootstrap()
        second_session.request("login", "POST", credentials[0])
        browsers[0].request("change-password", "POST", {}, token=False, expected=403)
        browsers[0].request("account", "DELETE", {}, token=False, expected=403)
        replacement = secrets.token_urlsafe(32)
        browsers[0].request(
            "change-password",
            "POST",
            {"current_password": credentials[0]["password"], "password": replacement},
        )
        assert not browsers[0].signed_in() and not second_session.signed_in()
        credentials[0]["password"] = replacement
        browsers[0].bootstrap()
        browsers[0].request("login", "POST", credentials[0])
        browsers[0].bootstrap()
        assert browsers[1].signed_in()
        browsers[0].request(
            "account", "DELETE", {"current_password": replacement, "confirm": False}, expected=400
        )
        # Varying caller-supplied address headers must not evade the username/IP lockout.
        check_spoofed_addresses(origin)
        summary["checks"] = (
            "signup/logout/login, cookie flags, CSRF, password invalidation, "
            "isolation, spoof-resistant lockout"
        )
    finally:
        for browser, credential in created:
            browser.bootstrap()
            if not browser.signed_in():
                browser.request("login", "POST", credential)
                browser.bootstrap()
            browser.request(
                "account", "DELETE", {"current_password": credential["password"], "confirm": True}
            )
            assert not browser.signed_in()
        summary["disposable_accounts_deleted"] = len(created)
    summary["result"] = "PASS"
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    args = parser.parse_args()
    parsed = urlsplit(args.origin)
    if parsed.path or parsed.query or parsed.fragment or parsed.username:
        parser.error("Use an origin only")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}
    ):
        parser.error("HTTPS required except for localhost development")
    run(args.origin)
