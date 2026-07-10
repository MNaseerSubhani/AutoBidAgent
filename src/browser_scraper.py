"""
Scrape Freelancer search results using a logged-in Chrome session (CDP).

Start Chrome with remote debugging so this agent can reuse your login:

  Windows (close all Chrome windows first):
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222

  Then open Freelancer and stay logged in. The agent connects to that browser.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, Iterable, List, Optional, Set
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from configs.config import AUTO_LAUNCH_CHROME, CHROME_LAUNCH_TIMEOUT_SEC
from src.chrome_launcher import connect_chrome_over_cdp, ensure_chrome_cdp


def _iter_projects_from_json(data: Any) -> Iterable[Dict[str, Any]]:
    """Walk common Freelancer API response shapes and yield project dicts."""
    if data is None:
        return
    if isinstance(data, list):
        for item in data:
            yield from _iter_projects_from_json(item)
        return
    if not isinstance(data, dict):
        return

    if "id" in data and ("title" in data or "description" in data or "budget" in data):
        yield data
        return

    for key in ("projects", "result", "data", "items"):
        if key in data:
            yield from _iter_projects_from_json(data[key])

    result = data.get("result")
    if isinstance(result, dict) and "projects" in result:
        yield from _iter_projects_from_json(result["projects"])


def _parse_budget_text(text: str) -> Dict[str, Any]:
    text = (text or "").strip()
    out: Dict[str, Any] = {"currency": "USD", "budget_minimum": 0, "budget_maximum": 0}
    if not text:
        return out

    currency = "USD"
    if "£" in text or "GBP" in text.upper():
        currency = "GBP"
    elif "€" in text or "EUR" in text.upper():
        currency = "EUR"
    elif "AUD" in text.upper():
        currency = "AUD"
    elif "CAD" in text.upper():
        currency = "CAD"

    nums = [float(x.replace(",", "")) for x in re.findall(r"[\d,]+(?:\.\d+)?", text)]
    if len(nums) >= 2:
        out["budget_minimum"], out["budget_maximum"] = nums[0], nums[1]
    elif len(nums) == 1:
        out["budget_minimum"] = out["budget_maximum"] = nums[0]
    out["currency"] = currency
    return out


def _parse_bid_count(text: str) -> int:
    m = re.search(r"(\d+)\s*bids?", (text or "").lower())
    return int(m.group(1)) if m else 0


def _project_id_from_href(href: str) -> Optional[int]:
    if not href:
        return None
    path = urlparse(href).path.strip("/")
    parts = path.split("/")
    # /projects/12345678 or /projects/12345678/slug
    if len(parts) >= 2 and parts[0] == "projects" and parts[1].isdigit():
        return int(parts[1])
    return None


# def _scrape_dom_projects(page, limit: int) -> List[Dict[str, Any]]:
#     """Fallback: parse visible search cards when API capture missed data."""
#     raw = page.evaluate(
#         """() => {
#           const cards = Array.from(document.querySelectorAll(
#             '.JobSearchCard-item, .JobSearchCard-primary, fl-project-contest-card, [class*="JobSearchCard"]'
#           ));
#           const seen = new Set();
#           const out = [];
#           for (const card of cards) {
#             const link = card.querySelector('a[href*="/projects/"]');
#             if (!link) continue;
#             const href = link.getAttribute('href') || '';
#             if (seen.has(href)) continue;
#             seen.add(href);
#             const title = (link.textContent || '').trim();
#             const descEl = card.querySelector('[class*="description"], p, .JobSearchCard-primary-description');
#             const description = descEl ? (descEl.textContent || '').trim() : '';
#             const priceEl = card.querySelector('[class*="price"], [class*="Price"], [class*="budget"]');
#             const budget = priceEl ? (priceEl.textContent || '').trim() : '';
#             const bidsEl = [...card.querySelectorAll('span, div')].find(
#               el => /\\d+\\s*bids?/i.test(el.textContent || '')
#             );
#             const bids = bidsEl ? (bidsEl.textContent || '').trim() : '';
#             out.push({ href, title, description, budget, bids });
#           }
#           return out;
#         }"""
#     )

#     projects: List[Dict[str, Any]] = []
#     for item in raw or []:
#         href = urljoin("https://www.freelancer.com", item.get("href") or "")
#         pid = _project_id_from_href(href)
#         budget = _parse_budget_text(item.get("budget") or "")
#         proj: Dict[str, Any] = {
#             "id": pid,
#             "title": item.get("title") or "",
#             "description": item.get("description") or "",
#             "status": "active",
#             "budget": {
#                 "minimum": budget["budget_minimum"],
#                 "maximum": budget["budget_maximum"],
#             },
#             "currency": {"code": budget["currency"]},
#             "bid_stats": {"bid_count": _parse_bid_count(item.get("bids") or "")},
#             "seo_url": href,
#         }
#         projects.append(proj)
#         if len(projects) >= limit:
#             break
#     return projects


def _scrape_dom_projects(page, limit: int) -> List[Dict[str, Any]]:
    """
    DOM fallback when API interception fails.
    Uses project URLs instead of Freelancer CSS classes.
    """

    raw = page.evaluate("""
    () => {

        const projects = [];
        const seen = new Set();

        const links = Array.from(
            document.querySelectorAll('a[href*="/projects/"]')
        );

        for (const link of links) {

            const href = link.href;

            if (!href || seen.has(href))
                continue;

            seen.add(href);

            const card =
                link.closest("fl-card") ||
                link.closest('[class*="Project"]') ||
                link.closest('[class*="SearchResult"]') ||
                link.parentElement;

            if (!card)
                continue;

            const text = card.innerText || "";

            const title =
                (link.textContent || "")
                    .replace(/\\s+/g, " ")
                    .trim();

            let description = "";

            const desc =
                card.querySelector(
                    '[class*="description"], p'
                );

            if (desc)
                description =
                    (desc.innerText || "").trim();

            let budget = "";

            const budgetMatch =
                text.match(
                    /(\\$|£|€)\\s?[\\d,]+(?:\\s*-\\s*(\\$|£|€)?\\s?[\\d,]+)?/
                );

            if (budgetMatch)
                budget = budgetMatch[0];

            let bids = "0";

            const bidMatch =
                text.match(/(\\d+)\\s*bids?/i);

            if (bidMatch)
                bids = bidMatch[1];

            const skills = [];

            card.querySelectorAll(
                'fl-tag, [class*="Skill"], [class*="Tag"]'
            ).forEach(el => {

                const value =
                    (el.innerText || "").trim();

                if (
                    value &&
                    value.length < 50 &&
                    !skills.includes(value)
                ) {
                    skills.push(value);
                }
            });

            projects.push({
                href,
                title,
                description,
                budget,
                bids,
                skills
            });
        }

        return projects;
    }
    """)

    projects = []

    for item in raw[:limit]:

        href = urljoin(
            "https://www.freelancer.com",
            item.get("href", "")
        )

        pid = _project_id_from_href(href)

        budget = _parse_budget_text(
            item.get("budget", "")
        )

        projects.append({
            "id": pid,
            "title": item.get("title", ""),
            "description": item.get(
                "description",
                ""
            ),
            "status": "active",
            "budget": {
                "minimum": budget["budget_minimum"],
                "maximum": budget["budget_maximum"],
            },
            "currency": {
                "code": budget["currency"]
            },
            "bid_stats": {
                "bid_count": int(
                    item.get("bids", 0)
                )
            },
            "skills": item.get(
                "skills",
                []
            ),
            "seo_url": href,
        })

    return projects


def _resolve_project_id(page, project_url: str, timeout_ms: int) -> Optional[int]:
    pid = _project_id_from_href(project_url)
    if pid:
        return pid
    try:
        page.goto(project_url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(1500)
        html = page.content()
        for pat in (
            r'"project_id"\s*:\s*(\d+)',
            r'"id"\s*:\s*(\d+)\s*,\s*"owner_id"',
            r'data-project-id="(\d+)"',
        ):
            m = re.search(pat, html)
            if m:
                return int(m.group(1))
    except Exception:
        return None
    return None


def scrape_projects_from_chrome(
    search_url: str,
    *,
    cdp_url: str = "http://localhost:9222",
    limit: int = 50,
    timeout_ms: int = 60000,
) -> List[Dict[str, Any]]:
    """
    Open the Freelancer search URL in the user's logged-in Chrome and return project dicts.
    """
    search_url = (search_url or "").strip()
    if not search_url:
        raise ValueError("search_url is required")

    captured: List[Dict[str, Any]] = []
    seen_ids: Set[int] = set()

    def on_response(response) -> None:
        try:
            if response.status != 200:
                return

            url = response.url.lower()

            if "freelancer.com/api" not in url:
                return

            try:
                body = response.json()
            except Exception:
                return

            for proj in _iter_projects_from_json(body):

                pid = proj.get("id")
                if not pid:
                    continue

                try:
                    pid = int(pid)
                except Exception:
                    continue

                if pid in seen_ids:
                    continue

                # Skip completed/awarded projects
                status = str(
                    proj.get("status", "")
                ).lower()

                if status in (
                    "closed",
                    "completed",
                    "complete",
                    "awarded",
                    "inprogress",
                    "in_progress",
                    "cancelled",
                    "canceled"
                ):
                    continue

                # Skip projects with winner
                if proj.get("winner_id"):
                    continue

                # Skip hired projects
                if proj.get("selected_bid_id"):
                    continue

                # Skip hire-me projects
                if proj.get("hireme_project"):
                    continue

                # Skip own projects
                if proj.get("is_owner") is True:
                    continue

                if proj.get("owned_by_me") is True:
                    continue

                if proj.get("my_project") is True:
                    continue

                seen_ids.add(pid)
               
                captured.append(proj)

        except Exception as e:
            print("Capture error:", e)
    if AUTO_LAUNCH_CHROME:
        try:
            ensure_chrome_cdp(cdp_url, timeout_sec=CHROME_LAUNCH_TIMEOUT_SEC)
        except RuntimeError as e:
            raise RuntimeError(str(e)) from e

    with sync_playwright() as p:
        try:
            browser = connect_chrome_over_cdp(
                p,
                cdp_url,
                timeout_ms=min(timeout_ms, 60000),
            )
        except PlaywrightError as e:
            hint = (
                "Set AUTO_LAUNCH_CHROME=true (default) or run .\\scripts\\start-chrome-debug.ps1"
                if AUTO_LAUNCH_CHROME
                else "Start debug Chrome: .\\scripts\\start-chrome-debug.ps1"
            )
            raise RuntimeError(
                f"Could not connect to Chrome at {cdp_url}.\n"
                f"Playwright: {e}\n"
                f"{hint}\n"
                "Log in to Freelancer once in the debug Chrome window (.chrome-debug-profile).\n"
                "Docker: host must run debug Chrome; container uses http://host.docker.internal:9222."
            ) from e

        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.new_page()
        page.on("response", on_response)

        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=timeout_ms)
            try:
                page.wait_for_selector(
                    "a[href*='/projects/'], .JobSearchCard-item, fl-project-contest-card",
                    timeout=20000,
                )
            except PlaywrightError:
                pass
            page.wait_for_timeout(4000)

            # Scroll to trigger lazy-loaded pages of results.
            last_height = 0

            for _ in range(15):

                page.evaluate(
                    "window.scrollTo(0, document.body.scrollHeight)"
                )

                page.wait_for_timeout(2500)

                height = page.evaluate(
                    "document.body.scrollHeight"
                )

                if height == last_height:
                    break

                last_height = height

                if len(captured) >= limit:
                    break
                if len(captured) >= limit:
                    break
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2000)

            projects = list(captured)

            if len(projects) < limit:
                dom_projects = _scrape_dom_projects(page, limit=limit)
                for proj in dom_projects:
                    pid = proj.get("id")
                    if pid and int(pid) in seen_ids:
                        continue
                    if pid:
                        seen_ids.add(int(pid))
                        projects.append(proj)
                    elif proj.get("seo_url"):
                        resolved = _resolve_project_id(page, proj["seo_url"], timeout_ms)
                        if resolved and resolved not in seen_ids:
                            proj["id"] = resolved
                            seen_ids.add(resolved)
                            projects.append(proj)

            # Return to search page if we navigated away resolving IDs.
            if page.url != search_url:
                try:
                    page.goto(search_url, wait_until="domcontentloaded", timeout=timeout_ms)
                except Exception:
                    pass
        finally:
            try:
                page.close()
            except Exception:
                pass

    # Deduplicate by id, preserve order.
    out: List[Dict[str, Any]] = []
    seen: Set[int] = set()
    for proj in projects:
        pid = proj.get("id")
        if not pid:
            continue
        pid = int(pid)
        if pid in seen:
            continue
        seen.add(pid)
        out.append(proj)
        if len(out) >= limit:
            break
    return out
