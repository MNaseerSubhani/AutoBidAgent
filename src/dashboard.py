import json
import html
import os
from datetime import datetime
from typing import List, Optional, Tuple

from configs.config import DASHBOARD_HTML_PATH, DASHBOARD_TXT_PATH
from configs.runtime_settings import default_settings, load_settings
from src.database import (
    get_country_breakdown,
    get_dashboard_summary,
    get_recent_bid_failures,
    get_scanned_projects,
)


def _pct(value: float) -> str:
    return f"{value:.1f}%"


def _format_countries(rows: List[Tuple[str, int]]) -> str:
    if not rows:
        return "<div class='muted'>No data yet.</div>"

    items = []
    for country, n in rows:
        safe_country = html.escape(country)
        items.append(f"<tr><td>{safe_country}</td><td class='num'>{n}</td></tr>")
    return "<table class='tbl'>" + "".join(items) + "</table>"


def _format_bid_failures(rows: List[Tuple[str, int, str, str]]) -> str:
    if not rows:
        return "<div class='muted'>No failed bids recorded yet.</div>"
    items = []
    for created_at, _pid, url, err in rows:
        safe_url = html.escape(url, quote=True)
        label = html.escape(url)
        safe_err = html.escape(err)
        safe_when = html.escape(created_at)
        items.append(
            "<tr>"
            f"<td class='num' style='white-space:nowrap;'>{safe_when}</td>"
            f"<td><a href=\"{safe_url}\" target=\"_blank\" rel=\"noopener noreferrer\">{label}</a></td>"
            f"<td>{safe_err}</td>"
            "</tr>"
        )
    head = (
        "<thead><tr>"
        "<th class='num'>When</th><th>Project</th><th>Reason</th>"
        "</tr></thead>"
    )
    return "<table class='tbl'>" + head + "<tbody>" + "".join(items) + "</tbody></table>"


def _truncate(s: str, max_len: int) -> str:
    s = s.strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1] + "…"


def _format_scanned_projects(rows: List[Tuple[int, str, str, Optional[int], Optional[str], str]]) -> str:
    if not rows:
        return "<div class='muted'>No projects stored yet.</div>"
    items = []
    for project_id, url, title, score, decision, first_seen in rows:
        safe_url = html.escape(url, quote=True)
        label = html.escape(_truncate(title, 72))
        safe_score = "—" if score is None else html.escape(str(int(score)))
        safe_dec = "—" if decision is None else html.escape(str(decision))
        safe_when = html.escape(first_seen)
        safe_id = html.escape(str(project_id))
        items.append(
            "<tr>"
            f"<td class='num' style='white-space:nowrap;'>{safe_when}</td>"
            f"<td class='num'>{safe_id}</td>"
            f"<td><a href=\"{safe_url}\" target=\"_blank\" rel=\"noopener noreferrer\">{label}</a></td>"
            f"<td class='num'>{safe_score}</td>"
            f"<td>{safe_dec}</td>"
            "</tr>"
        )
    head = (
        "<thead><tr>"
        "<th class='num'>First seen</th>"
        "<th class='num'>ID</th>"
        "<th>Project</th>"
        "<th class='num'>Score</th>"
        "<th>Decision</th>"
        "</tr></thead>"
    )
    return "<table class='tbl'>" + head + "<tbody>" + "".join(items) + "</tbody></table>"


