"""Interactive self-contained HTML crash-log cluster report for LogSieve."""

from __future__ import annotations

import html
import json
from logsieve.sieve import SieveReport


def render_html_report(report: SieveReport) -> str:
    """Render an interactive dark-mode HTML error cluster and root-cause report."""
    payload = json.dumps(report.to_dict()).replace("</", "<\\/")
    earliest = report.earliest_root_cause
    status_col = "#ff5f6d" if report.clusters else "#2ee59d"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>LogSieve Crash Cluster Report</title>
<style>
  :root {{
    --bg:#090d18; --surface:#121a2e; --sec:#1a2644; --text:#eef4ff; --muted:#9fb0d0;
    --primary:#22d3ee; --accent:#ff6b4a; --ok:#2ee59d;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:Inter, ui-sans-serif, system-ui, sans-serif; background:var(--bg); color:var(--text); }}
  .bg {{ position:fixed; inset:0; z-index:-1; pointer-events:none; }}
  .wrap {{ max-width:1100px; margin:0 auto; padding:38px 24px 72px; }}
  .hero {{ background:linear-gradient(145deg, rgba(18,26,46,0.92), rgba(10,15,28,0.96));
    border:1px solid rgba(34,211,238,0.24); border-radius:22px; padding:30px; box-shadow:0 24px 60px rgba(0,0,0,0.45); }}
  .top {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:18px; }}
  .pill {{ display:inline-block; padding:5px 12px; border-radius:999px; font-size:12px; font-weight:700;
    background:rgba(34,211,238,0.14); color:var(--primary); border:1px solid rgba(34,211,238,0.35); }}
  h1 {{ margin:10px 0 4px; font-size:30px; }}
  .sub {{ margin:0; color:var(--muted); font-size:14px; }}
  .stat-box {{ padding:14px 22px; border-radius:16px; background:rgba(9,13,24,0.8); border:1px solid rgba(255,255,255,0.1); text-align:center; }}
  .stat-box .v {{ font-size:30px; font-weight:800; color:{status_col}; }}
  .stat-box .l {{ font-size:11px; color:var(--muted); letter-spacing:0.08em; font-weight:700; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(170px,1fr)); gap:14px; margin-top:22px; }}
  .kpi {{ background:rgba(26,38,68,0.58); border:1px solid rgba(255,255,255,0.08); border-radius:14px; padding:15px; transition:transform .2s; }}
  .kpi:hover {{ transform:translateY(-3px); border-color:rgba(34,211,238,0.45); }}
  .kpi .n {{ font-size:24px; font-weight:800; }}
  .kpi .t {{ font-size:12px; color:var(--muted); }}
  .root-box {{ margin-top:22px; padding:20px; border-radius:16px; background:rgba(255,107,74,0.12); border:1px solid rgba(255,107,74,0.4); }}
  .tabs {{ display:flex; flex-wrap:wrap; gap:8px; margin:24px 0 16px; }}
  .tab {{ border:1px solid rgba(255,255,255,0.1); background:var(--surface); color:var(--muted); padding:8px 14px; border-radius:10px; font-weight:600; cursor:pointer; }}
  .tab.active {{ background:linear-gradient(135deg, var(--primary), #3b82f6); color:#050b16; border-color:transparent; }}
  .grid {{ display:grid; gap:12px; }}
  .card {{ position:relative; background:var(--surface); border:1px solid rgba(255,255,255,0.09); border-radius:15px; padding:18px; overflow:hidden; }}
  .card::before {{ content:""; position:absolute; inset:0; background:radial-gradient(320px circle at var(--mx,50%) var(--my,50%), rgba(34,211,238,0.12), transparent 65%); opacity:0; transition:opacity .2s; pointer-events:none; }}
  .card:hover::before {{ opacity:1; }}
  pre {{ background:#090d18; border:1px solid rgba(255,255,255,0.08); border-radius:10px; padding:12px; overflow-x:auto; font-size:12px; color:#cbd5e1; }}
  .tag {{ display:inline-block; padding:3px 9px; border-radius:999px; font-size:11px; font-weight:800; background:rgba(255,107,74,0.18); color:#ff967f; }}
  .mono {{ font-family:ui-monospace, Consolas, monospace; font-size:13px; color:var(--primary); }}
  .empty {{ padding:28px; text-align:center; border-radius:14px; background:var(--surface); border:1px dashed rgba(46,229,157,0.35); color:var(--ok); }}
</style>
</head>
<body>
<div class="bg">
  <svg viewBox="0 0 1440 900" width="100%" height="100%" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <radialGradient id="s1" cx="15%" cy="15%" r="48%"><stop offset="0%" stop-color="#22d3ee" stop-opacity="0.22"/><stop offset="100%" stop-color="#090d18" stop-opacity="0"/></radialGradient>
      <radialGradient id="s2" cx="85%" cy="22%" r="44%"><stop offset="0%" stop-color="#ff6b4a" stop-opacity="0.16"/><stop offset="100%" stop-color="#090d18" stop-opacity="0"/></radialGradient>
    </defs>
    <rect width="1440" height="900" fill="url(#s1)"/>
    <rect width="1440" height="900" fill="url(#s2)"/>
    <path d="M0,745 C360,670 720,835 1080,730 C1240,685 1350,720 1440,765 L1440,900 L0,900 Z" fill="#121a2e" fill-opacity="0.65"/>
  </svg>
</div>
<div class="wrap">
  <section class="hero">
    <div class="top">
      <div>
        <span class="pill">LOGSIEVE • ZERO-LLM TRACEBACK CLUSTERER</span>
        <h1>Crash Log & CI Failure Clusters</h1>
        <p class="sub">Source: <code>{html.escape(report.source)}</code></p>
      </div>
      <div class="stat-box"><div class="v">{report.unique_clusters}</div><div class="l">UNIQUE CLUSTERS</div></div>
    </div>
    <div class="kpis">
      <div class="kpi"><div class="n">{report.total_lines}</div><div class="t">Total Log Lines</div></div>
      <div class="kpi"><div class="n" style="color:#ff967f">{report.error_lines}</div><div class="t">Error Trace Lines</div></div>
      <div class="kpi"><div class="n" style="color:#2ee59d">{report.noise_reduction_pct}%</div><div class="t">Noise Reduced</div></div>
      <div class="kpi"><div class="n" style="color:#22d3ee">{earliest.first_seen_line if earliest else '—'}</div><div class="t">Earliest Failure Line</div></div>
    </div>
    {f'<div class="root-box"><b>Earliest Causal Failure (line {earliest.first_seen_line}):</b> <span class="mono">{html.escape(earliest.root_exception)}</span><br/><small>{html.escape(earliest.hint)}</small></div>' if earliest else ''}
  </section>

  <div class="tabs">
    <button class="tab active" data-lang="ALL">All Clusters ({report.unique_clusters})</button>
    <button class="tab" data-lang="python">Python</button>
    <button class="tab" data-lang="javascript">JavaScript</button>
    <button class="tab" data-lang="generic">Generic</button>
  </div>
  <div class="grid" id="cards"></div>
</div>
<script>
const REPORT = {payload};
let lang = "ALL";
const esc = s => String(s||"").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
function render() {{
  const el = document.getElementById("cards");
  const rows = REPORT.clusters.filter(c => lang === "ALL" || c.language === lang);
  if (!rows.length) {{ el.innerHTML = '<div class="empty">Zero crash clusters found in this view.</div>'; return; }}
  el.innerHTML = rows.map(c => `
    <div class="card">
      <span class="tag">${{c.count}}x • ${{esc(c.language.toUpperCase())}}</span>
      <span class="mono" style="margin-left:10px">first line ${{c.first_seen_line}} (last ${{c.last_seen_line}})</span>
      <div style="margin:10px 0;font-weight:700">${{esc(c.root_exception)}}</div>
      ${{c.hint ? `<div style="margin-bottom:8px;font-size:13px;color:#2ee59d">Hint: ${{esc(c.hint)}}</div>` : ''}}
      <pre>${{esc(c.sample_trace)}}</pre>
    </div>`).join("");
  document.querySelectorAll(".card").forEach(c => c.addEventListener("mousemove", e => {{
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", `${{e.clientX - r.left}}px`);
    c.style.setProperty("--my", `${{e.clientY - r.top}}px`);
  }}));
}}
document.querySelectorAll(".tab").forEach(b => b.addEventListener("click", () => {{
  document.querySelectorAll(".tab").forEach(x => x.classList.remove("active"));
  b.classList.add("active"); lang = b.dataset.lang; render();
}}));
render();
</script>
</body>
</html>
"""
