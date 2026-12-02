"""Shared helpers for the ITAD scripts (18-24), ITAD_EXPANSION_RUNBOOK.md rules E1 and E2.

Every ITAD script calls check_key() first. The key is read from ~/.itad_key only and is sent
in the ITAD-API-Key request header (documented alternative to the `key` query parameter), so it
never appears in a URL, a log line, an exception or a command line. redact() is applied to every
string we log anyway, in case a response echoes it.

Rate limits (docs.isthereanydeal.com, API v2.11.0, read 20 Nov 2026): 1000 requests per 5-minute
window; HTTP 429 with Retry-After when exceeded. We stay well below that: one request at a time,
at most 1 request per second, honour Retry-After, wait 60 s on a 429 without it, and stop after
5 errors in a row.

Standard library only, like 01_download.py and 10_download_topsellers.py.
"""
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "https://api.isthereanydeal.com"
STEAM_SHOP = 61
KEY_FILE = Path("~/.itad_key").expanduser()
UA = "MGT634-course-project/1.0 (academic, non-commercial; urllib)"
MIN_INTERVAL = 1.0        # seconds between requests (E2)
WAIT_429 = 60             # seconds, when a 429 carries no Retry-After
MAX_CONSEC_ERRORS = 5     # E2: stop the run after 5 errors in a row
TEST_APPID = 620          # Portal 2

KEY_FAIL = "ITAD key missing or invalid"


class KeyError_(RuntimeError):
    """The key check failed: the caller must stop and report KEY_FAIL."""


class TooManyErrors(RuntimeError):
    pass


def log(msg, fh=None):
    line = "%s  %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    if fh:
        fh.write(line + "\n")
        fh.flush()


def rate_headers(h):
    """Rate-limit related response headers (never contain the key)."""
    return {k: v for k, v in h.items() if any(s in k.lower() for s in ("ratelimit", "rate-limit", "retry", "limit"))}


def _read_key():
    return KEY_FILE.read_text().strip()


def redact(s, key=None):
    """Remove the key from any string before it is logged or raised."""
    s = str(s)
    k = key
    if k is None:
        try:
            k = _read_key()
        except OSError:
            k = ""
    if k:
        s = s.replace(k, "REDACTED")
        s = s.replace(urllib.parse.quote(k), "REDACTED")
    return s


def key_file_status():
    """Step X0.1: file checks only (exists, regular, non-empty, mode 600). Never returns the key."""
    st = {"path": "~/.itad_key", "exists": KEY_FILE.exists()}
    if not st["exists"]:
        st["ok"], st["problem"] = False, "missing"
        return st
    info = os.stat(KEY_FILE)
    st["regular_file"] = stat.S_ISREG(info.st_mode)
    st["mode"] = oct(stat.S_IMODE(info.st_mode))[2:]
    st["key_length"] = len(_read_key()) if st["regular_file"] else 0
    if not st["regular_file"]:
        st["ok"], st["problem"] = False, "not a regular file"
    elif st["key_length"] == 0:
        st["ok"], st["problem"] = False, "empty"
    elif st["mode"] != "600":
        st["ok"], st["problem"] = False, "mode %s, expected 600 (not changed by us)" % st["mode"]
    else:
        st["ok"], st["problem"] = True, None
    return st


