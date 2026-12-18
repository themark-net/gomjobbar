"""Niche remote-board catalog and read-only fetch (T-0024 / issue #24).

Seed lives in ``data/niche_job_boards.json``. Fetch is GET-only and only for a
board that already publishes a machine-readable public feed. Boards without
one fail closed — this module does not scrape HTML and does not submit.

How this can fail, and recovery:
- Catalog missing or not the v1 shape: stop. Restore the JSON from the repo.
  Do not invent boards at runtime.
- ``fetch.kind`` is ``none``: stop. Operator pastes one job URL into the
  existing ``job load --job-url`` / ``tailor --job-url`` path.
- HTTP error, non-JSON, or a Remotive payload whose ``job-count`` does not
  match ``jobs``: stop. Retry later or paste one URL. Do not fall through
  to an HTML scraper or a made-up listing.
- Someone points a feed at POST/apply: refuse before any request.
- A caller-supplied tier disagrees with the seed: the seed wins. Unknown and
  untiered boards do not get a boost. A missing catalog is a failed read
  (``platform_read=fail``), not a pass.
- Fit boost is +3 for tier S and +2 for tier A, and only when the unboosted
  score is already >= 50. A failed fit read keeps its score. The withheld
  points stay visible as ``platform_boost_withheld``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

CATALOG_NAME = "niche_job_boards.json"
TIERS = ("S", "A", "B", "C", "D")
# Documented in docs/modules/niche_sources.md. Tier B/C/D, untiered, unknown,
# and missing platforms are absent on purpose. Do not add a per-board bonus.
PLATFORM_BOOST = {"S": 3, "A": 2}
# Unboosted overall_score. A read below this does not receive the points,
# so the boost cannot carry a fail across the line.
FIT_READ_PASS_AT = 50
_APPLY_MARKERS = ("/apply", "auto-submit", "autosubmit", "method=post")


class NicheFetchError(RuntimeError):
    """Operate-or-FAIL. ``recovery`` is operator guidance, not a retry loop."""

    def __init__(self, message: str, recovery: str) -> None:
        super().__init__(message)
        self.recovery = recovery


def catalog_path() -> Path:
    return Path(__file__).resolve().parents[1] / "data" / CATALOG_NAME


def load_catalog(path: Path | None = None) -> dict[str, Any]:
    """Load the seeded catalog. Raises NicheFetchError if it cannot be trusted."""
    target = Path(path) if path is not None else catalog_path()
    if not target.is_file():
        raise NicheFetchError(
            f"niche catalog missing: {target}",
            "Restore data/niche_job_boards.json from the repo. Do not invent a board list.",
        )
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise NicheFetchError(
            f"niche catalog is not JSON: {exc}",
            "Restore data/niche_job_boards.json. Do not scrape a replacement list.",
        ) from exc
    if not isinstance(data, dict) or data.get("schema") != "niche-job-boards/v1":
        raise NicheFetchError(
            "niche catalog schema is not niche-job-boards/v1",
            "Refuse the file. Do not guess tiers.",
        )
    if data.get("auto_submit") is not False or data.get("hitl") is not True:
        raise NicheFetchError(
            "niche catalog must set hitl=true and auto_submit=false",
            "Fix the seed. Fetch must not submit applications (Decision 0006).",
        )
    boards = data.get("boards")
    if not isinstance(boards, list) or not boards:
        raise NicheFetchError(
            "niche catalog has no boards",
            "Restore the seed. An empty catalog is not a successful fetch.",
        )
    seen: set[str] = set()
    for board in boards:
        _validate_board(board)
        bid = board["id"]
        if bid in seen:
            raise NicheFetchError(
                f"duplicate board id {bid}",
                "Fix the seed before listing or fetching.",
            )
        seen.add(bid)
    return data


def select_boards(
    catalog: dict[str, Any],
    *,
    tier: str | None = None,
    board_id: str | None = None,
) -> list[dict[str, Any]]:
    boards: list[dict[str, Any]] = list(catalog["boards"])
    if board_id:
        boards = [b for b in boards if b["id"] == board_id]
        if not boards:
            raise NicheFetchError(
                f"unknown niche board {board_id!r}",
                "Run `gomjobbar discover --niche` and pass one of those ids. JobSpy is T-0025 and is not in this catalog.",
            )
    if tier:
        normalized = tier.upper()
        if normalized not in TIERS:
            raise NicheFetchError(
                f"unknown tier {tier!r}",
                f"Use one of {', '.join(TIERS)}. Untiered boards are listed only without --tier.",
            )
        boards = [b for b in boards if b.get("tier") == normalized]
    return boards


def catalog_board(board_id: str, catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the seed row for ``board_id``. Raises if the id is not in the file."""
    data = catalog if catalog is not None else load_catalog()
    for board in data["boards"]:
        if board.get("id") == board_id:
            return board
    raise NicheFetchError(
        f"unknown niche board {board_id!r}",
        "Run `gomjobbar discover --niche` and pass one of those ids. Do not invent a board.",
    )


