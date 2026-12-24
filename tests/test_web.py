"""Fetching: the client's name, other tries, and the token."""

import io
import unittest
import urllib.error
from unittest import mock

import helpers  # noqa: F401  (puts pipeline/ on the path)

import web
from errors import SourceError


class Response(io.BytesIO):
    headers = {"Last-Modified": "Mon, 21 Dec 2026 00:00:04 GMT"}


def refusal(code):
    return urllib.error.HTTPError("https://example.org", code, "no", {}, io.BytesIO(b""))


class Fetching(unittest.TestCase):
    def fetch(self, *outcomes, url="https://example.org/x"):
        with mock.patch("urllib.request.urlopen", side_effect=outcomes) as opened, mock.patch("time.sleep"):
            try:
                return web.fetch(url), opened
            except SourceError as error:
                return error, opened

    def test_the_body_and_the_headers(self):
        answer, _ = self.fetch(Response(b"abc"))
        self.assertEqual(answer.body, b"abc")
        self.assertEqual(answer.headers["Last-Modified"], "Mon, 21 Dec 2026 00:00:04 GMT")

    def test_the_client_name_is_all_that_is_told(self):
        _, opened = self.fetch(Response(b""))
        request = opened.call_args.args[0]
        self.assertEqual(request.headers, {"User-agent": "Tautisaa data build"})
        self.assertEqual(request.unredirected_hdrs, {})

    def test_another_try_after_a_passing_fault(self):
        answer, opened = self.fetch(refusal(503), TimeoutError(), Response(b"ok"))
        self.assertEqual(answer.body, b"ok")
        self.assertEqual(opened.call_count, 3)

    def test_three_faults_are_an_error(self):
        error, opened = self.fetch(refusal(503), refusal(503), refusal(503), Response(b"late"))
        self.assertIsInstance(error, SourceError)
        self.assertEqual(opened.call_count, 3)

    def test_a_plain_refusal_is_not_tried_again(self):
        # THL answers 403 to a query of the wrong shape; asking again does not help.
        error, opened = self.fetch(refusal(403), Response(b"late"))
        self.assertIsInstance(error, SourceError)
        self.assertEqual(opened.call_count, 1)


class Token(unittest.TestCase):
    def request(self, url, token):
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": token}):
            return web.request(url)

    def test_the_workflow_token_goes_only_to_the_github_api(self):
        self.assertEqual(self.request(web_api(), "abc").unredirected_hdrs, {"Authorization": "Bearer abc"})
        for url in ("https://raw.githubusercontent.com/x", "https://sampo.thl.fi/x", "https://api.github.com.example.org/x"):
            request = self.request(url, "abc")
            self.assertNotIn("Authorization", {**request.headers, **request.unredirected_hdrs})

    def test_no_token_no_header(self):
        self.assertEqual(self.request(web_api(), "").unredirected_hdrs, {})


def web_api():
    return "https://api.github.com/repos/turvanen/jatevedet/contents/data"


if __name__ == "__main__":
    unittest.main()