class Client:
    """Single-threaded, rate-limited ITAD client. Use only after check_key() has passed."""

    def __init__(self, min_interval=MIN_INTERVAL, logfh=None, timeout=60):
        self._key = _read_key()
        self.min_interval = max(float(min_interval), MIN_INTERVAL)   # never faster than 1/s
        self.logfh = logfh
        self.timeout = timeout
        self._last = 0.0
        self.consec_errors = 0
        self.n_requests = 0
        self.last_headers = {}

    def _wait_turn(self):
        dt = time.monotonic() - self._last
        if dt < self.min_interval:
            time.sleep(self.min_interval - dt)

    def _throttle_from_headers(self, headers):
        """Slow down if the server reports a nearly exhausted window."""
        h = {k.lower(): v for k, v in headers.items()}
        rem = h.get("x-ratelimit-remaining") or h.get("ratelimit-remaining")
        reset = h.get("x-ratelimit-reset") or h.get("ratelimit-reset")
        try:
            if rem is not None and int(float(rem)) <= 5 and reset is not None:
                r = float(reset)
                wait = r - time.time() if r > 1e9 else r      # epoch or seconds-until
                if 0 < wait <= 600:
                    log("rate-limit window nearly used (remaining=%s); sleeping %.0f s" % (rem, wait), self.logfh)
                    time.sleep(wait + 1)
        except ValueError:
            pass

    def request(self, method, path, params=None, body=None, tries=4):
        """Returns (status, parsed_json_or_None, headers). Raises KeyError_ on 401/403 and
        TooManyErrors after MAX_CONSEC_ERRORS consecutive failures. Other HTTP errors that
        survive the retries are returned as (status, None, headers)."""
        url = BASE + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
        data = None
        headers = {"ITAD-API-Key": self._key, "User-Agent": UA, "Accept": "application/json"}
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        wait = 5
        for k in range(tries):
            self._wait_turn()
            self._last = time.monotonic()
            self.n_requests += 1
            try:
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    raw = r.read()
                    self.last_headers = dict(r.headers.items())
                    self.consec_errors = 0
                    self._throttle_from_headers(r.headers)
                    return r.status, (json.loads(raw) if raw else None), self.last_headers
            except urllib.error.HTTPError as e:
                self.last_headers = dict(e.headers.items()) if e.headers else {}
                if e.code in (401, 403):
                    raise KeyError_("%s (HTTP %d on %s %s)" % (KEY_FAIL, e.code, method, redact(path, self._key)))
                self._count_error("HTTP %d on %s %s" % (e.code, method, redact(url, self._key)))
                if e.code == 429:
                    ra = self.last_headers.get("Retry-After") or self.last_headers.get("retry-after")
                    try:
                        s = float(ra)
                    except (TypeError, ValueError):
                        s = WAIT_429
                    self.n_429 = getattr(self, "n_429", 0) + 1
                    log("429 Too Many Requests after %d requests this run; waiting %.0f s; headers %s"
                        % (self.n_requests, s, redact(rate_headers(self.last_headers), self._key)), self.logfh)
                    time.sleep(s + 1)
                    continue
                if e.code in (500, 502, 503, 504) and k < tries - 1:
                    time.sleep(wait)
                    wait *= 2
                    continue
                return e.code, None, self.last_headers
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                self._count_error("network error on %s %s: %s" % (method, redact(url, self._key),
                                                                   redact(e, self._key)))
                if k < tries - 1:
                    time.sleep(wait)
                    wait *= 2
                    continue
                return None, None, {}
        return None, None, self.last_headers

    def _count_error(self, msg):
        self.consec_errors += 1
        log("error %d in a row: %s" % (self.consec_errors, msg), self.logfh)
        if self.consec_errors >= MAX_CONSEC_ERRORS:
            raise TooManyErrors("stopping: %d errors in a row (E2)" % self.consec_errors)


def check_key(logfh=None):
    """Step X0 key check. Returns (client, status_dict). On failure prints KEY_FAIL (or the
    status code) and exits; callers must not catch this."""
    st = key_file_status()
    if not st["ok"]:
        log("%s: key file %s" % (KEY_FAIL, st["problem"]), logfh)
        sys.exit(2)
    client = Client(logfh=logfh)
    try:
        code, js, _ = client.request("GET", "/games/lookup/v1", {"appid": TEST_APPID})
    except KeyError_ as e:
        log(str(e), logfh)
        sys.exit(2)
    except TooManyErrors as e:
        log("key check failed: %s" % e, logfh)
        sys.exit(3)
    st["test_request"] = "GET /games/lookup/v1?appid=%d" % TEST_APPID
    st["test_status"] = code
    if code != 200 or not isinstance(js, dict):
        log("key check failed: test request returned HTTP %s" % code, logfh)
        sys.exit(3)
    st["test_found"] = bool(js.get("found"))
    if not st["test_found"]:
        log("key check failed: HTTP 200 but appid %d not found" % TEST_APPID, logfh)
        sys.exit(3)
    st["test_game"] = {"id": js["game"]["id"], "title": js["game"].get("title"), "type": js["game"].get("type")}
    log("key check passed (HTTP 200, appid %d -> %s)" % (TEST_APPID, st["test_game"]["title"]), logfh)
    return client, st
