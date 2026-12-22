"""The local app server behind `aigov serve`.

Read API (always on)
  GET  /                                    the app (portfolio of every system + knowledge base)
  GET  /api/kb                              knowledge-base explorer dataset
  GET  /api/review/<rid>                    a built review dataset
  GET  /api/catalog                         the list of builds (refreshed after edits)
  GET  /r/<path>.html, /f/<path>            built HTML, downloads (xlsx/json/md) and evidence files

Write API (registry mode only, 127.0.0.1 only, needs the per-run token the page carries)
  GET  /api/systems/<slug>                  settings, the options to choose from, etag
  GET  /api/systems/<slug>/activity         requests to the agent + change history
  POST /api/systems/<slug>/preview          {patch} -> impact of a settings change, nothing written
  POST /api/systems/<slug>/settings         {patch, etag} -> write assessment.json (409 if it changed meanwhile)
  POST /api/systems/<slug>/requests         {kind, targets, paths, note} -> queue work for the coding agent
  POST /api/systems/<slug>/requests/<id>/cancel
  POST /api/systems/<slug>/tests            {name, kind, ..., url | filename + content_b64 | path} -> attach results
  POST /api/systems/<slug>/findings/<id>    {status, note, etag} -> record a reviewer decision
  GET  /api/systems/<slug>/update           what changed since the last review (code, law, dates) and the re-check plan
  POST /api/systems/<slug>/update           {note, paths} -> queue that re-check for the coding agent
  POST /api/systems/<slug>/incidents        {title, kinds, aware, ...} -> log an incident
  POST /api/systems/<slug>/incidents/<id>   {action: report|not-required|close|reopen|note, rule, on, ref, note}

Every write goes to reviews/<slug>/assessment.json (or requests/), is logged in history.jsonl, rebuilds the
working copy and, with --commit, is committed to git. With --agent CMD, each new request runs CMD with
the request brief so the coding agent acts on it straight away; otherwise it waits for `aigov inbox`.
"""
from __future__ import annotations

import base64
import http.server
import json
import os
import queue
import re
import secrets
import shlex
import socketserver
import subprocess
import threading
import traceback
import urllib.parse
import webbrowser
from pathlib import Path

import app_render
import build_review
import kb as kbmod
import lifecycle as lcm
import questions as qmod
import system as sysm

ROOT, REVIEWS = sysm.ROOT, sysm.REVIEWS
MAX_UPLOAD = 25 * 1024 * 1024


def _options(kb) -> dict:
    tags = json.loads((ROOT / "schemas/system-profile.schema.json").read_text())["properties"]
    return {
        "jurisdictions": [{k: j.get(k) for k in ("id", "name", "region", "kind", "status", "confidence", "last_verified")}
                          for j in kb.registry["jurisdictions"]],
        "presets": {k: v for k, v in kb.registry.get("presets", {}).items() if k != "baseline"},
        "tags": tags["tags"]["items"]["enum"],
        "roles": tags["roles"]["items"]["enum"],
        "stages": lcm.STAGES, "incident_kinds": lcm.KINDS, "incident_flags": lcm.FLAGS, "incident_severities": lcm.INC_SEVERITIES,
        "default_review_days": lcm.DEFAULT_REVIEW_DAYS,
    }


def settings_of(data: dict) -> dict:
    m, p = data["meta"], data.get("profile", {})
    return {"name": m["system"], "owner": m.get("owner", ""), "jurisdictions": m.get("jurisdictions", []),
            "resolved": p.get("jurisdictions_in_scope", []), "tags": p.get("tags", []), "roles": p.get("roles", []),
            "scope": m.get("scope") or {"include": [], "exclude": []}, "target": m.get("target", ""),
            "overrides": data.get("provision_overrides", []), "lifecycle": m.get("lifecycle") or {}}


