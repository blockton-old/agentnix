import json
import re
import ssl
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen
from agentnix.errors import StackError


class ReleaseQueryError(StackError):
    def __init__(self, message, *, fallback=False):
        super().__init__(message)
        self.fallback = fallback


def _request(url, *, method="GET", decode=True):
    if urlsplit(url).scheme != "https":
        raise StackError("Release sources must use HTTPS")
    host = urlsplit(url).hostname
    try:
        with urlopen(
            Request(url, method=method, headers={"User-Agent": "agentnix/0.1"}), timeout=30
        ) as response:
            return json.load(response) if decode else response.geturl()
    except HTTPError as exc:
        limited = exc.code == 429 or (
            exc.code == 403
            and (
                exc.headers.get("X-RateLimit-Remaining") == "0"
                or exc.headers.get("Retry-After") is not None
            )
        )
        if limited:
            reset = ""
            try:
                timestamp = int(exc.headers.get("X-RateLimit-Reset", ""))
                reset = (
                    " Reset: "
                    + datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                    + "."
                )
            except (ValueError, OverflowError, OSError):
                pass
            raise ReleaseQueryError(
                f"{host} rate limit exhausted (HTTP {exc.code}).{reset} Retry later or select an exact release version.",
                fallback=True,
            ) from exc
        raise ReleaseQueryError(
            f"{host} returned HTTP {exc.code} while looking up releases; check upstream availability and access.",
            fallback=exc.code in {403, 500, 502, 503, 504},
        ) from exc
    except URLError as exc:
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise ReleaseQueryError(
                f"TLS certificate verification failed for {host}; check SSL_CERT_FILE and your CA certificates."
            ) from exc
        raise ReleaseQueryError(
            f"Cannot connect to {host}; check DNS, proxy settings, and connectivity.", fallback=True
        ) from exc
    except (TimeoutError, ConnectionError) as exc:
        raise ReleaseQueryError(
            f"Connection to {host} timed out or was interrupted; retry when connectivity is restored.",
            fallback=True,
        ) from exc
    except (ValueError, UnicodeError) as exc:
        raise ReleaseQueryError(f"{host} returned invalid release metadata; retry later.") from exc


def fetch_json(url: str):
    return _request(url)


def _latest_stable(repository, prefix):
    # This official redirect does not consume the GitHub REST API quota.
    # Do not use it for previews: it cannot enumerate prerelease candidates.
    destination = _request(
        f"https://github.com/{repository}/releases/latest", method="HEAD", decode=False
    )
    parsed = urlsplit(destination)
    expected = f"/{repository}/releases/tag/"
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or not parsed.path.startswith(expected)
    ):
        raise ReleaseQueryError("GitHub did not redirect to a release in the requested repository")
    tag = unquote(parsed.path[len(expected) :])
    if not tag.startswith(prefix) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9.+_-]*", tag[len(prefix) :]
    ):
        raise ReleaseQueryError(
            "GitHub's latest release does not match the application's release tag format"
        )
    return {"version": tag[len(prefix) :], "tag": tag, "url": destination}


def release(
    repository: str, prefix: str, *, preview: bool = False, version: str | None = None
) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise StackError("Invalid release repository")
    if version:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_-]*", version):
            raise StackError("Invalid release version")
        tag = version if version.startswith(prefix) else prefix + version
        # Exact tags need no latest-release API lookup. Their source existence,
        # hashes, dependencies and startup are verified by the staged build.
        return {
            "version": tag[len(prefix) :],
            "tag": tag,
            "url": f"https://github.com/{repository}/releases/tag/{tag}",
        }
    try:
        candidates = fetch_json(f"https://api.github.com/repos/{repository}/releases?per_page=100")
    except ReleaseQueryError as exc:
        if preview or not exc.fallback:
            raise
        try:
            return _latest_stable(repository, prefix)
        except ReleaseQueryError as fallback_error:
            raise ReleaseQueryError(
                f"{exc} Stable-release fallback also failed: {fallback_error}"
            ) from fallback_error
    if not isinstance(candidates, list):
        raise ReleaseQueryError("GitHub returned an invalid release list")
    for value in candidates:
        if not isinstance(value, dict) or not isinstance(value.get("tag_name"), str):
            raise ReleaseQueryError("GitHub returned an invalid release entry")
        tag = value["tag_name"]
        if (
            not value.get("draft")
            and (preview or not value.get("prerelease"))
            and tag.startswith(prefix)
        ):
            return {
                "version": tag[len(prefix) :],
                "tag": tag,
                "url": f"https://github.com/{repository}/releases/tag/{tag}",
            }
    raise StackError(f"No matching {'preview' if preview else 'stable'} release for {repository}")
