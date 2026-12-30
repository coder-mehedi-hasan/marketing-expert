#!/usr/bin/env python3
"""Small client for the Podcast Index API.

Standard library only. Python 3.8+.

What it does:
  - Reads the key and the secret from PODCASTINDEX_API_KEY and PODCASTINDEX_API_SECRET.
  - Signs each request with the four headers that the API documentation describes (read 2026-12-30).
  - Waits between two calls and stops at a hard number of requests, a repeated request included.
  - Never puts the key, the secret or the signature into a message, an exception or a file.

The terms (version 2.0, read 2026-12-30) allow targeted lookups and bar pulling bulk data through the API. So there is no method
here that walks through ids or pages.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API_ROOT = "https://api.podcastindex.org/api/1.0"       # the API documentation
API_USER_AGENT = "outreach-podcast-shortlist/1.0"       # the terms ask for a name that identifies the application. No person, no address
KEY_VAR = "PODCASTINDEX_API_KEY"                        # the terms: credentials stay out of repositories
SECRET_VAR = "PODCASTINDEX_API_SECRET"
MAX_API_CALLS = 120         # requests in one run. This tool's choice: the terms publish no number
API_PAUSE = 1.0             # seconds between two calls. This tool's choice
API_TIMEOUT = 30.0          # seconds to wait for an answer. This tool's choice
RETRIES = 2                 # a server error or a network failure is tried again this often. This tool's choice
RETRY_WAIT = 2.0            # seconds before the first repeat, doubled for the second. This tool's choice
MAX_ANSWER_BYTES = 32 * 1024 * 1024     # read of one answer. This tool's choice
MAX_MESSAGE_CHARS = 300     # characters kept of a description that the API sends with an error. This tool's choice

SETUP_HINT = (f"No Podcast Index key found. Set {KEY_VAR} and {SECRET_VAR} in the shell that runs this command. A key is free: see "
              "references/api-key-setup.md. Feed addresses (--feed, --feeds-file, --feed-file) need no key.")


class MissingKey(Exception):
    """No usable key or secret."""


class BudgetExceeded(Exception):
    """The run has used all the calls it may make."""


class ApiError(Exception):
    """The API gave no usable answer. `status` is the HTTP status, or 0 when no answer came."""

    def __init__(self, status: int, message: str):
        super().__init__(f"The Podcast Index API {'answered ' + str(status) if status else 'gave no answer'}: {message}")
        self.status = status
        self.message = message

    def advice(self) -> str:
        """What to do next, in plain words."""
        if self.status == 401:
            return ("The key or the secret was rejected, or the clock of this computer is off: the documentation names a 3 minute window. Check both variables and "
                    "the clock.")
        if self.status == 429:
            return ("Probably a rate limit. The documentation does not list this status, and the size of the limits is not published. Run again later, with fewer "
                    "shows.")
        if self.status == 0:
            return "Check the network connection and run again."
        if self.status in (200, 400):
            return "The API did not accept this request. Check the words that were searched for."
        return "Run again later."


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect could carry the key to another host, so none is followed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PodcastIndex:
    """Thin client. `fetch` can be replaced in tests with a function(url, headers) -> (status, body_bytes)."""

    def __init__(self, key: str | None = None, secret: str | None = None, fetch=None, budget: int = MAX_API_CALLS, pause: float = API_PAUSE,
                 clock=time.time, sleep=time.sleep):
        self._key = (key if key is not None else os.environ.get(KEY_VAR, "")).strip()
        self._secret = (secret if secret is not None else os.environ.get(SECRET_VAR, "")).strip()
        if not self._key or not self._secret:
            raise MissingKey(SETUP_HINT)
        for name, value in ((KEY_VAR, self._key), (SECRET_VAR, self._secret)):
            if not re.fullmatch(r"[\x21-\x7e]+", value):
                raise MissingKey(f"{name} holds a space, a line break or a sign that this tool does not accept in a key. Copy it again. See references/api-key-setup.md.")
        self.budget, self.pause, self.clock, self.sleep = budget, pause, clock, sleep
        self.calls = 0
        self._fetch = fetch or self._send

    # -- one request -------------------------------------------------------

    def _headers(self) -> dict:
        moment = str(int(self.clock()))
        signature = hashlib.sha1((self._key + self._secret + moment).encode("utf-8")).hexdigest()
        return {"User-Agent": API_USER_AGENT, "X-Auth-Key": self._key, "X-Auth-Date": moment, "Authorization": signature}

    def _clean(self, text, headers: dict) -> str:
        """A text from outside, on one line and without anything secret in it."""
        text = str(text)
        for secret in (headers["Authorization"], self._secret, self._key):
            text = text.replace(secret, "[removed]")
        return " ".join(text.split())[:MAX_MESSAGE_CHARS]

    def _send(self, url: str, headers: dict) -> tuple[int, bytes]:
        """One GET, repeated twice after a server error or a network failure. Each repeat counts as a call."""
        opener = urllib.request.build_opener(_NoRedirect)
        for attempt in range(RETRIES + 1):
            try:
                with opener.open(urllib.request.Request(url, headers=headers, method="GET"), timeout=API_TIMEOUT) as answer:
                    return answer.status, answer.read(MAX_ANSWER_BYTES)
            except urllib.error.HTTPError as e:
                status = e.code
                try:
                    body = e.read(MAX_ANSWER_BYTES)
                except (OSError, http.client.HTTPException):
                    body = b""
            except (OSError, http.client.HTTPException):
                status, body = 0, b""
            if 0 < status < 500 or attempt == RETRIES or self.calls >= self.budget:
                break
            self.sleep(RETRY_WAIT * 2 ** attempt)
            self.calls += 1
        return status, body

    def get(self, path: str, flags: tuple = (), **params) -> dict:
        """One call. Raises BudgetExceeded before it would pass the budget, and ApiError when no usable answer came."""
        if self.calls >= self.budget:
            raise BudgetExceeded(f"The call budget of this run is used up: {self.calls} of {self.budget} calls.")
        if self.calls and self.pause > 0:
            self.sleep(self.pause)
        self.calls += 1
        url = f"{API_ROOT}{path}?" + "&".join([urllib.parse.urlencode(params)] + list(flags))
        headers = self._headers()
        try:
            status, body = self._fetch(url, headers)
        except (OSError, ValueError, http.client.HTTPException):
            # The text of the failure is left out: it could quote a header. "from None" keeps it out of a traceback too.
            raise ApiError(0, "the request failed") from None
        if not status:
            raise ApiError(0, "no connection, or it took too long")
        try:
            data = json.loads(body.decode("utf-8", "replace"))
        except (ValueError, RecursionError):
            data = None
        said = self._clean(data.get("description") or "", headers) if isinstance(data, dict) else ""
        if status != 200:
            raise ApiError(status, said or "no reason was given")
        if not isinstance(data, dict):
            raise ApiError(status, "the answer is not the JSON that the documentation describes")
        if str(data.get("status")).lower() != "true":
            raise ApiError(status, said or "the answer says that the request failed, and gives no reason")
        return data

    # -- the lookups this tool needs ------------------------------------------

    def search_byterm(self, q: str, max: int) -> dict:
        """Feeds whose title, author or owner matches."""
        return self.get("/search/byterm", ("fulltext",), q=q, max=max)

    def search_bytitle(self, q: str, max: int) -> dict:
        """Feeds whose title matches."""
        return self.get("/search/bytitle", ("fulltext",), q=q, max=max)

    def search_byperson(self, q: str, max: int) -> dict:
        """Episodes in which a person is mentioned."""
        return self.get("/search/byperson", ("fulltext",), q=q, max=max)

    def episodes_byfeedid(self, feed_id, max: int) -> dict:
        """The latest episodes of one feed, newest first."""
        return self.get("/episodes/byfeedid", ("fulltext",), id=feed_id, max=max)

    def podcast_byfeedid(self, feed_id) -> dict:
        """The facts about one feed."""
        return self.get("/podcasts/byfeedid", id=feed_id)

    def calls_line(self) -> str:
        return f"{self.calls} of {self.budget} calls to the Podcast Index API used."
