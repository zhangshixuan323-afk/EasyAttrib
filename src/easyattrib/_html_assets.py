"""Self-contained icons, CSS and JavaScript for offline HTML reports."""

from base64 import b64encode
from importlib.resources import files


def _icon_uri(theme: str) -> str:
    """Embed the packaged SVG so the HTML can travel on its own."""
    svg = files("easyattrib").joinpath(f"icon-{theme}.svg").read_bytes()
    return "data:image/svg+xml;base64," + b64encode(svg).decode("ascii")


LIGHT_ICON = _icon_uri("light")
DARK_ICON = _icon_uri("dark")

REPORT_CSS = """\
:root {
  --bg: #f4f6f4;
  --surface: #ffffff;
  --surface-alt: #f7f9f7;
  --surface-code: #f0f3f0;
  --border: #d7e0da;
  --border-strong: #b8c7be;
  --text: #15231d;
  --text-muted: #52665d;
  --text-subtle: #6e8178;
  --accent: #1d5c46;
  --accent-hover: #164836;
  --accent-soft: #e6f2ec;
  --ok: #15803d;
  --ok-bg: #dcfce7;
  --ok-border: #86efac;
  --err: #b91c1c;
  --err-bg: #fee2e2;
  --err-border: #fca5a5;
  --gold: #a16207;
  --gold-bg: #fef3c7;
  --gold-border: #f59e0b;
  --match: #0f766e;
  --match-bg: #ccfbf1;
  --match-border: #14b8a6;
  --info: #1d4ed8;
  --info-bg: #dbeafe;
  --info-border: #93c5fd;
  --warn: #b45309;
  --warn-bg: #ffedd5;
  --shadow-sm: 0 1px 2px rgba(15, 35, 26, 0.05);
  --shadow-md: 0 6px 18px rgba(15, 35, 26, 0.06);
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;
  --font-sans: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
    "Noto Sans SC", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas,
    monospace;
}

[data-theme="dark"] {
  --bg: #0f1613;
  --surface: #16201c;
  --surface-alt: #1c2823;
  --surface-code: #111a16;
  --border: #283830;
  --border-strong: #394f44;
  --text: #e7f0eb;
  --text-muted: #9eb3a8;
  --text-subtle: #788f84;
  --accent: #4ade9a;
  --accent-hover: #6ee7b7;
  --accent-soft: #133528;
  --ok: #4ade80;
  --ok-bg: #0e2e1d;
  --ok-border: #1e6b40;
  --err: #f87171;
  --err-bg: #351618;
  --err-border: #7f1d1d;
  --gold: #fbbf24;
  --gold-bg: #35270c;
  --gold-border: #b45309;
  --match: #2dd4bf;
  --match-bg: #0f2f2d;
  --match-border: #0f766e;
  --info: #60a5fa;
  --info-bg: #14253e;
  --info-border: #1e40af;
  --warn: #fb923c;
  --warn-bg: #351e0e;
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.35);
  --shadow-md: 0 8px 24px rgba(0, 0, 0, 0.35);
}

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font: 14.5px/1.6 var(--font-sans);
  color: var(--text);
  background: var(--bg);
  -webkit-font-smoothing: antialiased;
}
[hidden] { display: none !important; }

/* Top bar */
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  background: color-mix(in srgb, var(--surface) 92%, transparent);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}
.topbar-inner {
  max-width: 1440px;
  margin: 0 auto;
  padding: 12px 24px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.brand-logo {
  width: 34px;
  height: 34px;
}
.brand-logo.dark, [data-theme="dark"] .brand-logo.light { display: none; }
[data-theme="dark"] .brand-logo.dark { display: block; }
.brand h1 {
  margin: 0;
  font: 600 15px/1.3 var(--font-sans);
  letter-spacing: 0;
}
.brand h1 strong {
  font: 700 23px/1.2 Constantia, Georgia, serif;
  margin-right: 6px;
}
.mode-pill {
  font-size: 11.5px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  border: 1px solid color-mix(in srgb, var(--accent) 25%, transparent);
}
.topbar-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.meta-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  background: var(--surface-alt);
  border: 1px solid var(--border);
  color: var(--text-muted);
}
.chip strong { color: var(--text); font-weight: 600; }

/* Buttons & inputs */
.btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font: 500 12.5px/1.2 var(--font-sans);
  padding: 7px 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
  transition: background 0.14s, border-color 0.14s, transform 0.08s;
}
.btn:hover { background: var(--surface-alt); border-color: var(--accent); }
.btn:active { transform: translateY(1px); }
.btn-primary {
  background: var(--accent);
  color: #ffffff;
  border-color: var(--accent);
}
[data-theme="dark"] .btn-primary { color: #0b1c14; font-weight: 600; }
.btn-primary:hover {
  background: var(--accent-hover);
  border-color: var(--accent-hover);
}
.btn-xs { padding: 4px 8px; font-size: 11.5px; }
.btn-pill { border-radius: 999px; padding: 4px 10px; font-size: 12px; }
.btn-pill.active {
  background: var(--accent);
  color: #ffffff;
  border-color: var(--accent);
}
[data-theme="dark"] .btn-pill.active { color: #0b1c14; font-weight: 600; }

input, select {
  font: 13px/1.4 var(--font-sans);
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  padding: 7px 10px;
}
input:focus, select:focus {
  outline: 2px solid color-mix(in srgb, var(--accent) 35%, transparent);
  border-color: var(--accent);
}

/* Main container */
.shell {
  max-width: 1440px;
  margin: 0 auto;
  padding: 20px 24px 48px;
}
.run-banner {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px 18px;
  margin-bottom: 16px;
  color: var(--text-muted);
  font-size: 12.5px;
}
.run-banner p { margin: 2px 0; }
.run-path { font-family: var(--font-mono); color: var(--text); font-size: 12px; }
.scope-banner {
  background: var(--info-bg);
  border: 1px solid var(--info-border);
  color: var(--info);
  padding: 7px 12px;
  border-radius: var(--radius-sm);
  font-size: 12.5px;
  font-weight: 500;
  margin-bottom: 14px;
}

/* Executive KPI Grid */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}
.kpi-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 14px 16px;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.kpi-card.hero {
  border-color: color-mix(in srgb, var(--accent) 45%, var(--border));
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--accent-soft) 55%, var(--surface)),
    var(--surface)
  );
}
.kpi-label {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}
.kpi-value {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
}
.kpi-sub {
  font-size: 12px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 10px;
}
.progress-track {
  height: 6px;
  width: 100%;
  border-radius: 999px;
  background: var(--surface-code);
  overflow: hidden;
  margin-top: 2px;
}
.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--accent);
}
.delta {
  font-size: 11.5px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  font-variant-numeric: tabular-nums;
}
.delta-up { background: var(--ok-bg); color: var(--ok); }
.delta-down { background: var(--err-bg); color: var(--err); }
.delta-flat { background: var(--surface-code); color: var(--text-muted); }

/* Analytics Row */
.analytics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(310px, 100%), 1fr));
  gap: 12px;
  margin-bottom: 14px;
}
.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 14px 16px;
  box-shadow: var(--shadow-sm);
}
.panel-title {
  margin: 0 0 10px;
  font-size: 12.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.stacked-bar {
  display: flex;
  height: 14px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--surface-code);
  margin-bottom: 10px;
}
.stacked-seg { height: 100%; min-width: 2px; }
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-size: 12px;
  color: var(--text-muted);
}
.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-variant-numeric: tabular-nums;
}
.dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  display: inline-block;
  flex-shrink: 0;
}
.hist-svg { width: 100%; height: 86px; display: block; }
.hist-bar { fill: var(--accent); opacity: 0.85; rx: 3; }
.hist-bar.exact { fill: var(--match); opacity: 0.95; }
.hist-bar.miss { fill: var(--err); opacity: 0.72; }
.hist-label { font: 600 10.5px var(--font-sans); fill: var(--text-muted); }
.hist-val { font: 700 10.5px var(--font-mono); fill: var(--text); }

.diff-pills {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}
.diff-tile {
  border: 1px solid var(--border);
  background: var(--surface-alt);
  border-radius: var(--radius-sm);
  padding: 8px 10px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.14s, transform 0.08s;
}
.diff-tile:hover { border-color: var(--accent); transform: translateY(-1px); }
.diff-tile .n {
  display: block;
  font-size: 20px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}
.diff-tile .lbl {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
}
.diff-tile.improved .n { color: var(--ok); }
.diff-tile.regressed .n { color: var(--err); }
.diff-tile.changed .n { color: var(--info); }

/* Raw protocol/metrics drawers */
.drawer-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 18px;
}
.drawer-row > details {
  flex: 1 1 320px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 10px 14px;
}

/* Split Workspace */
.workspace {
  display: grid;
  grid-template-columns: 296px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}
.sidebar {
  position: sticky;
  top: 66px;
  max-height: calc(100vh - 84px);
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}
.sidebar-controls {
  padding: 12px;
  border-bottom: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: var(--surface-alt);
}
.sidebar-controls label {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: var(--text-muted);
}
.filter-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.quick-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.count-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: var(--text-muted);
  margin: 2px 0 0;
}
#count { margin: 0; font-weight: 600; color: var(--text); }
.kbd-hint {
  padding: 6px 12px;
  border-top: 1px solid var(--border);
  background: var(--surface-alt);
  font-size: 11px;
  color: var(--text-subtle);
  display: flex;
  flex-wrap: wrap;
  gap: 6px 10px;
}
kbd {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--text);
}

.nav-list {
  overflow-y: auto;
  flex: 1;
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 9px;
  border-radius: var(--radius-sm);
  text-decoration: none;
  color: var(--text);
  font-size: 12.5px;
  border: 1px solid transparent;
  transition: background 0.12s, border-color 0.12s;
}
.nav-item:hover { background: var(--surface-alt); border-color: var(--border); }
.nav-item.active {
  background: var(--accent-soft);
  border-color: color-mix(in srgb, var(--accent) 45%, transparent);
}
.nav-id {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-mono);
  font-size: 11.5px;
}
.nav-meta {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

/* Sample cards */
.cards { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
article.sample-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 20px 22px;
  box-shadow: var(--shadow-sm);
  scroll-margin-top: 76px;
  transition: border-color 0.15s, box-shadow 0.15s;
}
article.sample-card.focused {
  border-color: var(--accent);
  box-shadow: var(--shadow-md);
}
.card-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 14px;
}
.card-title-group { min-width: 0; flex: 1; }
.card-header h2 {
  margin: 0 0 6px;
  font-size: 16px;
  font-weight: 700;
  font-family: var(--font-mono);
  overflow-wrap: anywhere;
  line-height: 1.3;
}
.badge-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin: 0;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  border: 1px solid transparent;
}
.pill-ok { background: var(--ok-bg); color: var(--ok); border-color: var(--ok-border); }
.pill-err {
  background: var(--err-bg);
  color: var(--err);
  border-color: var(--err-border);
}
.pill-gold {
  background: var(--gold-bg);
  color: var(--gold);
  border-color: var(--gold-border);
}
.pill-match {
  background: var(--match-bg);
  color: var(--match);
  border-color: var(--match-border);
}
.pill-info {
  background: var(--info-bg);
  color: var(--info);
  border-color: var(--info-border);
}
.pill-neutral {
  background: var(--surface-alt);
  color: var(--text-muted);
  border-color: var(--border);
}
.card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
.question-box {
  background: var(--surface-alt);
  border-left: 3px solid var(--accent);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  padding: 11px 14px;
  margin: 0 0 14px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.question-label {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
  margin-bottom: 3px;
}

/* Attribution comparison columns */
.columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin: 14px 0;
}
.attrib-box {
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.attrib-box.gold-box { border-top: 3px solid var(--gold-border); }
.attrib-box.pred-ok { border-top: 3px solid var(--ok-border); }
.attrib-box.pred-err { border-top: 3px solid var(--err-border); }
.attrib-box h3 {
  margin: 0;
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.kv-grid {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 5px 12px;
  align-items: baseline;
  font-size: 13px;
}
.kv-k {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-muted);
  white-space: nowrap;
}
.kv-v { font-family: var(--font-mono); font-size: 12.5px; overflow-wrap: anywhere; }
.reason-text {
  font-size: 13px;
  line-height: 1.55;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 8px 10px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 180px;
  overflow-y: auto;
}
.error-callout {
  background: var(--err-bg);
  border: 1px solid var(--err-border);
  color: var(--err);
  border-radius: var(--radius-sm);
  padding: 8px 10px;
  font-family: var(--font-mono);
  font-size: 12px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.baseline-strip {
  background: var(--surface-alt);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-sm);
  padding: 9px 12px;
  margin-bottom: 12px;
  font-size: 12.5px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

/* Trajectory minimap & timeline */
.minimap {
  display: flex;
  align-items: stretch;
  gap: 2px;
  padding: 8px 10px;
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  margin: 10px 0 12px;
  overflow-x: auto;
}
.mm-cell {
  flex: 1 0 8px;
  min-width: 8px;
  max-width: 28px;
  height: 16px;
  border-radius: 3px;
  background: var(--border);
  text-decoration: none;
  transition: transform 0.1s, opacity 0.1s;
}
.mm-cell:hover { transform: scaleY(1.25); opacity: 0.9; }
.mm-cell.gold { background: var(--gold-border); }
.mm-cell.pred { background: var(--err); }
.mm-cell.both { background: var(--match-border); }
.mm-cell.nonattr { opacity: 0.45; }

.traj-toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin: 6px 0 10px;
  font-size: 12px;
  color: var(--text-muted);
}
ol.timeline {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
li.step {
  border: 1px solid var(--border);
  border-left: 3px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  padding: 10px 12px;
  scroll-margin-top: 84px;
}
li.step.step-gold {
  border-color: var(--gold-border);
  border-left-width: 4px;
  background: color-mix(in srgb, var(--gold-bg) 42%, var(--surface));
}
li.step.step-pred {
  border-color: var(--err-border);
  border-left-width: 4px;
  background: color-mix(in srgb, var(--err-bg) 38%, var(--surface));
}
li.step.step-both {
  border-color: var(--match-border);
  border-left-width: 4px;
  background: color-mix(in srgb, var(--match-bg) 45%, var(--surface));
}
li.step.step-nonattr { opacity: 0.72; border-style: dashed; }
.step-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 10px;
  margin-bottom: 6px;
}
.step-who {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
}
.step-idx {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--surface-code);
  color: var(--text-muted);
}
.actor-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  display: inline-block;
  flex-shrink: 0;
}
.step-markers { display: inline-flex; flex-wrap: wrap; gap: 5px; }
.step-body {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.55;
  background: var(--surface-code);
  padding: 9px 11px;
  border-radius: var(--radius-sm);
  max-height: 360px;
  overflow-y: auto;
}

/* Calls inspector */
.calls-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 8px;
}
.call-item {
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-alt);
  padding: 8px 12px;
}
.call-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  font-weight: 600;
}
.call-msg {
  margin-top: 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  overflow: hidden;
}
.call-role {
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  background: var(--surface-code);
  color: var(--text-muted);
  border-bottom: 1px solid var(--border);
}
.call-role.role-assistant { background: var(--accent-soft); color: var(--accent); }
.call-msg pre {
  margin: 0;
  border-radius: 0;
  background: transparent;
  max-height: 260px;
  overflow-y: auto;
}

/* Details & code */
details { margin: 8px 0; }
summary {
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
  color: var(--accent);
  user-select: none;
  padding: 3px 0;
}
summary:hover { text-decoration: underline; }
pre {
  margin: 6px 0 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.5;
  background: var(--surface-code);
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  color: var(--text);
}
.empty-state {
  background: var(--surface);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-lg);
  padding: 36px 24px;
  text-align: center;
  color: var(--text-muted);
}

@media (max-width: 980px) {
  .workspace { grid-template-columns: 1fr; }
  .sidebar { position: static; max-height: none; }
  .nav-list { max-height: 220px; }
}
@media (max-width: 680px) {
  .shell { padding: 14px 12px 36px; }
  .topbar-inner { padding: 10px 12px; }
  .columns { grid-template-columns: 1fr; }
  .diff-pills { grid-template-columns: repeat(2, 1fr); }
  article.sample-card { padding: 14px; }
}
"""

