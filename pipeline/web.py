"""Fetching, politely: at most four requests at a time and three tries each."""

import http.client
import os
import threading
import time
import urllib.error
import urllib.request
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor

from errors import SourceError

CLIENT = "Tautisaa data build"
AT_ONCE = 4
TRIES = 3
PAUSE = 5                       # seconds before the second try, twice that before the third
NO_USE_ASKING_AGAIN = {400, 401, 403, 404, 410}
GITHUB_API = "https://api.github.com/"

Answer = namedtuple("Answer", "body headers")
_turns = threading.Semaphore(AT_ONCE)


def request(url):
    asked = urllib.request.Request(url, headers={"User-Agent": CLIENT})
    # GitHub allows few requests without a token, and its own machines share an
    # address. The workflow hands its token over; no other host ever sees it.
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(GITHUB_API):
        asked.add_unredirected_header("Authorization", "Bearer " + token)
    return asked


def fetch(url):
    """The answer of an address, or a SourceError."""
    fault = None
    for attempt in range(TRIES):
        if attempt:
            time.sleep(PAUSE * attempt)
        try:
            with _turns, urllib.request.urlopen(request(url), timeout=90) as response:
                return Answer(response.read(), response.headers)
        except urllib.error.HTTPError as error:
            fault = f"status {error.code}"
            if error.code in NO_USE_ASKING_AGAIN:
                break
        except (OSError, http.client.HTTPException) as error:
            fault = repr(error)
    raise SourceError(f"{url} did not answer: {fault}")


def fetch_all(fetcher, urls):
    """The answers of several addresses, in the same order."""
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return list(pool.map(fetcher, urls))
