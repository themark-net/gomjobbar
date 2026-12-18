"""Catchbox: GMX IMAP low-friction inbox for raw accomplishment notes.

Real poller with strong metadata (Message-ID dedup first-class, threading headers,
full raw_source, has_attachments, size). Appends to journal "raw_catches".

Designed for: send short notes to catchbox address; poll periodically.
Later DSPy can synthesize structured achievements from raw_catches.

See prior context and .env for credential setup.
"""

from __future__ import annotations

import email
import imaplib
import re
from datetime import datetime, timezone
from typing import Any, Dict

from .config import CONFIG, logger


def test_catchbox_retrieval() -> Dict[str, Any]:
    """Test IMAP connection + basic retrieval using GMX_* values from CONFIG/.env.

    Performs: IMAP4_SSL connect, login, LIST folders, SELECT INBOX (readonly),
    SEARCH ALL (count), and a PEEK header fetch on the newest message if any.
    Never mutates the remote mailbox. Returns a safe-to-log summary dict.
    """
    user = CONFIG.get("gmx_imap_user")
    pw = CONFIG.get("gmx_imap_password")
    host = CONFIG.get("gmx_imap_host", "imap.gmx.com")
    port = CONFIG.get("gmx_imap_port", 993)

    if not user or not pw:
        return {
            "ok": False,
            "error": "Missing GMX_IMAP_USER or GMX_IMAP_PASSWORD. Set them in .env (see .env.example).",
            "hint": "After editing .env, re-run the test.",
        }

    # Redact for all logging / returned data
    local = user.split("@")[0] if "@" in user else user[:3]
    domain = user.split("@")[-1] if "@" in user else "gmx.com"
    redacted = f"{local[:3]}***@{domain}"

    try:
        M = imaplib.IMAP4_SSL(host, port)
        M.login(user, pw)

        # 1. List mailboxes (basic capability proof)
        typ, folder_data = M.list()
        folders: list[str] = []
        for entry in folder_data or []:
            if not entry:
                continue
            if isinstance(entry, bytes):
                folders.append(entry.decode(errors="ignore"))
            else:
                folders.append(str(entry))
        folder_count = len(folders)

        # 2. Select INBOX readonly (proves we can open a mailbox)
        typ, select_data = M.select("INBOX", readonly=True)
        inbox_count = int(select_data[0]) if select_data and select_data[0] else 0

        # 3. Search + conservative header retrieval (PEEK = no \Seen flag)
        header_retrieved = False
        newest_subject_redacted = None
        try:
            typ, msg_ids = M.search(None, "ALL")
            if typ == "OK" and msg_ids and msg_ids[0]:
                ids = msg_ids[0].split()
                if ids:
                    latest = ids[-1]
                    typ, fetch_data = M.fetch(latest, "(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE)] FLAGS)")
                    if typ == "OK" and fetch_data and fetch_data[0]:
                        header_retrieved = True
                        # Best-effort safe subject extraction (no secrets expected here)
                        raw = fetch_data[0][1] if isinstance(fetch_data[0], tuple) and len(fetch_data[0]) > 1 else b""
                        if raw:
                            for line in raw.splitlines():
                                if line.lower().startswith(b"subject:"):
                                    subj = line.split(b":", 1)[1].strip().decode(errors="ignore")
                                    newest_subject_redacted = subj[:40] + "..." if len(subj) > 43 else subj
                                    break
        except Exception:
            pass  # header peek is best-effort for the test

        M.logout()

        logger.info(
            "catchbox test succeeded",
            host=host,
            user_redacted=redacted,
            folders=folder_count,
            inbox=inbox_count,
            header_peek=header_retrieved,
        )

        return {
            "ok": True,
            "host": host,
            "port": port,
            "user_redacted": redacted,
            "folder_count": folder_count,
            "inbox_message_count": inbox_count,
            "header_retrieved": header_retrieved,
            "newest_subject_redacted": newest_subject_redacted,
            "message": "IMAP login + retrieval successful. Credentials valid for catchbox.",
        }

    except imaplib.IMAP4.error as e:
        err = str(e)
        if pw and pw in err:
            err = err.replace(pw, "***REDACTED_PW***")
        logger.error("catchbox IMAP protocol error", host=host, user_redacted=redacted, error=err[:300])
        return {"ok": False, "error": f"IMAP4.error: {err}", "host": host, "user_redacted": redacted}

    except Exception as e:
        logger.error("catchbox test unexpected error", host=host, error=type(e).__name__)
        return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}", "host": host}