REPORT_JS = """\
(function () {
  const root = document.documentElement;
  const search = document.getElementById('search');
  const statusEl = document.getElementById('status');
  const outcomeEl = document.getElementById('outcome');
  const changeEl = document.getElementById('change');
  const countEl = document.getElementById('count');
  const emptyEl = document.getElementById('empty-filter');
  const cards = Array.from(document.querySelectorAll('article.sample-card'));
  const navItems = new Map(
    Array.from(document.querySelectorAll('.nav-item')).map(a => [a.dataset.target, a])
  );
  let activeIdx = -1;

  function loadTheme() {
    try {
      const saved = localStorage.getItem('easyattrib-theme');
      if (saved === 'dark' || saved === 'light') {
        root.setAttribute('data-theme', saved);
      }
    } catch (_) {}
    syncThemeButton();
  }
  function syncThemeButton() {
    const btn = document.getElementById('theme-toggle');
    if (!btn) return;
    const dark = root.getAttribute('data-theme') === 'dark';
    btn.textContent = dark ? 'Light mode' : 'Dark mode';
  }
  function toggleTheme() {
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('easyattrib-theme', next); } catch (_) {}
    syncThemeButton();
  }
  const themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) themeBtn.addEventListener('click', toggleTheme);
  loadTheme();

  function syncQuickPills() {
    document.querySelectorAll('.quick-pill').forEach(btn => {
      const mode = btn.dataset.quick;
      let active = false;
      if (mode === 'all') {
        active = !outcomeEl.value && !changeEl.value && !statusEl.value;
      } else if (mode === 'incorrect' || mode === 'correct') {
        active = outcomeEl.value === mode && !changeEl.value;
      } else if (mode === 'improved' || mode === 'regressed') {
        active = changeEl.value === mode;
      }
      btn.classList.toggle('active', active);
    });
  }

  function filter() {
    const q = (search.value || '').trim().toLowerCase();
    let shown = 0;
    for (const card of cards) {
      const matchesText = !q || card.textContent.toLowerCase().includes(q);
      const matchesStatus = !statusEl.value || card.dataset.status === statusEl.value;
      const matchesOutcome =
        !outcomeEl.value || card.dataset.outcome === outcomeEl.value;
      const matchesChange = !changeEl.value || card.dataset.change === changeEl.value;
      const visible = matchesText && matchesStatus && matchesOutcome && matchesChange;
      card.hidden = !visible;
      const nav = navItems.get(card.id);
      if (nav) nav.hidden = !visible;
      if (visible) shown++;
    }
    countEl.textContent = shown + ' samples shown';
    if (emptyEl) emptyEl.hidden = shown > 0 || cards.length === 0;
    syncQuickPills();
  }

  for (const field of [search, statusEl, outcomeEl, changeEl]) {
    field.addEventListener('input', filter);
    field.addEventListener('change', filter);
  }

  const errBtn = document.getElementById('errors');
  if (errBtn) {
    errBtn.addEventListener('click', () => {
      outcomeEl.value = outcomeEl.value === 'incorrect' ? '' : 'incorrect';
      filter();
    });
  }

  document.querySelectorAll('.quick-pill').forEach(btn => {
    btn.addEventListener('click', () => {
      const mode = btn.dataset.quick;
      if (mode === 'all') {
        statusEl.value = '';
        outcomeEl.value = '';
        changeEl.value = '';
      } else if (mode === 'incorrect' || mode === 'correct') {
        changeEl.value = '';
        outcomeEl.value = outcomeEl.value === mode ? '' : mode;
      } else {
        outcomeEl.value = '';
        changeEl.value = changeEl.value === mode ? '' : mode;
      }
      filter();
    });
  });

  document.querySelectorAll('.diff-tile').forEach(tile => {
    tile.addEventListener('click', () => {
      const val = tile.dataset.changeFilter;
      changeEl.value = changeEl.value === val ? '' : val;
      filter();
    });
  });

  function setActiveCard(card) {
    cards.forEach(c => c.classList.remove('focused'));
    navItems.forEach(a => a.classList.remove('active'));
    if (!card) return;
    card.classList.add('focused');
    const nav = navItems.get(card.id);
    if (nav) {
      nav.classList.add('active');
      nav.scrollIntoView({ block: 'nearest' });
    }
    card.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  navItems.forEach((a, id) => {
    a.addEventListener('click', ev => {
      ev.preventDefault();
      const target = document.getElementById(id);
      if (target) {
        const visible = cards.filter(c => !c.hidden);
        activeIdx = visible.indexOf(target);
        setActiveCard(target);
      }
    });
  });

  document.querySelectorAll('.traj-focus-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const card = btn.closest('article.sample-card');
      const focused = btn.dataset.focused === '1';
      const next = !focused;
      btn.dataset.focused = next ? '1' : '0';
      btn.textContent = next ? 'Show all steps' : 'Focus marked (+/-2)';
      btn.classList.toggle('active', next);
      card.querySelectorAll('li.step').forEach(li => {
        if (next) {
          li.hidden = li.dataset.near !== '1';
        } else {
          li.hidden = false;
        }
      });
    });
  });

  const expandBtn = document.getElementById('expand-all');
  const collapseBtn = document.getElementById('collapse-all');
  if (expandBtn) {
    expandBtn.addEventListener('click', () => {
      document.querySelectorAll('article.sample-card details').forEach(d => {
        d.open = true;
      });
    });
  }
  if (collapseBtn) {
    collapseBtn.addEventListener('click', () => {
      document.querySelectorAll('article.sample-card details').forEach(d => {
        d.open = false;
      });
    });
  }

  document.addEventListener('keydown', ev => {
    const tag = (ev.target && ev.target.tagName) || '';
    if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') {
      if (ev.key === 'Escape') {
        search.value = '';
        search.blur();
        filter();
      }
      return;
    }
    if (ev.key === '/') {
      ev.preventDefault();
      search.focus();
    } else if (ev.key === 'e') {
      outcomeEl.value = outcomeEl.value === 'incorrect' ? '' : 'incorrect';
      filter();
    } else if (ev.key === 't') {
      toggleTheme();
    } else if (ev.key === 'j' || ev.key === 'k') {
      const visible = cards.filter(c => !c.hidden);
      if (!visible.length) return;
      activeIdx = ev.key === 'j'
        ? Math.min(activeIdx + 1, visible.length - 1)
        : Math.max(activeIdx - 1, 0);
      setActiveCard(visible[activeIdx]);
    }
  });

  filter();
})();
"""
