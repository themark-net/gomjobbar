"""Catchbox email parse tests — offline, no IMAP (T-0012)."""

from __future__ import annotations

from email.message import EmailMessage

from gomjobbar.catchbox import _extract_catch_from_message


def _simple_rfc822(
    *,
    subject: str = "shipped feature",
    body: str = "Deployed the dashboard.",
    msg_id: str = "<abc123@example.com>",
    multipart: bool = False,
) -> bytes:
    msg = EmailMessage()
    msg["From"] = "me@example.com"
    msg["To"] = "catch@gmx.com"
    msg["Subject"] = subject
    msg["Message-ID"] = msg_id
    msg["Date"] = "Thu, 10 Jul 2026 12:00:00 +0000"
    if multipart:
        msg.set_content(body)
        msg.add_alternative(f"<p>{body}</p>", subtype="html")
    else:
        msg.set_content(body)
    return msg.as_bytes()


def test_extract_plain_message_metadata_and_body():
    raw = _simple_rfc822()
    catch = _extract_catch_from_message(raw)
    assert catch["message_id"] == "abc123@example.com"
    assert catch["subject"] == "shipped feature"
    assert "dashboard" in catch["body"]
    assert catch["from"]
    assert catch["raw_source"]
    assert catch["size"] > 0
    assert "headers" in catch
    assert catch["headers"]["message_id"] == "abc123@example.com"


def test_extract_multipart_prefers_text_plain():
    raw = _simple_rfc822(body="PLAIN_BODY_MARKER", multipart=True)
    catch = _extract_catch_from_message(raw)
    assert "PLAIN_BODY_MARKER" in catch["body"]


def test_extract_strips_angle_brackets_from_message_id():
    raw = _simple_rfc822(msg_id="<xyz@host>")
    catch = _extract_catch_from_message(raw)
    assert catch["message_id"] == "xyz@host"
    assert "<" not in catch["message_id"]


def test_extract_preserves_raw_on_garbage():
    # not valid full message but should not raise
    catch = _extract_catch_from_message(b"not-an-email\xff\xfe")
    assert "raw_source" in catch
