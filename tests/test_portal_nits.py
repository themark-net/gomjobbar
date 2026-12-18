"""Portal nits: detail fan-out, Retry-After, and a failed detail's next gap.

Imports of gomjobbar stay inside each test.
"""

from __future__ import annotations


def _cards(count: int) -> str:
    parts: list[str] = []
    for index in range(1, count + 1):
        location = "Office" if index == 2 else "Remote"
        parts.append(
            f'<div data-entity-urn="urn:li:jobPosting:{index}">'
            f'<a class="base-card__full-link" href="https://www.linkedin.com/jobs/view/role-{index}"></a>'
            f'<h3 class="base-search-card__title">Engineer {index}</h3>'
            f'<h4 class="base-search-card__subtitle">Example Org</h4>'
            f'<span class="job-search-card__location">{location}</span></div>'
        )
    return "".join(parts)


def test_details_follow_only_kept_leads_up_to_the_limit() -> None:
    from gomjobbar.portals import search_portal

    html = _cards(10)
    urls: list[str] = []

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        urls.append(url)
        if "jobPosting" in url:
            return {"status": 200, "text": '<div class="description__text">Role body</div>', "headers": {}}
        return {"status": 200, "text": html, "headers": {}}

    report = search_portal(
        "linkedin",
        "engineer",
        details=True,
        limit=3,
        transport=transport,
        sleep=lambda _seconds: None,
        clock=lambda: 0.0,
        rng=lambda: 0.0,
    )
    assert report["status"] == "PASS"
    assert [lead["portal_id"] for lead in report["leads"]] == ["1", "3", "4"]
    assert all(lead.get("description") == "Role body" for lead in report["leads"])
    details = [url.rsplit("/", 1)[-1] for url in urls if "jobPosting" in url]
    assert details == ["1", "3", "4"]


def test_retry_after_parses_http_date_and_caps_at_60_seconds() -> None:
    from email.utils import formatdate
    import time

    from gomjobbar.portals import search_portal

    soon = formatdate(time.time() + 5, usegmt=True)
    slept: list[float] = []
    calls = {"n": 0}

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        calls["n"] += 1
        if calls["n"] == 1:
            return {"status": 429, "text": "", "headers": {"Retry-After": soon}}
        return {"status": 200, "text": '{"data": [], "meta": {}, "error": null}', "headers": {}}

    def sleep(seconds: float) -> None:
        slept.append(seconds)

    report = search_portal(
        "freehire",
        "engineer",
        transport=transport,
        sleep=sleep,
        clock=lambda: 0.0,
        rng=lambda: 0.0,
        delay=1,
    )
    assert report["status"] == "PASS"
    assert slept and 4 <= slept[0] <= 60

    slept.clear()
    calls["n"] = 0

    def slow(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        calls["n"] += 1
        if calls["n"] == 1:
            return {"status": 429, "text": "", "headers": {"Retry-After": "120"}}
        return {"status": 200, "text": '{"data": [], "meta": {}, "error": null}', "headers": {}}

    report = search_portal(
        "freehire",
        "engineer",
        transport=slow,
        sleep=sleep,
        clock=lambda: 0.0,
        rng=lambda: 0.0,
        delay=1,
    )
    assert report["status"] == "PASS"
    assert slept and slept[0] <= 60


def test_failed_detail_still_waits_the_gap() -> None:
    from gomjobbar.portals import search_portal

    html = _cards(10).replace("Office", "Remote")
    clock = {"t": 0.0}
    events: list[tuple[float, str]] = []

    def transport(url: str, timeout: float = 15, headers: dict | None = None) -> dict[str, object]:
        kind = "detail" if "jobPosting" in url else "search"
        events.append((clock["t"], kind))
        if url.endswith("/1"):
            raise OSError("down")
        if "jobPosting" in url:
            return {"status": 200, "text": '<div class="description__text">Role body</div>', "headers": {}}
        return {"status": 200, "text": html, "headers": {}}

    def sleep(seconds: float) -> None:
        clock["t"] += seconds

    report = search_portal(
        "linkedin",
        "engineer",
        details=True,
        limit=2,
        transport=transport,
        sleep=sleep,
        clock=lambda: clock["t"],
        rng=lambda: 0.0,
        delay=1,
    )
    assert report["status"] == "PASS"
    detail_times = [stamp for stamp, kind in events if kind == "detail"]
    assert len(detail_times) >= 2
    assert detail_times[1] - detail_times[0] >= 1
