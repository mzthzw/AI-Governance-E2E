"""Assemble the AI-Gov web app (app/) into a single HTML document.

The app is plain HTML/CSS/JS with no runtime dependencies. This module inlines the
stylesheet, font, icons and scripts so the result works offline from file:// and
when served by `aigov serve`.

boot = {
  "mode": "file" | "server",
  "portfolio": bool,                # show the AI systems registry
  "reviews": [ {rid, meta, counts, files: {xlsx, json}, data?, script?} ],
}
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
SEARCH_ICON = ('<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="8"/>'
               '<path d="m21 21-4.3-4.3"/></svg>')


def _js_safe(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def render_app(boot: dict, title: str) -> str:
    tpl = (APP / "index.html").read_text(encoding="utf-8")
    font = base64.b64encode((APP / "assets" / "inter-var.woff2").read_bytes()).decode()
    css = (APP / "app.css").read_text(encoding="utf-8").replace("__FONT__", "data:font/woff2;base64," + font)
    assets = (APP / "assets" / "icons.js").read_text(encoding="utf-8")
    js = "\n".join(p.read_text(encoding="utf-8") for p in sorted((APP / "js").glob("*.js")))
    app = "(() => {\n" + js + "\n})();"
    out = tpl.replace("__TITLE__", title.replace("&", "&amp;").replace("<", "&lt;"))
    # replace placeholders one at a time; never feed inserted content to a later replace
    for key, val in (("/*__CSS__*/", css), ("__SEARCH_ICON__", SEARCH_ICON), ("/*__ASSETS__*/", assets),
                     ("/*__BOOT__*/null", _js_safe(boot)), ("/*__APP__*/", app)):
        head, sep, tail = out.partition(key)
        if not sep:
            raise RuntimeError(f"app template is missing {key}")
        out = head + val + tail
    return out


def lawbase_for(html_path: Path) -> str:
    """URL template for laws/<id>/text.js as seen from an HTML file written at html_path."""
    import os
    laws = ROOT / "laws"
    hp = Path(html_path).resolve()
    if ROOT in hp.parents:
        return os.path.relpath(laws, hp.parent).replace(os.sep, "/") + "/{id}/text.js"
    return laws.as_uri() + "/{id}/text.js"


def catalog_entry(data: dict, rid: str, files: dict | None = None, embed: bool = False, script: str | None = None) -> dict:
    e = {"rid": rid, "meta": data["meta"], "counts": data.get("counts", {}), "files": files or {}}
    if embed:
        e["data"] = data
    if script:
        e["script"] = script
    return e


def data_script(rid: str, data: dict) -> str:
    """A JS file that registers a dataset; lets an offline registry load reviews lazily with <script src>."""
    return f"(window.AIGOV_DATA=window.AIGOV_DATA||{{}})[{json.dumps(rid)}]={_js_safe(data)};\n"