def _extract_catch_from_message(msg_bytes: bytes) -> Dict[str, Any]:
    """Best-effort parse of a raw RFC822 email into a catchbox record.

    **Metadata-first design**: Always preserves the *complete original email*
    in `raw_source`. Captures rich headers for threading/dedup (Message-ID,
    In-Reply-To, References, etc.), plus has_attachments, size, and selected
    interesting headers.

    This supports the core principle: capture the right metadata + raw first,
    refine synthesis later.
    """
    try:
        msg = email.message_from_bytes(msg_bytes)
    except Exception as e:
        return {
            "raw_source": msg_bytes.decode("utf-8", errors="replace"),
            "parse_error": str(e),
            "ts": datetime.now(timezone.utc).isoformat(),
        }

    # Timestamp from Date header (best effort)
    ts = datetime.now(timezone.utc).isoformat()
    date_hdr = msg.get("Date")
    if date_hdr:
        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_hdr)
            if dt:
                ts = dt.astimezone(timezone.utc).isoformat()
        except Exception:
            pass

    subject = (msg.get("Subject") or "(no subject)").strip()
    from_ = (msg.get("From") or "").strip()
    msg_id = (msg.get("Message-ID") or "").strip().strip("<>")

    # Richer metadata capture (priority: metadata first, per project vision)
    in_reply_to = (msg.get("In-Reply-To") or "").strip().strip("<>")
    references = [r.strip().strip("<>") for r in (msg.get("References") or "").split() if r.strip()]
    to = (msg.get("To") or "").strip()
    cc = (msg.get("Cc") or "").strip()
    reply_to = (msg.get("Reply-To") or "").strip()

    # Selected headers for future threading / provenance
    interesting_headers = {
        "message_id": msg_id,
        "in_reply_to": in_reply_to,
        "references": references,
        "from": from_,
        "to": to,
        "cc": cc,
        "reply_to": reply_to,
        "date": date_hdr or "",
        "subject": subject,
    }

    # Body: prefer text/plain, crude fallback for html
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type() or ""
            if ctype == "text/plain":
                try:
                    charset = part.get_content_charset() or "utf-8"
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, (bytes, bytearray)):
                        body = bytes(payload).decode(charset, errors="replace")
                        break
                except Exception:
                    continue
            if ctype == "text/html" and not body:
                try:
                    charset = part.get_content_charset() or "utf-8"
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, (bytes, bytearray)):
                        html = bytes(payload).decode(charset, errors="replace")
                        # very lightweight tag strip
                        body = re.sub(r"<[^>]+>", " ", html)
                        body = re.sub(r"\s+", " ", body).strip()[:4000]
                except Exception:
                    pass
    else:
        try:
            charset = msg.get_content_charset() or "utf-8"
            payload = msg.get_payload(decode=True)
            if isinstance(payload, (bytes, bytearray)):
                body = payload.decode(charset, errors="replace")
            else:
                body = str(payload)
        except Exception:
            body = str(msg.get_payload())[:4000]

    raw_source = msg_bytes.decode("utf-8", errors="replace")
    has_attachments = any(
        part.get_content_disposition() == "attachment" or part.get_filename()
        for part in (msg.walk() if msg.is_multipart() else [msg])
    )

    return {
        "ts": ts,
        "message_id": msg_id,
        "from": from_,
        "to": to,
        "cc": cc,
        "reply_to": reply_to,
        "subject": subject,
        "in_reply_to": in_reply_to,
        "references": references,
        "headers": interesting_headers,
        "body": body[:6000],
        "raw_source": raw_source,
        "has_attachments": has_attachments,
        "size": len(msg_bytes),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
