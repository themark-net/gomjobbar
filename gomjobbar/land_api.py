"""Thin land API + capture PWA (Phase I / Decision 0021).

Phone is a land modality into the Phase G CaptureItem store — not a second
nav world. Token-gated POST /land (JSON fixture or PWA). Unauthenticated
requests FAIL auth and do not create CaptureItems. Same persistence as
Streamlit drop / CLI `capture land`.

Client choice: PWA (default). Native companion is allowed only if device
media capture blocks dogfood; it must post the same contract.
"""

from __future__ import annotations

import base64
import json
import mimetypes
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import capture as capture_mod
from .db import ExperienceJournalDB

MOBILE_DIR = Path(__file__).resolve().parent / "mobile"
BROWSER_DIR = Path(__file__).resolve().parent / "browser"
MAX_LAND_BYTES = 20 * 1024 * 1024
PEEK_LIMIT = 8

PHONE_PRIMARY_NAV: tuple[str, ...] = ()
FORBIDDEN_PHONE_NAV = ("jobs", "fit", "tailor", "handoff", "packs", "asks")

LAND_PASS_CAPTION = capture_mod.LAND_PASS_CAPTION
QUEUED_COPY = capture_mod.QUEUED_COPY
FAIL_AUTH_COPY = capture_mod.FAIL_AUTH_COPY
FAIL_AUTH_NEXT = capture_mod.FAIL_AUTH_NEXT
FAIL_UNPAIRED_COPY = "FAIL auth — unpaired. No land token on host."
FAIL_UNPAIRED_NEXT = "set GOMJOBBAR_LAND_TOKEN and paste it in PWA pair settings."
PROBE_DEDUPE_KEY = "__land_probe__"


@dataclass
class LandContext:
    db: ExperienceJournalDB
    user_key: str
    token: str


def _json_bytes(payload: dict[str, Any], status: int = 200) -> tuple[int, dict[str, str], bytes]:
    body = json.dumps(payload, default=str).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
    }
    return status, headers, body


