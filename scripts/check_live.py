"""Check the site from outside, the way a visitor gets it: through Cloudflare and the tunnel.

    uv run python scripts/check_live.py https://example.com
    uv run python scripts/check_live.py https://example.com --limits

--limits also types 11 wrong helper codes and asks 80 pages at once: this address cannot log in for
15 minutes. Run it on the server, then within 15 minutes and without a restart of the site run the
plain check on another computer. If its login is closed too, the site sees all visitors as one address.
"""

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

LOGIN = "/events/login"
ATTEMPTS = 11  # one more than views/events.py allows
FLOOD = 80  # twice the rate limiting rule of Cloudflare


class Stay(HTTPRedirectHandler):
    def redirect_request(self, *_args):
        return None  # a redirect is an answer to look at, not to follow


class Site:
    def __init__(self, base: str, headers: dict | None = None):
        self.base = base.rstrip("/")
        self.headers = {"User-Agent": "aktivup-check"} | (headers or {})  # Cloudflare may block Python-urllib
        self.opener = build_opener(Stay)

    def ask(self, path: str, form: dict | None = None, base: str = "", **headers) -> tuple[int, dict, str]:
        data = urlencode(form).encode() if form else None
        request = Request((base or self.base) + path, data, self.headers | headers)
        try:
            answer = self.opener.open(request, timeout=20)
        except HTTPError as error:
            answer = error
        with answer:
            return answer.status, answer.headers, answer.read().decode(errors="replace")

    def wrong_code(self, **headers) -> int:
        """The status after a wrong helper code: 200 is the form again, 429 means too many attempts."""
        _, sent, page = self.ask(LOGIN)
        form = {"csrf": re.search(r'name="csrf" value="([^"]+)"', page)[1], "code": "WRONG"}
        cookies = "; ".join(cookie.partition(";")[0] for cookie in sent.get_all("Set-Cookie"))
        return self.ask(LOGIN, form, Cookie=cookies, **headers)[0]


def moved(answer: tuple[int, dict, str], target: str) -> bool:
    status, headers, _ = answer
    return status in (301, 308) and headers.get("Location", "") == target


def checks(site: Site, limits: bool = False):
    """Yields what is checked and whether it is fine."""
    host = urlsplit(site.base).netloc
    status, _, text = site.ask("/healthz")
    yield "the site answers and can save a booking", (status, text) == (200, "ok\n")
    yield "http leads to https", moved(site.ask("/hikes", base=f"http://{host}"), f"https://{host}/hikes")
    if host.count(".") == 1:
        www = site.ask("/hikes", base=f"https://www.{host}")
        yield "www leads to the main address", moved(www, f"https://{host}/hikes")
    else:
        yield f"(www is not checked: {host} is not a main domain)", True
    status, headers, page = site.ask(LOGIN)  # always has a form, so a cookie too, even on an empty site
    yield (
        "AKTIVUP_PROXY=1 and nobody changes our https header",
        (headers.get_all("Strict-Transport-Security") == ["max-age=31536000"]),
    )
    cookies = headers.get_all("Set-Cookie") or [""]
    yield "cookies travel only over https", all("; Secure" in cookie for cookie in cookies)
    scripts = re.findall(r"<script[^>]*>", page)
    yield "Cloudflare adds no scripts", bool(scripts) and all('src="/static/' in tag for tag in scripts)
    if limits:
        # a new false address every time: only the last one, written by Cloudflare, may count
        answers = [site.wrong_code(**{"X-Forwarded-For": f"203.0.113.{n}"}) for n in range(ATTEMPTS)]
        yield "guessing codes stops, a false address does not help", (answers[0], answers[-1]) == (200, 429)
        with ThreadPoolExecutor(20) as visitors:  # the site itself never answers 429 here
            flood = [*visitors.map(lambda _: site.ask("/healthz")[0], range(FLOOD))]
        yield "Cloudflare stops a flood of requests", 429 in flood
    else:
        yield "login is open for this address", site.wrong_code() == 200


def main() -> int:
    match sys.argv[1:]:
        case [base] | [base, "--limits"] if base.startswith("https://"):
            fine = True
            try:
                for name, good in checks(Site(base), limits="--limits" in sys.argv):
                    print("OK  " if good else "FAIL", name, flush=True)
                    fine &= good
            except (URLError, TimeoutError) as error:
                print("FAIL no answer:", error)
                return 1
            return 0 if fine else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
