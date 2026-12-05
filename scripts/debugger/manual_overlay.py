"""Shared helpers for the user manual's screenshots and video: numbered callout boxes drawn around real page
elements (their exact on-page rectangles), and a caption bar for the video's subtitles.

Used by manual_shots.py and manual_video.py (Playwright, sync API).
"""

from __future__ import annotations

from typing import Any

ACCENT = "#d9480f"

OVERLAY_JS = """
(() => {
  if (window.__rf) return;
  const CSS = `
    .rf-box{position:absolute;border:3px solid %(c)s;border-radius:6px;z-index:2147483000;pointer-events:none;
            box-shadow:0 0 0 2px rgba(255,255,255,.85)}
    .rf-badge{position:absolute;min-width:24px;height:24px;padding:0 5px;border-radius:12px;background:%(c)s;color:#fff;
              font:bold 14px/24px system-ui,Segoe UI,Arial;text-align:center;z-index:2147483001;pointer-events:none;
              box-shadow:0 0 0 2px #fff}
    .rf-cap{position:fixed;left:50%%;bottom:28px;transform:translateX(-50%%);max-width:86%%;padding:12px 22px;
            background:rgba(10,10,14,.86);color:#fff;font:600 22px/1.35 system-ui,Segoe UI,Arial;border-radius:10px;
            text-align:center;z-index:2147483002;pointer-events:none}
    .rf-cap:empty{display:none}`;
  const ensure = () => {  // (re)insert the style and the caption bar: an init script runs before <head> exists
    if (!document.getElementById('rf-style') && (document.head || document.body)) {
      const s = document.createElement('style'); s.id = 'rf-style'; s.textContent = CSS;
      (document.head || document.body).appendChild(s);
    }
    if (!document.querySelector('.rf-cap') && document.body) {
      const c = document.createElement('div'); c.className = 'rf-cap'; document.body.appendChild(c);
    }
  };
  window.__rf = {
    ensure,
    clear() { document.querySelectorAll('.rf-box,.rf-badge').forEach(e => e.remove()); },
    box(el, label) {
      ensure();
      const r = el.getBoundingClientRect(); if (!r.width && !r.height) return false;
      const x = r.left + scrollX - 4, y = r.top + scrollY - 4;
      const b = document.createElement('div'); b.className = 'rf-box';
      Object.assign(b.style, {left: x + 'px', top: y + 'px', width: (r.width + 8) + 'px', height: (r.height + 8) + 'px'});
      document.body.appendChild(b);
      if (label !== null && label !== undefined && label !== '') {
        const g = document.createElement('div'); g.className = 'rf-badge'; g.textContent = label;
        Object.assign(g.style, {left: Math.max(2, x - 12) + 'px', top: Math.max(2, y - 12) + 'px'});
        document.body.appendChild(g);
      }
      return true;
    },
    caption(t) { ensure(); document.querySelector('.rf-cap').textContent = t || ''; },
  };
})();
""" % {"c": ACCENT}


def install(page: Any) -> None:
    page.add_init_script(OVERLAY_JS)
    page.evaluate(OVERLAY_JS)


def clear(page: Any) -> None:
    page.evaluate("() => window.__rf && window.__rf.clear()")


def mark(page: Any, items: list[tuple[str, Any]], *, scroll: bool = False) -> list[str]:
    """Draw a numbered box around each locator's first match. Returns the labels that were not found."""
    page.evaluate(OVERLAY_JS)
    missing = []
    for label, loc in items:
        try:
            el = loc.first
            if not el.count():
                missing.append(label)
                continue
            h = el.element_handle(timeout=3000)
            if scroll and label == items[0][0]:  # the first target to the screen's centre (clear of the caption bar)
                page.evaluate("(e) => e.scrollIntoView({block: 'center'})", h)
            if not page.evaluate("([e, l]) => window.__rf.box(e, l)", [h, label]):
                missing.append(label)
        except Exception:  # noqa: BLE001 - a missing callout is reported, not fatal
            missing.append(label)
    return missing


def caption(page: Any, text: str) -> None:
    page.evaluate(OVERLAY_JS)
    page.evaluate("(t) => window.__rf.caption(t)", text)