def _platform_id(job: dict[str, Any]) -> str:
    for key in ("source_platform", "platform"):
        raw = job.get(key)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    return ""


def carry_catalog_onto_posting(
    job: dict[str, Any],
    *,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Copy ``source_platform`` and ``tier`` from the seed onto a niche posting.

    Qualifies when the posting already names a catalog id, or it is a Remotive
    fetch (``discovered_via=remotive_json``). A bare URL is not enough.

    The seed wins over a caller-supplied tier. An id that is not in the seed
    stays unknown (no invented tier). A catalog that cannot be read is
    ``platform_read=fail`` and is not turned into a pass.
    """
    out = dict(job)
    named = _platform_id(out)
    via = str(out.get("discovered_via") or "")
    if not named and via == "remotive_json":
        named = "remotive"
    if not named:
        out["source_platform"] = None
        out["tier"] = None
        out["platform_tier"] = None
        out["platform_read"] = "missing"
        out["platform_read_recovery"] = ""
        return out

    try:
        data = catalog if catalog is not None else load_catalog()
        if not isinstance(data, dict) or not isinstance(data.get("boards"), list):
            raise NicheFetchError(
                "niche catalog has no boards",
                "Restore data/niche_job_boards.json. Do not invent a board list.",
            )
        board = next((b for b in data["boards"] if isinstance(b, dict) and b.get("id") == named), None)
    except NicheFetchError as exc:
        out["source_platform"] = named
        out["tier"] = None
        out["platform_tier"] = None
        out["platform_read"] = "fail"
        out["platform_read_recovery"] = exc.recovery
        out["submitted"] = False
        return out

    if board is None:
        out["source_platform"] = named
        out["tier"] = None
        out["platform_tier"] = None
        out["platform_read"] = "unknown"
        out["platform_read_recovery"] = (
            "Run `gomjobbar discover --niche` and use one of those ids. Do not invent a tier."
        )
        out["submitted"] = False
        return out

    tier = board.get("tier")
    out["source_platform"] = board["id"]
    out["tier"] = tier
    out["platform_tier"] = tier
    out["platform_name"] = board.get("name") or ""
    out["platform_read"] = "untiered" if tier is None else "ok"
    out["platform_read_recovery"] = ""
    out["submitted"] = False
    return out


def apply_platform_boost(assessment: dict[str, Any], job: dict[str, Any]) -> dict[str, Any]:
    """Add the documented tier boost onto a finished fit assessment.

    The fit read is frozen from the unboosted score. Below ``FIT_READ_PASS_AT``
    the points are withheld, so a 49 cannot become a pass by adding +3.
    The numeric score is what ``synthesize_for_job`` already shares via
    ``assessment`` — do not add the boost a second time there.
    """
    stamped = carry_catalog_onto_posting(job)
    out = dict(assessment)
    raw = out.get("overall_score")
    # float() rejects None. Narrow first so pyright does not see Any | None.
    if raw is None:
        base_num = 0.0
        raw = 0
    else:
        try:
            base_num = float(raw)
        except (TypeError, ValueError):
            base_num = 0.0
            raw = 0
    fit_read = "pass" if base_num >= FIT_READ_PASS_AT else "fail"
    tier = stamped.get("tier")
    offered = 0
    if stamped.get("platform_read") == "ok" and isinstance(tier, str):
        offered = int(PLATFORM_BOOST.get(tier, 0))
    applied_num = 0.0
    if fit_read == "pass" and offered:
        applied_num = min(float(offered), max(0.0, 100.0 - base_num))
    withheld_num = float(offered) - applied_num
    if applied_num:
        boosted = base_num + applied_num
        if isinstance(raw, int) and boosted == int(boosted):
            out["overall_score"] = int(boosted)
        else:
            out["overall_score"] = round(boosted, 1)
    out["base_score"] = raw
    out["platform_boost"] = int(applied_num) if applied_num == int(applied_num) else round(applied_num, 1)
    out["platform_boost_withheld"] = (
        int(withheld_num) if withheld_num == int(withheld_num) else round(withheld_num, 1)
    )
    out["source_platform"] = stamped.get("source_platform")
    out["tier"] = stamped.get("tier")
    out["platform_read"] = stamped.get("platform_read")
    out["platform_read_recovery"] = stamped.get("platform_read_recovery") or ""
    out["fit_read"] = fit_read
    return out


def fetch_board(
    board: dict[str, Any],
    *,
    limit: int = 20,
    transport: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Read-only GET of one board's public feed. Never submits.

    ``transport(url, headers)`` is the HTTP boundary (tests pass a double).
    Default transport is ``requests.get`` only.
    """
    _validate_board(board)
    catalog = load_catalog()
    # Seed wins: a caller cannot swap this id's tier or feed URL.
    board = catalog_board(str(board["id"]), catalog)
    if limit < 1:
        raise NicheFetchError(
            "limit must be >= 1",
            "Pass a positive --limit. Nothing was fetched.",
        )
    spec = board["fetch"]
    kind = spec.get("kind")
    if kind == "none":
        raise NicheFetchError(
            f"{board['id']}: no public read-only feed. {spec.get('reason') or ''}".strip(),
            "Paste one job URL into `gomjobbar tailor --job-url` or `job load --job-url`. "
            "Do not add a scraper button or Playwright for this board in this slice.",
        )
    if kind != "remotive_json":
        raise NicheFetchError(
            f"{board['id']}: unsupported fetch kind {kind!r}",
            "Fail closed. Do not invent a parser.",
        )
    if str(spec.get("method") or "GET").upper() != "GET":
        raise NicheFetchError(
            f"{board['id']}: refusing non-GET fetch (would not be read-only)",
            "Decision 0006: never auto-submit. Remove the write method from the seed.",
        )
    feed_url = spec.get("feed_url") or ""
    if not isinstance(feed_url, str) or not feed_url.startswith("https://"):
        raise NicheFetchError(
            f"{board['id']}: feed_url must be https",
            "Fix the seed. Do not call a non-HTTPS or relative URL.",
        )
    lowered = feed_url.lower()
    if any(marker in lowered for marker in _APPLY_MARKERS):
        raise NicheFetchError(
            f"{board['id']}: feed URL looks like an apply/submit endpoint",
            "Refuse it. Fetch listings only; the operator submits by hand.",
        )

    url = _with_limit(feed_url, limit)
    headers = {
        "Accept": "application/json",
        "User-Agent": "gom-jabbar-niche-fetch/1 (read-only; HITL; no-submit)",
    }
    if transport is None:
        transport = _requests_get
    try:
        response = transport(url, headers)
        response.raise_for_status()
        raw = response.text
        final_url = str(getattr(response, "url", url) or url)
    except NicheFetchError:
        raise
    except Exception as exc:
        raise NicheFetchError(
            f"{board['id']}: fetch failed: {exc}",
            "Retry later, or paste one job URL. Do not fall through to an HTML scraper.",
        ) from exc
    if not final_url.startswith("https://"):
        raise NicheFetchError(
            f"{board['id']}: redirect left HTTPS ({final_url})",
            "Treat the feed as untrusted. Do not parse it.",
        )
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise NicheFetchError(
            f"{board['id']}: feed was not JSON ({exc})",
            "Operate-or-FAIL. Do not scrape the body as HTML.",
        ) from exc
    jobs = _jobs_from_remotive(board, payload, limit, catalog=catalog)
    return {
        "ok": True,
        "board_id": board["id"],
        "platform_name": board["name"],
        "tier": board.get("tier"),
        "jobs": jobs,
        "submitted": False,
        "auto_submit": False,
        "attribution": board.get("attribution") or "",
    }


def _jobs_from_remotive(
    board: dict[str, Any],
    payload: Any,
    limit: int,
    *,
    catalog: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise NicheFetchError(
            f"{board['id']}: payload missing jobs list (operate-or-FAIL)",
            "Treat the feed as down. Do not invent listings.",
        )
    declared = payload.get("job-count")
    raw_jobs = payload["jobs"]
    if not isinstance(declared, int) or declared != len(raw_jobs):
        raise NicheFetchError(
            f"{board['id']}: job-count {declared!r} != len(jobs) {len(raw_jobs)} (operate-or-FAIL)",
            "Do not trust a truncated feed. Retry, or paste a single job URL.",
        )
    parsed: list[dict[str, Any]] = []
    for item in raw_jobs:
        if not isinstance(item, dict):
            raise NicheFetchError(
                f"{board['id']}: job entry is not an object",
                "Do not skip bad rows silently.",
            )
        title = str(item.get("title") or "").strip()
        job_url = str(item.get("url") or "").strip()
        if not title or not job_url.startswith("https://"):
            raise NicheFetchError(
                f"{board['id']}: job missing title or https url",
                "Do not invent a listing.",
            )
        parsed.append(
            carry_catalog_onto_posting(
                {
                    "title": title,
                    "company": str(item.get("company_name") or "").strip(),
                    "url": job_url,
                    "description": str(item.get("description") or ""),
                    "source_platform": board["id"],
                    "platform_name": board["name"],
                    "source_url": job_url,
                    "discovered_via": "remotive_json",
                    "submitted": False,
                },
                catalog=catalog,
            )
        )
    return parsed[:limit]


def _validate_board(board: Any) -> None:
    if not isinstance(board, dict):
        raise NicheFetchError("board entry is not an object", "Fix the seed.")
    if not board.get("id") or not board.get("name") or not str(board.get("base_url") or "").startswith("https://"):
        raise NicheFetchError(
            "board missing id, name, or https base_url",
            "Fix the seed. Do not fetch it.",
        )
    tier = board.get("tier")
    if tier is not None and tier not in TIERS:
        raise NicheFetchError(
            f"{board.get('id')}: tier {tier!r} is not S/A/B/C/D or unset",
            "Fix the seed. Do not invent a tier.",
        )
    if board.get("auto_submit") is not False:
        raise NicheFetchError(
            f"{board.get('id')}: auto_submit must be false",
            "Decision 0006. Refuse the board.",
        )
    spec = board.get("fetch")
    if not isinstance(spec, dict):
        raise NicheFetchError(f"{board.get('id')}: missing fetch object", "Fix the seed.")


def _with_limit(feed_url: str, limit: int) -> str:
    parts = urlsplit(feed_url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["limit"] = str(int(limit))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _requests_get(url: str, headers: dict[str, str]) -> Any:
    import requests

    return requests.get(url, headers=headers, timeout=20)