def _cors(headers: dict[str, str]) -> dict[str, str]:
    out = dict(headers)
    out["Access-Control-Allow-Origin"] = "*"
    out["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Jobbar-Token"
    out["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return out


def extract_token(headers: dict[str, str], query: dict[str, str] | None = None) -> str:
    auth = (headers.get("Authorization") or headers.get("authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    header_token = (headers.get("X-Jobbar-Token") or headers.get("x-jobbar-token") or "").strip()
    if header_token:
        return header_token
    if query:
        return str(query.get("token") or "").strip()
    return ""


def check_auth(configured: str, provided: str) -> dict[str, Any]:
    token = (configured or "").strip()
    got = (provided or "").strip()
    if not token:
        return {
            "ok": False,
            "error": FAIL_UNPAIRED_COPY,
            "next": FAIL_UNPAIRED_NEXT,
            "landed": False,
        }
    if not got or got != token:
        return {
            "ok": False,
            "error": FAIL_AUTH_COPY,
            "next": FAIL_AUTH_NEXT,
            "landed": False,
        }
    return {"ok": True}


def land_endpoint_status(
    token: str | None,
    db_path: str | None,
    *,
    authed: bool | None = None,
) -> dict[str, Any]:
    """READY only when a token is paired and user-space home is writable."""
    if not (token or "").strip():
        return {
            "ok": False,
            "status": "FAIL",
            "detail": "unpaired — no land token",
            "next": FAIL_UNPAIRED_NEXT,
            "auth": "FAIL",
        }
    home = capture_mod.home_status(db_path)
    if not home.get("ok"):
        return {
            "ok": False,
            "status": "FAIL",
            "detail": str(home.get("detail") or "journal/store unwritable"),
            "next": str(home.get("next") or capture_mod.FAIL_HOME_NEXT),
            "auth": "READY" if authed else "REVIEW",
            "home": home,
        }
    if authed is False:
        return {
            "ok": False,
            "status": "FAIL",
            "detail": FAIL_AUTH_COPY,
            "next": FAIL_AUTH_NEXT,
            "auth": "FAIL",
            "home": home,
        }
    return {
        "ok": True,
        "status": "READY",
        "detail": "land accepting captures",
        "next": "",
        "auth": "READY" if authed else "REVIEW",
        "home": home,
    }


def probe_land(db: ExperienceJournalDB, user_key: str) -> dict[str, Any]:
    """Operate-or-FAIL: a READY chip means this fixture land succeeds (deduped)."""
    return capture_mod.land(
        db,
        user_key,
        kind=capture_mod.KIND_FILE,
        title="land endpoint probe",
        filename="land-probe.txt",
        raw_bytes=b"land endpoint probe",
        provenance={"source": capture_mod.SOURCE_MOBILE_FIXTURE, "device": "setup-retest"},
        dedupe_key=PROBE_DEDUPE_KEY,
    )


def _decode_payload(body: bytes) -> dict[str, Any]:
    if not body:
        return {}
    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON land payload ({exc})") from exc
    if not isinstance(parsed, dict):
        raise ValueError("land payload must be a JSON object")
    return parsed


def handle_land(ctx: LandContext, payload: dict[str, Any]) -> dict[str, Any]:
    """JSON land — same CaptureItem persistence as Streamlit / CLI."""
    kind = payload.get("kind")
    filename = str(payload.get("filename") or "blob.bin")
    title = str(payload.get("title") or "")
    source = capture_mod.normalize_source(
        str(payload.get("source") or capture_mod.SOURCE_MOBILE_PWA),
        default=capture_mod.SOURCE_MOBILE_PWA,
    )
    if not capture_mod.is_mobile_source(source) and source not in (
        capture_mod.SOURCE_CLI,
        capture_mod.SOURCE_UPLOAD,
    ):
        source = capture_mod.SOURCE_MOBILE_PWA
    device = str(payload.get("device") or "")
    dedupe_key = str(payload.get("dedupe_key") or "").strip() or None
    raw_b64 = payload.get("bytes_b64") or payload.get("data_b64") or ""
    data: bytes | None = None
    if raw_b64:
        try:
            data = base64.b64decode(str(raw_b64), validate=False)
        except Exception as exc:
            return capture_mod._fail(
                f"{capture_mod.FAIL_LAND_COPY} invalid bytes_b64 ({exc})",
                capture_mod.FAIL_LAND_NEXT,
                landed=False,
            )
    if data is not None and len(data) > MAX_LAND_BYTES:
        return capture_mod._fail(
            f"{capture_mod.FAIL_LAND_COPY} file too large ({len(data)} bytes).",
            "pick a smaller file (20 MB max).",
            landed=False,
        )
    if data is None and not payload.get("text") and kind != capture_mod.KIND_EMAIL:
        return capture_mod._fail(
            f"{capture_mod.FAIL_LAND_COPY} missing bytes_b64.",
            capture_mod.FAIL_LAND_NEXT,
            landed=False,
        )
    provenance: dict[str, Any] = {
        "source": source,
        "via": "land_api",
    }
    if device:
        provenance["device"] = device
    result = capture_mod.land(
        ctx.db,
        ctx.user_key,
        kind=str(kind) if kind else None,
        title=title,
        filename=filename,
        raw_bytes=data,
        provenance=provenance,
        text=str(payload["text"]) if payload.get("text") else None,
        dedupe_key=dedupe_key,
        catch=payload.get("catch") if isinstance(payload.get("catch"), dict) else None,
    )
    if result.get("ok") and result.get("landed") and not result.get("duplicate"):
        result.setdefault("caption", LAND_PASS_CAPTION)
    return result


def handle_peek(ctx: LandContext, limit: int = PEEK_LIMIT) -> dict[str, Any]:
    from .applications import list_applications

    journal = ctx.db.get(ctx.user_key) or {}
    snap = capture_mod.inbox_snapshot(journal, limit=max(0, limit))
    listed = capture_mod.list_items(ctx.db, ctx.user_key)
    return {
        "ok": True,
        "items": snap["notes"],
        "jobs": snap["jobs"],
        "applications": list_applications(journal),
        "counts": listed.get("counts") or {},
        "extension_dir": str(BROWSER_DIR),
        "caption": "Open a job page to pre-fill. Nothing is submitted.",
    }


def _safe_mobile_file(name: str) -> Path | None:
    allowed = {"index.html", "manifest.json", "sw.js"}
    base = Path(name).name
    if base not in allowed:
        return None
    path = (MOBILE_DIR / base).resolve()
    try:
        path.relative_to(MOBILE_DIR.resolve())
    except ValueError:
        return None
    if not path.is_file():
        return None
    return path


def dispatch(
    ctx: LandContext,
    *,
    method: str,
    path: str,
    headers: dict[str, str],
    body: bytes = b"",
    query: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    method_u = method.upper()
    parsed = urlparse(path)
    route = parsed.path or "/"
    q = dict(query or {})
    for key, values in parse_qs(parsed.query).items():
        if values:
            q[key] = values[0]

    if method_u == "OPTIONS":
        return 204, _cors({}), b""

    if route in ("/", "/index.html", "/manifest.json", "/sw.js"):
        name = "index.html" if route in ("/", "/index.html") else Path(route).name
        static = _safe_mobile_file(name)
        if static is None:
            return _json_bytes({"ok": False, "error": "FAIL — PWA asset missing."}, 404)
        ctype = mimetypes.guess_type(str(static))[0] or "application/octet-stream"
        if static.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif static.suffix == ".json":
            ctype = "application/manifest+json; charset=utf-8"
        elif static.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        headers_out = {"Content-Type": ctype, "Cache-Control": "no-cache"}
        return 200, _cors(headers_out), static.read_bytes()

    provided = extract_token(headers, q)
    auth = check_auth(ctx.token, provided)

    if route == "/status":
        status = land_endpoint_status(
            ctx.token,
            getattr(ctx.db, "db_path", None),
            authed=bool(auth.get("ok")),
        )
        code = 200 if status.get("ok") and auth.get("ok") else 401 if not auth.get("ok") else 503
        payload = {**status, "user": ctx.user_key}
        if not auth.get("ok"):
            payload["error"] = auth.get("error")
            payload["next"] = auth.get("next")
            payload["landed"] = False
        st, hdrs, raw = _json_bytes(payload, code)
        return st, _cors(hdrs), raw

    if not auth.get("ok"):
        payload = {**auth, "landed": False}
        status, hdrs, raw = _json_bytes(payload, 401)
        return status, _cors(hdrs), raw

    if route == "/land" and method_u == "POST":
        try:
            payload_in = _decode_payload(body)
        except ValueError as exc:
            status, hdrs, raw = _json_bytes(
                {
                    "ok": False,
                    "landed": False,
                    "error": str(exc),
                    "next": capture_mod.FAIL_LAND_NEXT,
                },
                400,
            )
            return status, _cors(hdrs), raw
        result = handle_land(ctx, payload_in)
        code = 200 if result.get("ok") else 400
        if not result.get("ok"):
            err = str(result.get("error") or "")
            if "user-space home" in err.lower() or "store write" in err.lower():
                code = 503
        status, hdrs, raw = _json_bytes(result, code)
        return status, _cors(hdrs), raw

    if route == "/peek" and method_u == "GET":
        try:
            limit = int(q.get("limit") or PEEK_LIMIT)
        except ValueError:
            limit = PEEK_LIMIT
        result = handle_peek(ctx, limit=limit)
        status, hdrs, raw = _json_bytes(result, 200)
        return status, _cors(hdrs), raw

    if route in ("/fills/match", "/fills/commit") and method_u == "POST":
        status, hdrs, raw = _dispatch_fills(ctx, route, body)
        return status, _cors(hdrs), raw

    if route in ("/skills/pin", "/jobs/track", "/jobs/dismiss", "/jobs/stage", "/jobs/pages") and method_u == "POST":
        status, hdrs, raw = _dispatch_journal(ctx, route, body)
        return status, _cors(hdrs), raw

    if route == "/jobs/url" and method_u == "POST":
        try:
            payload_in = _decode_payload(body)
        except ValueError as exc:
            status, hdrs, raw = _json_bytes({"ok": False, "error": str(exc)}, 400)
            return status, _cors(hdrs), raw
        result = capture_mod.record_pasted_job_url(ctx.db, ctx.user_key, str(payload_in.get("url") or ""))
        code = 200 if result.get("ok") else 400
        status, hdrs, raw = _json_bytes(result, code)
        return status, _cors(hdrs), raw

    status, hdrs, raw = _json_bytes(
        {
            "ok": False,
            "error": "FAIL — unknown land route.",
            "next": "POST /land or /fills/match or /fills/commit, or GET /peek|/status",
        },
        404,
    )
    return status, _cors(hdrs), raw


def _dispatch_fills(ctx: LandContext, route: str, body: bytes) -> tuple[int, dict[str, str], bytes]:
    """Field memory for the browser extension (Decision 0023). Same token as /land."""
    from .field_fills import commit_fields, list_fills, match_fields

    try:
        payload = _decode_payload(body)
    except ValueError as exc:
        return _json_bytes({"ok": False, "error": str(exc)}, 400)
    if route == "/fills/match":
        fields = payload.get("fields") or []
        if not isinstance(fields, list):
            return _json_bytes({"ok": False, "error": "fields must be a list"}, 400)
        journal = ctx.db.get(ctx.user_key) or {}
        proposals = match_fields(list_fills(journal), [item for item in fields if isinstance(item, dict)])
        raw_page = payload.get("page")
        page: dict = raw_page if isinstance(raw_page, dict) else {}
        description = str(page.get("description") or "")
        posting = capture_mod.record_page_posting(
            ctx.db,
            ctx.user_key,
            url=str(page.get("url") or ""),
            title=str(page.get("title") or ""),
            description=description,
        )
        from .applications import application_for_url
        from .skill_match import absorb_known_phrases, journal_skill_match

        absorb_known_phrases(ctx.db, ctx.user_key, description)
        current = ctx.db.get(ctx.user_key) or journal
        skills = journal_skill_match(current, description)
        application = application_for_url(current, str(page.get("url") or ""))
        return _json_bytes(
            {"ok": True, "fills": proposals, "posting": posting, "skills": skills, "application": application}
        )
    observations = payload.get("observations") or []
    if not isinstance(observations, list):
        return _json_bytes({"ok": False, "error": "observations must be a list"}, 400)
    result = commit_fields(ctx.db, ctx.user_key, [item for item in observations if isinstance(item, dict)])
    return _json_bytes(result)


def _dispatch_journal(ctx: LandContext, route: str, body: bytes) -> tuple[int, dict[str, str], bytes]:
    from .applications import dismiss_job, record_fill_page, set_stage, track_job
    from .skill_match import pin_skill

    try:
        payload = _decode_payload(body)
    except ValueError as exc:
        return _json_bytes({"ok": False, "error": str(exc)}, 400)
    if route == "/skills/pin":
        result = pin_skill(ctx.db, ctx.user_key, str(payload.get("name") or ""), same_as=str(payload.get("same_as") or ""))
    elif route == "/jobs/track":
        result = track_job(
            ctx.db,
            ctx.user_key,
            url=str(payload.get("url") or ""),
            title=str(payload.get("title") or ""),
            description=str(payload.get("description") or ""),
        )
    elif route == "/jobs/dismiss":
        result = dismiss_job(ctx.db, ctx.user_key, str(payload.get("url") or ""))
    elif route == "/jobs/stage":
        result = set_stage(ctx.db, ctx.user_key, str(payload.get("url") or ""), str(payload.get("stage") or ""))
    else:
        fields = payload.get("fields") if isinstance(payload.get("fields"), list) else []
        result = record_fill_page(
            ctx.db,
            ctx.user_key,
            url=str(payload.get("url") or ""),
            page_url=str(payload.get("page_url") or payload.get("url") or ""),
            title=str(payload.get("title") or ""),
            fields=fields,
        )
    code = 200 if result.get("ok") else 400
    return _json_bytes(result, code)


def make_handler(ctx: LandContext) -> type[BaseHTTPRequestHandler]:
    class LandHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
            return

        def _headers_dict(self) -> dict[str, str]:
            return {str(k): str(v) for k, v in self.headers.items()}

        def _read_body(self) -> bytes:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0:
                return b""
            return self.rfile.read(min(length, MAX_LAND_BYTES + 1024))

        def _write(self, status: int, headers: dict[str, str], body: bytes) -> None:
            self.send_response(status)
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body and self.command != "HEAD":
                self.wfile.write(body)

        def do_OPTIONS(self) -> None:  # noqa: N802
            status, headers, body = dispatch(
                ctx, method="OPTIONS", path=self.path, headers=self._headers_dict()
            )
            self._write(status, headers, body)

        def do_GET(self) -> None:  # noqa: N802
            status, headers, body = dispatch(
                ctx, method="GET", path=self.path, headers=self._headers_dict()
            )
            self._write(status, headers, body)

        def do_POST(self) -> None:  # noqa: N802
            status, headers, body = dispatch(
                ctx,
                method="POST",
                path=self.path,
                headers=self._headers_dict(),
                body=self._read_body(),
            )
            self._write(status, headers, body)

    return LandHandler


def serve_land(ctx: LandContext, host: str, port: int) -> None:
    httpd = ThreadingHTTPServer((host, port), make_handler(ctx))
    print(f"Land API + capture PWA at http://{host}:{port}")
    print("Phone is capture-thin — land + optional peek. Process → Apply → Jobs in the lab.")
    print("Browser fills: POST /fills/match and /fills/commit (extension in gomjobbar/browser). Never submits.")
    print("Auth: pair GOMJOBBAR_LAND_TOKEN in the PWA or the extension options. Unauth is refused.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nLand API stopped.")
    finally:
        httpd.server_close()
