import io
import json
import ssl
from email.message import Message
from urllib.error import HTTPError, URLError
import pytest
from agentnix.sources import github


class Response(io.BytesIO):
    def __init__(self, value=None, url="https://github.com/owner/repo/releases/tag/v2.0.0"):
        super().__init__(json.dumps(value).encode())
        self.url = url

    def geturl(self):
        return self.url


def limited():
    headers = Message()
    headers["X-RateLimit-Remaining"] = "0"
    headers["X-RateLimit-Reset"] = "1800000000"
    return HTTPError("https://api.github.com", 403, "Forbidden", headers, None)


def test_rate_limited_api_uses_official_stable_redirect(monkeypatch):
    requests = []

    def request(req, **kwargs):
        requests.append(req)
        if req.full_url.startswith("https://api.github.com/"):
            raise limited()
        return Response()

    monkeypatch.setattr(github, "urlopen", request)
    assert github.release("owner/repo", "v")["version"] == "2.0.0"
    assert requests[1].full_url == "https://github.com/owner/repo/releases/latest"
    assert requests[1].get_method() == "HEAD"
    assert all(req.get_header("Authorization") is None for req in requests)


def test_preview_never_falls_back_to_stable(monkeypatch):
    requests = []

    def request(req, **kwargs):
        requests.append(req)
        raise limited()

    monkeypatch.setattr(github, "urlopen", request)
    with pytest.raises(github.ReleaseQueryError, match="rate limit exhausted"):
        github.release("owner/repo", "v", preview=True)
    assert len(requests) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/owner/repo/releases/tag/v2.0.0",
        "https://github.com/another/repo/releases/tag/v2.0.0",
        "https://github.com/owner/repo/releases",
        "https://github.com/owner/repo/releases/tag/other-2.0.0",
    ],
)
def test_unexpected_redirects_are_rejected(monkeypatch, url):
    monkeypatch.setattr(github, "urlopen", lambda *a, **k: Response(url=url))
    with pytest.raises(github.ReleaseQueryError):
        github._latest_stable("owner/repo", "v")


@pytest.mark.parametrize(
    "error,message",
    [
        (limited(), "rate limit exhausted"),
        (
            URLError(ssl.SSLCertVerificationError("private detail")),
            "TLS certificate verification failed",
        ),
        (URLError("private proxy detail"), "Cannot connect"),
        (TimeoutError("private detail"), "timed out"),
    ],
)
def test_diagnostics_are_specific_without_leaking_response_details(monkeypatch, error, message):
    def request(*args, **kwargs):
        raise error

    monkeypatch.setattr(github, "urlopen", request)
    with pytest.raises(github.ReleaseQueryError, match=message) as caught:
        github.fetch_json("https://api.github.com/repos/owner/repo/releases?secret=private")
    assert "private" not in str(caught.value)


def test_malformed_api_response_is_actionable(monkeypatch):
    monkeypatch.setattr(github, "urlopen", lambda *a, **k: Response({"unexpected": True}))
    with pytest.raises(github.ReleaseQueryError, match="invalid release list"):
        github.release("owner/repo", "v")


def test_explicit_version_does_not_query_api(monkeypatch):
    def request(*a, **k):
        raise AssertionError("Network must not be used for an explicit version")

    monkeypatch.setattr(github, "urlopen", request)
    assert github.release("owner/repo", "v", version="2.0.0")["tag"] == "v2.0.0"


def test_scoped_kimi_release_redirect(monkeypatch):
    url = "https://github.com/MoonshotAI/kimi-code/releases/tag/%40moonshot-ai%2Fkimi-code%402.8.1"
    monkeypatch.setattr(github, "urlopen", lambda *a, **k: Response(url=url))
    value = github._latest_stable("MoonshotAI/kimi-code", "@moonshot-ai/kimi-code@")
    assert value["version"] == "2.8.1"
    assert value["tag"] == "@moonshot-ai/kimi-code@2.8.1"