class Agent:
    """Runs the user's coding-agent command on each new request, one at a time."""

    def __init__(self, cmd: str | None, commit: bool):
        self.cmd, self.commit, self.q = cmd, commit, queue.Queue()
        self.current: str | None = None
        if cmd:
            threading.Thread(target=self._loop, daemon=True).start()

    def submit(self, s: sysm.System, r: dict) -> None:
        if self.cmd:
            self.q.put((s.slug, r["id"]))

    def _loop(self):
        while True:
            slug, rid = self.q.get()
            try:
                self._run(sysm.System(REVIEWS / slug / "assessment.json"), rid)
            except Exception:
                traceback.print_exc()
            finally:
                self.current = None

    def _run(self, s: sysm.System, rid: str) -> None:
        r = s.request(rid)
        if not r or r["status"] != "pending":
            return
        self.current = rid
        r["agent"] = self.cmd
        text = sysm.begin_request(s, r)
        r = s.request(rid) or r
        bpath = s.req_dir / f"{rid}.md"
        prompt = (f"Act on AI-Gov request {rid} from the review app. Work in {ROOT}. Follow the brief exactly and stay inside its scope. "
                  f"The code base under review is READ-ONLY: never create, modify or delete files in it; write only through ./aigov. "
                  f"Finish by running the `./aigov inbox --done {rid}` command the brief gives.\n\n" + text)
        cmd = self.cmd
        if "{brief}" in cmd or "{prompt}" in cmd:
            cmd = cmd.replace("{brief}", shlex.quote(str(bpath))).replace("{prompt}", shlex.quote(prompt))
        else:
            cmd = f"{cmd} {shlex.quote(prompt)}"
        env = dict(os.environ, AIGOV_ACTOR=f"agent:{rid}", AIGOV_REQUEST=rid)
        print(f"[agent] {rid}: {sysm.describe_request(r)}", flush=True)
        with open(s.req_dir / f"{rid}.log", "w", encoding="utf-8") as log:
            log.write(f"$ {self.cmd} <brief {bpath.name}>\n\n")
            log.flush()
            rc = subprocess.run(cmd, shell=True, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        r = s.request(rid) or r
        if r["status"] == "in-progress":
            r = sysm.finish_request(s, r, rc == 0, f"Agent exited with code {rc}" if rc else "Agent finished without closing the request", who=f"agent:{rid}")
        print(f"[agent] {rid}: {r['status']}", flush=True)
        try:
            sysm.build_working(s)
        except ValueError as e:
            print(f"[agent] rebuild failed: {e}", flush=True)
        if self.commit:
            sysm.git_commit([s.dir, REVIEWS / "index.html", REVIEWS / "README.md"], f"Review {s.load()['meta']['system']}: agent {r['status']} {rid}")


def serve(a) -> int:
    base = (Path(a.dir) if getattr(a, "dir", None) else REVIEWS).resolve()
    editable = base == REVIEWS.resolve()
    if editable:
        REVIEWS.mkdir(exist_ok=True)
        for s in sysm.systems():  # make sure every living record has a current build
            if not (s.dir / "current" / "review.data.json").exists() or (s.dir / "current" / "review.data.json").stat().st_mtime < s.apath.stat().st_mtime:
                try:
                    sysm.build_working(s)
                except ValueError as e:
                    print(f"{s.slug}: not built ({e})")
    token = secrets.token_urlsafe(18)
    agent = Agent(getattr(a, "agent", None), getattr(a, "commit", False))
    kb_cache: dict = {}
    write_lock = threading.Lock()

    def catalog():
        return sysm.find_reviews(base)

    def after_write(s: sysm.System, msg: str):
        try:
            sysm.build_working(s)
        except ValueError as e:
            print(f"rebuild failed: {e}", flush=True)
        if getattr(a, "commit", False):
            out = sysm.git_commit([s.dir, REVIEWS / "index.html", REVIEWS / "README.md"], f"Review {s.load()['meta']['system']}: {msg}")
            print(f"[git] {out}", flush=True)

    pending_rebuild: dict = {}

    def rebuild_soon(s: sysm.System, msg: str, delay: float = 1.5):
        """Answers come in quick succession: rebuild once they pause, off the request thread."""
        t = pending_rebuild.pop(s.slug, None)
        if t:
            t.cancel()
            msg = "answers"

        def run():
            pending_rebuild.pop(s.slug, None)
            with write_lock:
                after_write(s, msg)
        pending_rebuild[s.slug] = threading.Timer(delay, run)
        pending_rebuild[s.slug].daemon = True
        pending_rebuild[s.slug].start()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, body: bytes, ctype: str, code: int = 200, extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200):
            return self._send(json.dumps(obj, ensure_ascii=False, default=str).encode(), "application/json", code)

        def _err(self, code: int, msg: str):
            return self._json({"error": msg}, code)

        def _safe(self, rel: str) -> Path | None:
            p = (base / urllib.parse.unquote(rel)).resolve()
            return p if p.is_file() and base in p.parents else None

        def _system(self, slug: str) -> sysm.System | None:
            if not editable or "/" in slug or slug.startswith((".", "_")):
                return None
            p = REVIEWS / slug / "assessment.json"
            return sysm.System(p) if p.exists() else None

        # ------------------------------------------------------------- GET
        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path
            if path in ("/", "/index.html"):
                boot = {"mode": "server", "portfolio": True, "editable": editable, "token": token if editable else None, "lawbase": "/law/{id}.js",
                        "agent": bool(agent.cmd), "reviews": catalog()}
                return self._send(app_render.render_app(boot, "AI systems · AI-Gov").encode(), "text/html; charset=utf-8")
            if path == "/api/kb":
                if "kb" not in kb_cache:
                    kb_cache["kb"] = json.dumps(sysm.explorer_data(), ensure_ascii=False).encode()
                return self._send(kb_cache["kb"], "application/json")
            if path == "/api/catalog":
                return self._json({"reviews": catalog()})
            if path.startswith("/api/review/"):
                p = self._safe(urllib.parse.unquote(path[len("/api/review/"):]) + ".data.json")
                if p:
                    return self._send(p.read_bytes(), "application/json")
            if path.startswith("/api/systems/"):
                parts = path[len("/api/systems/"):].strip("/").split("/")
                s = self._system(urllib.parse.unquote(parts[0]))
                if not s:
                    return self._err(404, "no such system")
                if len(parts) == 1:
                    data = s.load()
                    return self._json({"slug": s.slug, "etag": s.etag(), "settings": settings_of(data), "options": _options(kbmod.load()),
                                       "components": [{"id": c["id"], "name": c["name"], "kind": c.get("kind"), "location": c.get("location", "")}
                                                      for c in data.get("components", [])]})
                if parts[1] == "activity":
                    built = s.dir / "current" / "review.data.json"
                    return self._json({"etag": s.etag(), "build": built.stat().st_mtime_ns if built.exists() else 0,
                                       "requests": s.requests(), "history": s.history(150),
                                       "agent": bool(agent.cmd), "running": agent.current})
                if parts[1] == "update":
                    return self._json(lcm.plan(s, kbmod.load(), scan=True))
                if parts[1] == "questions":
                    data = s.load()
                    return self._json({"etag": s.etag(), "questions": qmod.collect(data, kbmod.load(), qmod.articles_for(s)),
                                       "answers": list(reversed(data.get("answers", [])))[:100], "groups": qmod.GROUP_LABEL})
                if parts[1] == "requests" and len(parts) == 4 and parts[3] in ("brief", "log"):
                    p = s.req_dir / f"{parts[2]}.{'md' if parts[3] == 'brief' else 'log'}"
                    if p.exists() and p.parent == s.req_dir:
                        return self._send(p.read_bytes(), "text/plain; charset=utf-8")
                    return self._err(404, "not found")
            if path.startswith("/law/") and path.endswith(".js"):
                lid = urllib.parse.unquote(path[len("/law/"):-3])
                p = kbmod.ROOT / "laws" / lid / "text.js"
                if re.fullmatch(r"[a-z0-9-]+", lid) and p.exists():
                    return self._send(p.read_bytes(), "application/javascript; charset=utf-8")
                return self._err(404, "no such law text")
            if path == "/kb":
                return self._send(b"", "text/plain", 302, {"Location": "/#/kb/obligations"})
            if path.startswith("/r/"):
                p = self._safe(path[3:])
                if p and p.suffix == ".html":
                    return self._send(p.read_bytes(), "text/html; charset=utf-8")
            if path.startswith("/f/"):
                p = self._safe(path[3:])
                if p and (p.suffix in (".xlsx", ".json", ".md") or p.parent.name == "evidence"):
                    ct = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          ".json": "application/json", ".md": "text/markdown; charset=utf-8"}.get(p.suffix, "application/octet-stream")
                    return self._send(p.read_bytes(), ct, extra={"Content-Disposition": f'attachment; filename="{p.name}"'})
            self._send(b"Not found", "text/plain", 404)

        # ------------------------------------------------------------- POST
        def do_POST(self):
            if not editable:
                return self._err(403, "read-only: serve the registry to edit")
            host = (self.headers.get("Host") or "").split(":")[0]
            origin = self.headers.get("Origin")
            if host not in ("127.0.0.1", "localhost") or (origin and urllib.parse.urlparse(origin).hostname not in ("127.0.0.1", "localhost")):
                return self._err(403, "local requests only")
            if not secrets.compare_digest(self.headers.get("X-AIGov-Token", ""), token):
                return self._err(403, "missing or wrong token: reload the page")
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_UPLOAD * 1.4:
                return self._err(413, "file too large (25 MB max): link it by path or URL instead")
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._err(400, "invalid JSON")
            parts = urllib.parse.urlparse(self.path).path[len("/api/systems/"):].strip("/").split("/")
            if not self.path.startswith("/api/systems/") or len(parts) < 2:
                return self._err(404, "not found")
            s = self._system(urllib.parse.unquote(parts[0]))
            if not s:
                return self._err(404, "no such system")
            who = "app"
            try:
                with write_lock:
                    return self._post(s, parts[1:], body, who)
            except sysm.Conflict as e:
                return self._json({"error": str(e), "etag": s.etag()}, 409)
            except ValueError as e:
                return self._err(400, str(e))
            except Exception as e:  # pragma: no cover
                traceback.print_exc()
                return self._err(500, str(e))

        def _post(self, s: sysm.System, parts: list[str], body: dict, who: str):
            kb = kbmod.load()
            action = parts[0]
            if action == "preview":
                return self._json(sysm.preview(s.load(), body.get("patch") or {}, kb))
            if action == "settings":
                data = s.load()
                patch = body.get("patch") or {}
                pv = sysm.preview(data, patch, kb)
                changes = sysm.apply_settings(data, patch, kb)
                if not changes:
                    return self._json({"changes": [], "etag": s.etag()})
                etag = s.save(data, "settings", "; ".join(changes), {"patch": patch}, expect_etag=body.get("etag"), who=who)
                req = None
                if pv["new_unassessed"] and body.get("queue_new", True):
                    req = s.add_request("assess", {"controls": pv["new_unassessed"]}, note="Newly relevant after: " + "; ".join(changes), source=who)
                    agent.submit(s, req)
                after_write(s, "; ".join(changes))
                return self._json({"changes": changes, "etag": s.etag() if req else etag, "request": req, "catalog": catalog()})
            if action == "answers":
                items = body.get("answers") or [body]
                arts = qmod.articles_for(s) if any(str(i.get("id", "")).startswith("article:") for i in items) else []
                done, reqs, errors = [], [], []
                for i, it in enumerate(items):
                    try:
                        r = qmod.answer(s, str(it.get("id", "")), it.get("choice"), it.get("text") or "", who, queue=body.get("queue_new", True),
                                        expect_etag=body.get("etag") if i == 0 else None, articles=arts, kb=kb)
                    except ValueError as e:
                        errors.append(f"{it.get('id')}: {e}")
                        continue
                    done.append({"id": r["question"]["id"], "message": r["message"]})
                    if r["request"]:
                        reqs.append(r["request"])
                        agent.submit(s, r["request"])
                if not done and errors:
                    raise ValueError("; ".join(errors))
                rebuild_soon(s, f"{len(done)} answer(s)")
                return self._json({"answered": done, "errors": errors, "requests": reqs, "etag": s.etag()})
            if action == "requests" and len(parts) == 1:
                kind = body.get("kind", "recheck")
                if kind not in ("recheck", "assess"):
                    raise ValueError("kind must be recheck or assess: AI-Gov never edits the code under review")
                t = body.get("targets") or {}
                targets = {"controls": [c for c in t.get("controls", []) if c in kb.controls],
                           "findings": t.get("findings", []), "law": t.get("law"), "provisions": t.get("provisions", [])}
                if not any(targets.values()):
                    raise ValueError("nothing to do: give controls, findings, a law or provisions")
                paths = [p.strip() for p in body.get("paths", []) if p.strip()]
                r = s.add_request(kind, targets, paths, (body.get("note") or "").strip(), source=who)
                agent.submit(s, r)
                if getattr(a, "commit", False):
                    sysm.git_commit([s.dir], f"Review {s.load()['meta']['system']}: request {r['id']}")
                return self._json({"request": r, "agent": bool(agent.cmd)})
            if action == "requests" and len(parts) == 3 and parts[2] == "cancel":
                r = s.request(parts[1])
                if not r:
                    return self._err(404, "no such request")
                if r["status"] != "pending":
                    raise ValueError(f"request is {r['status']}; only pending requests can be cancelled")
                r["status"] = "cancelled"
                s.put_request(r)
                s.log("request", f"Cancelled {r['id']}: {sysm.describe_request(r)}", {"request": r["id"]}, who=who)
                return self._json({"request": r})
            if action == "tests":
                data = s.load()
                content = None
                if body.get("content_b64"):
                    content = base64.b64decode(body["content_b64"])
                    if len(content) > MAX_UPLOAD:
                        raise ValueError("file too large (25 MB max): link it by path or URL instead")
                src = body.get("url") or body.get("path") or ""
                if not (content or src):
                    raise ValueError("upload a file, or give a path or URL")
                run = sysm.attach_test(s, data, src, (body.get("name") or "").strip() or (body.get("filename") or src), body.get("kind", "red-team"),
                                       body.get("tool") or None, body.get("controls") or [], body.get("components") or [],
                                       body.get("run_date") or None, body.get("summary") or "", bool(body.get("link")),
                                       content, body.get("filename"), kb)
                res = run.get("results")
                desc = f"{run['id']} {run['name']}: " + (f"{res['failed']} of {res['total']} failed" if res else "attached")
                errors, _ = build_review.validate(data, kb)
                if errors:
                    raise ValueError("; ".join(errors))
                s.save(data, "attach", desc, {"test_run": run["id"], "source": run["source"]}, who=who)
                after_write(s, f"attach {desc}")
                return self._json({"run": run, "warnings": sysm.test_warnings(data), "etag": s.etag(), "catalog": catalog()})
            if action == "update":
                p = lcm.plan(s, kb, scan=True)
                if p["nothing"]:
                    raise ValueError("nothing changed since the last review")
                paths = [x.strip() for x in body.get("paths") or [] if x.strip()] or None
                r = lcm.queue_update(s, p, who, (body.get("note") or "").strip(), paths)
                agent.submit(s, r)
                rebuild_soon(s, f"request {r['id']}")
                return self._json({"request": r, "agent": bool(agent.cmd)})
            if action == "incidents":
                data = s.load()
                split = lambda v: [x for x in (v if isinstance(v, list) else str(v or "").split(",")) if x]
                if len(parts) == 1:
                    inc = lcm.new_incident(data, body.get("title") or "", split(body.get("kinds")), body.get("aware") or "", body.get("occurred") or None,
                                           body.get("severity") or "medium", body.get("description") or "", split(body.get("flags")),
                                           split(body.get("controls")), split(body.get("components")), kb, who=who)
                    msg, iid = f"Logged {inc['id']}: {inc['title']}", inc["id"]
                else:
                    iid, act = parts[1], body.get("action")
                    if act in ("report", "not-required"):
                        msg = lcm.record_report(data, iid, body.get("rule") or "", "reported" if act == "report" else "not-required",
                                                body.get("on") or None, body.get("ref") or "", body.get("note") or "", who=who)
                    elif act in ("close", "reopen"):
                        msg = lcm.close_incident(data, iid, body.get("note") or "", lcm.working_dataset(data, kb), bool(body.get("force")), reopen=act == "reopen", who=who)
                    elif act == "note" and (body.get("note") or "").strip():
                        lcm._incident(data, iid).setdefault("notes", []).append({"at": sysm.now(), "by": who, "note": body["note"].strip()})
                        msg = f"{iid}: note added"
                    else:
                        raise ValueError("action must be report, not-required, close, reopen or note")
                s.save(data, "incident", msg, {"incident": iid}, expect_etag=body.get("etag"), who=who)
                after_write(s, msg)
                return self._json({"message": msg, "incident": iid, "etag": s.etag(), "catalog": catalog()})
            if action == "findings" and len(parts) == 2:
                data = s.load()
                status = body.get("status")
                if status not in ("open", "accepted-risk", "fixed"):
                    raise ValueError("status must be open, accepted-risk or fixed")
                if status == "accepted-risk" and not (body.get("note") or "").strip():
                    raise ValueError("say who accepted the risk and why")
                msg = sysm.mark_finding(data, parts[1], status, (body.get("note") or "").strip())
                for res in [f for f in data["findings"] if f["id"] == parts[1]][0].get("resolution", [])[-1:]:
                    res["by"] = who
                s.save(data, "mark", msg, {"finding": parts[1], "status": status}, expect_etag=body.get("etag"), who=who)
                req = None
                if status == "fixed" and body.get("verify"):
                    req = s.add_request("recheck", {"findings": [parts[1]]}, body.get("paths") or [], "The team reports this fixed: verify it in the code and update the controls", source=who)
                    agent.submit(s, req)
                after_write(s, msg)
                return self._json({"message": msg, "etag": s.etag(), "request": req, "catalog": catalog()})
            return self._err(404, "not found")

    class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    srv = Srv(("127.0.0.1", a.port), H)
    url = f"http://127.0.0.1:{a.port}/"
    n = len(catalog())
    print(f"AI-Gov: {url}  ({n} build(s) under {base}{'' if editable else ', read-only'})")
    if editable:
        if agent.cmd:
            print(f"Requests from the app run: {agent.cmd} <brief>")
        else:
            print("Requests from the app wait for your coding agent: run `./aigov inbox --wait` in its terminal,\n"
                  "or restart with --agent \"claude -p\" to act on them automatically.")
        print("Edits in the app write to reviews/<system>/assessment.json" + (" and are committed." if getattr(a, "commit", False) else "."))
    print("Ctrl+C to stop.", flush=True)
    if getattr(a, "open", False):
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