def render_dashboard_files() -> None:
    summary = get_dashboard_summary()
    breakdown = get_country_breakdown()
    bid_failures = get_recent_bid_failures(80)
    scanned = get_scanned_projects(30)

    settings = load_settings()
    settings_defaults = default_settings()
    search_url = settings.get("search_url", settings_defaults["search_url"])
    min_score = int(settings.get("min_score", settings_defaults["min_score"]))
    auto_bid = bool(settings.get("auto_bid", settings_defaults["auto_bid"]))
    bid_multiplier = float(settings.get("bid_multiplier", settings_defaults["bid_multiplier"]))

    generated_at = summary.get("generated_at") or ""
    last_project_seen = summary.get("last_project_seen") or ""

    total_projects = summary.get("total_projects") or 0
    attempt_projects = summary.get("bids_attempted_projects") or 0
    success_projects = summary.get("bids_success_projects") or 0
    failure_events = summary.get("bid_fail_events") or 0
    attempt_pct = summary.get("attempt_pct") or 0.0
    success_pct = summary.get("success_pct") or 0.0

    retry_queue_count = summary.get("retry_queue_count") or 0
    retry_error_count = summary.get("retry_error_count") or 0

    last_attempt = summary.get("last_bid_attempt") or ""
    last_success = summary.get("last_bid_success") or ""

    html_out = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8"/>
    <meta name="viewport" content="width=device-width,initial-scale=1"/>
    <meta http-equiv="refresh" content="10"/>
    <title>AutoBidAgent Dashboard</title>
    <style>
      :root {{ color-scheme: light dark; }}
      body {{ font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial; margin: 0; padding: 24px; line-height: 1.35; }}
      .wrap {{ max-width: 980px; margin: 0 auto; }}
      .header {{ display: flex; gap: 16px; align-items: baseline; flex-wrap: wrap; }}
      h1 {{ font-size: 20px; margin: 0; }}
      .sub {{ color: #888; }}
      .grid {{ display: grid; grid-template-columns: repeat(12, 1fr); gap: 12px; margin-top: 16px; }}
      .card {{ background: rgba(127,127,127,0.08); border: 1px solid rgba(127,127,127,0.20); border-radius: 14px; padding: 14px; }}
      .c3 {{ grid-column: span 3; }}
      .c4 {{ grid-column: span 4; }}
      .c6 {{ grid-column: span 6; }}
      .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
      .muted {{ color: #777; }}
      .tbl {{ width: 100%; border-collapse: collapse; }}
      .tbl th {{ text-align: left; font-weight: 600; padding: 8px 6px; border-bottom: 1px solid rgba(127,127,127,0.35); }}
      .tbl td {{ padding: 8px 6px; border-bottom: 1px solid rgba(127,127,127,0.20); vertical-align: top; }}
      .tbl a {{ color: inherit; }}
      .footer {{ margin-top: 18px; color: #888; font-size: 12px; }}
      .row {{ display: grid; grid-template-columns: 170px 1fr; gap: 10px; align-items: center; margin-top: 10px; }}
      .row label {{ color: #777; }}
      input[type="text"], input[type="number"], select {{ width: 100%; padding: 10px 10px; border-radius: 10px; border: 1px solid rgba(127,127,127,0.35); background: rgba(127,127,127,0.06); color: inherit; }}
      button {{ padding: 10px 12px; border-radius: 10px; border: 1px solid rgba(127,127,127,0.35); background: rgba(127,127,127,0.12); color: inherit; cursor: pointer; }}
      button:disabled {{ opacity: 0.6; cursor: not-allowed; }}
      .pill {{ display: inline-block; padding: 3px 8px; border-radius: 999px; border: 1px solid rgba(127,127,127,0.35); font-size: 12px; }}
      @media (max-width: 900px) {{ .c3,.c4,.c6 {{ grid-column: span 12; }} }}
    </style>
  </head>
  <body>
    <div class="wrap">
      <div class="header">
        <h1>AutoBidAgent Dashboard</h1>
        <div class="sub">Generated: {html.escape(generated_at)} • Last project seen: {html.escape(str(last_project_seen))}</div>
      </div>

      <div class="grid">
        <div class="card" style="grid-column: span 12;">
          <div style="display:flex; gap:10px; align-items:baseline; flex-wrap:wrap;">
            <div style="font-weight:700;">Settings</div>
            <div class="muted">Defaults come from <code>configs/config.py</code>. Saved changes override them.</div>
            <div id="settingsStatus" class="pill muted">Loading…</div>
          </div>
          <div class="row">
            <label for="searchUrl">Freelancer search URL</label>
            <input id="searchUrl" type="text" spellcheck="false" value="{html.escape(str(search_url), quote=True)}" placeholder="https://www.freelancer.com/search/projects?..."/>
            <div class="muted" style="margin-top:6px;">Copy the URL from your logged-in Chrome search (skills/languages filters). Chrome must run with <code>--remote-debugging-port=9222</code>.</div>
          </div>
          <div class="row">
            <label for="minScore">Min score (0–100)</label>
            <input id="minScore" type="number" min="0" max="100" step="1" value="{int(min_score)}"/>
          </div>
          <div class="row">
            <label for="bidMultiplier">Bid multiplier (0.01–1.0)</label>
            <input id="bidMultiplier" type="number" min="0.01" max="1" step="0.01" value="{bid_multiplier}"/>
            <div class="muted" style="margin-top:6px;">Bid amount = project budget max × this value (e.g. 0.9 = 90%).</div>
          </div>
          <div class="row">
            <label for="autoBid">Auto bid</label>
            <select id="autoBid">
              <option value="true" {"selected" if auto_bid else ""}>true</option>
              <option value="false" {"selected" if not auto_bid else ""}>false</option>
            </select>
          </div>
          <div class="row" style="grid-template-columns: 170px 1fr;">
            <div></div>
            <div style="display:flex; gap:10px; flex-wrap:wrap;">
              <button id="saveSettings">Save</button>
              <button id="resetSettings" type="button">Reset to defaults</button>
              <div class="muted" style="align-self:center;">Takes effect next cycle (no restart needed).</div>
            </div>
          </div>
          <script>
            (function() {{
              const status = document.getElementById('settingsStatus');
              const btnSave = document.getElementById('saveSettings');
              const btnReset = document.getElementById('resetSettings');
              const elUrl = document.getElementById('searchUrl');
              const elMin = document.getElementById('minScore');
              const elBidMult = document.getElementById('bidMultiplier');
              const elAuto = document.getElementById('autoBid');

              function setStatus(text, ok) {{
                status.textContent = text;
                status.className = 'pill ' + (ok ? '' : 'muted');
              }}

              async function load() {{
                try {{
                  const r = await fetch('/api/settings', {{ cache: 'no-store' }});
                  if (!r.ok) throw new Error('HTTP ' + r.status);
                  const data = await r.json();
                  if (typeof data.search_url === 'string') elUrl.value = data.search_url;
                  if (typeof data.min_score !== 'undefined') elMin.value = data.min_score;
                  if (typeof data.bid_multiplier !== 'undefined') elBidMult.value = data.bid_multiplier;
                  if (typeof data.auto_bid !== 'undefined') elAuto.value = String(data.auto_bid);
                  setStatus('Loaded', true);
                }} catch (e) {{
                  setStatus('Open via dashboard server to edit', false);
                }}
              }}

              async function save(payload) {{
                btnSave.disabled = true;
                btnReset.disabled = true;
                setStatus('Saving…', true);
                try {{
                  const r = await fetch('/api/settings', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify(payload)
                  }});
                  if (!r.ok) throw new Error('HTTP ' + r.status);
                  const data = await r.json();
                  elUrl.value = data.search_url;
                  elMin.value = data.min_score;
                  elBidMult.value = data.bid_multiplier;
                  elAuto.value = String(data.auto_bid);
                  setStatus('Saved', true);
                }} catch (e) {{
                  setStatus('Save failed', false);
                }} finally {{
                  btnSave.disabled = false;
                  btnReset.disabled = false;
                }}
              }}

              btnSave.addEventListener('click', function(ev) {{
                ev.preventDefault();
                save({{
                  search_url: elUrl.value,
                  min_score: elMin.value,
                  bid_multiplier: elBidMult.value,
                  auto_bid: elAuto.value
                }});
              }});

              btnReset.addEventListener('click', function(ev) {{
                ev.preventDefault();
                save({{
                  search_url: {json.dumps(settings_defaults["search_url"])},
                  min_score: {int(settings_defaults["min_score"])},
                  bid_multiplier: {float(settings_defaults["bid_multiplier"])},
                  auto_bid: {str(bool(settings_defaults["auto_bid"])).lower()}
                }});
              }});

              load();
            }})();
          </script>
        </div>

        <div class="card c3">
          <div class="muted">Total projects stored</div>
          <div style="font-size:22px; font-weight:700;">{int(total_projects)}</div>
        </div>
        <div class="card c3">
          <div class="muted">Bid submit % (attempted/total)</div>
          <div style="font-size:22px; font-weight:700;">{_pct(attempt_pct)}</div>
          <div class="muted">{int(attempt_projects)} projects attempted</div>
        </div>
        <div class="card c3">
          <div class="muted">Success % (successful/total)</div>
          <div style="font-size:22px; font-weight:700;">{_pct(success_pct)}</div>
          <div class="muted">{int(success_projects)} projects succeeded</div>
        </div>
        <div class="card c3">
          <div class="muted">Bid failures (events)</div>
          <div style="font-size:22px; font-weight:700;">{int(failure_events)}</div>
        </div>

        <div class="card c6">
          <div style="font-weight:700;">Retries queue</div>
          <div class="muted" style="margin-top:6px;">
            Pending: <b>{int(retry_queue_count)}</b> • With last error: <b>{int(retry_error_count)}</b>
          </div>
          <div class="muted" style="margin-top:10px;">
            Last attempt: {html.escape(str(last_attempt))}<br/>
            Last success: {html.escape(str(last_success))}
          </div>
        </div>

        <div class="card c6">
          <div style="font-weight:700;">Top countries (by submitted bids)</div>
          {_format_countries(breakdown.get("attempted") or [])}
        </div>

        <div class="card c6">
          <div style="font-weight:700;">Top countries (by successful bids)</div>
          {_format_countries(breakdown.get("success") or [])}
        </div>

        <div class="card c6">
          <div style="font-weight:700;">What to expect</div>
          <div class="muted" style="margin-top:6px;">
            This agent runs continuously on your PC. It records bid attempts and results locally in SQLite, so if internet goes down it will retry when available.
          </div>
        </div>

        <div class="card" style="grid-column: span 12;">
          <div style="font-weight:700;">Scanned projects</div>
          <div class="muted" style="margin-top:6px; margin-bottom:10px;">
            Every project saved from search, with Freelancer URL, AI score, and YES/NO decision. Newest first (last 30). Score and decision show — until analysis completes.
          </div>
          {_format_scanned_projects(scanned)}
        </div>

        <div class="card" style="grid-column: span 12;">
          <div style="font-weight:700;">Unsuccessful bids (recent)</div>
          <div class="muted" style="margin-top:6px; margin-bottom:10px;">Project links and API error message. Newest first (up to 80 events).</div>
          {_format_bid_failures(bid_failures)}
        </div>
      </div>

      <div class="footer">
        AutoBidAgent runs your local loop.
      </div>
    </div>
  </body>
</html>"""

    tmp_path = DASHBOARD_HTML_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(html_out)
    os.replace(tmp_path, DASHBOARD_HTML_PATH)

    txt_out = []
    txt_out.append(f"AutoBidAgent Dashboard @ {datetime.utcnow().isoformat(timespec='seconds')}Z")
    txt_out.append("")
    txt_out.append(f"Settings: auto_bid={auto_bid} min_score={min_score} bid_multiplier={bid_multiplier} search_url={search_url!r}")
    txt_out.append("")
    txt_out.append(f"Total projects stored: {total_projects}")
    txt_out.append(f"Bid submit %: {_pct(attempt_pct)} ({attempt_projects}/{total_projects} projects)")
    txt_out.append(f"Success %: {_pct(success_pct)} ({success_projects}/{total_projects} projects)")
    txt_out.append(f"Failure events: {failure_events}")
    txt_out.append(f"Retry queue pending: {retry_queue_count} (errors: {retry_error_count})")
    txt_out.append(f"Last attempt: {last_attempt}")
    txt_out.append(f"Last success: {last_success}")
    txt_out.append("")
    txt_out.append("Top countries (attempts):")
    for c, n in (breakdown.get("attempted") or []):
        txt_out.append(f"  - {c}: {n}")
    txt_out.append("")
    txt_out.append("Top countries (success):")
    for c, n in (breakdown.get("success") or []):
        txt_out.append(f"  - {c}: {n}")
    txt_out.append("")
    txt_out.append("Scanned projects (newest first, last 30):")
    for pid, url, title, score, decision, first_seen in scanned:
        sc = "—" if score is None else str(int(score))
        dec = "—" if decision is None else decision
        txt_out.append(f"  - {first_seen}  id={pid}  score={sc}  decision={dec}  {url}  {title}")
    txt_out.append("")
    txt_out.append("Unsuccessful bids (recent):")
    for when, pid, url, err in bid_failures:
        txt_out.append(f"  - {when}  {url}  project_id={pid}  {err}")
    txt_out.append("")

    with open(DASHBOARD_TXT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(txt_out))

