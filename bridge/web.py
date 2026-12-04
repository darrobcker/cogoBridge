"""The only web pages: home, the invite page and the connect page it leads to, the Allow page an app's sign-in opens,
the consent text, which is also the privacy policy and the terms, a person's yes page, a theme's documentation, and one
saying an address has no page.

Everything else happens in the chat. There is no inbox, no settings page and no password, and no page knows who anyone
is: a person and their first membership are made at their AI's first tool call through a connection Allow made, so a
page previewed, reloaded or pressed twice makes nobody. The yes page knows its person only by its link, and is where
they confirm, themselves, each yes their AI recorded (PROTOCOL.md §3 rule 5): a name and a contact leave nowhere else.
"""
from __future__ import annotations

import json
import secrets
import sqlite3
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, TemplateNotFound, select_autoescape
from mcp.server.auth.provider import construct_redirect_uri
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import net, vault
from .mcp_server import said
from .store import Store

DAY, YEAR = "public, max-age=86400", "public, max-age=31536000, immutable"
# What a page may load and run: this server's own files, and the images a page's script makes from them. Styles may
# be inline (the plain frame's are); scripts may not, so text that got past escaping could not run. No form-action:
# Chrome holds a form's redirect to it too, and Allow's answer goes on to the app that asked.
POLICY = ("default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; "
          "base-uri 'none'; frame-ancestors 'none'")


class _Kept(StaticFiles):
    """/static, with how long a browser may keep each file: one asked for with ?v= (a theme's versioned asset) never
    changes under that name, so a year; the rest a day."""

    async def get_response(self, path: str, scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            versioned = "v" in parse_qs(scope.get("query_string", b"").decode())
            response.headers["Cache-Control"] = YEAR if versioned else DAY
        return response


AIS = ("claude", "chatgpt")         # anything else is "another AI"
INVITE, AI = "bridge_invite", "bridge_ai"   # the cookies: an invite code, and the app pressed for; no more (§5)
# Where each app's sign-in returns. An invite pressed for one of these goes only to a sign-in that returns there, so
# someone else's app, allowed by a person tricked into it, cannot take the community along (review).
RETURNS = net.APP_RETURNS


def _their_app(ai: str, redirect_uri: str) -> bool:
    host = urlparse(redirect_uri).hostname or ""
    return ai not in RETURNS or any(host == d or host.endswith("." + d) for d in RETURNS[ai])


def _version() -> str:
    """The commit this code is, so a deploy can tell the new code is the one answering."""
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=Path(__file__).parent, capture_output=True,
                              text=True, timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "dev"


def create_app(store: Store, *, base_url: str, operator: str = "", claude_listing: str = "",
               chatgpt_listing: str = "", contact: str = "", openai_challenge: str = "", theme: str = "",
               source: str = "", site: str = "") -> Starlette:
    """`operator` is who runs this server, named on the pages, which say what they cannot read; `source`, where the
    code it runs is published, so a reader can check the pages' claim against it; `contact`, how to
    reach them, for the help a directory listing asks to link to. `openai_challenge`: the token OpenAI's plugin portal
    asks this host to show, to prove it is the publisher's. `theme`: a directory whose `templates/` are found before
    these and whose `static/` is served at /static — a server's own look, kept out of the protocol's code. A theme
    replaces the frame (`base.html`) and may replace `home.html`; the other pages' words, which say who can read
    what before anyone presses a button, are these. `site`: a directory of the site's own pages, served at / in place
    of home and the docs (`site.SiteFiles`); the policy and the pages above stay these."""
    here = Path(__file__).parent
    looks = [Path(theme)] if theme else []
    env = Environment(loader=ChoiceLoader([FileSystemLoader(str(d / "templates")) for d in [*looks, here]]),
                      autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    static = next(d / "static" for d in [*looks, here] if (d / "static").is_dir())
    base = base_url.rstrip("/")
    secure = base.startswith("https://")
    browser_cookie, form_cookie = ("__Host-bridge-session", "__Host-bridge-form") if secure else (
        "bridge-session", "bridge-form")
    connector = f"{base}/mcp"
    version = _version()
    # Claude's own install link: it opens the add-connector dialog prefilled, and the person confirms. A listing in
    # Claude's directory replaces it once there is one.
    claude_add = claude_listing or ("https://claude.ai/customize/connectors?modal=add-custom-connector&connectorName="
                                    f"Bridge&connectorUrl={quote(connector, safe='')}")

    def page(name: str, status: int = 200, **context) -> HTMLResponse:
        response = HTMLResponse(env.get_template(name).render(operator=operator, connector=connector, contact=contact,
                                                              source=source,
                                                              claude_add=claude_add, claude_listed=bool(claude_listing),
                                                              chatgpt_listing=chatgpt_listing, **context),
                                status_code=status)
        response.headers["Content-Security-Policy"] = POLICY
        # A proxy passes it as it is: Cloudflare wrote its analytics script into every page (review).
        response.headers["Cache-Control"] = "no-transform"
        return response

    def remember(response: Response, code: str, ai: str = "") -> Response:
        # Lax: an Allow form posted from another site does not carry them (PROTOCOL.md §5). A page only viewed
        # forgets an app pressed for on another.
        secure = base.startswith("https")
        response.set_cookie(INVITE, code, max_age=86400, httponly=True, samesite="lax", secure=secure)
        if ai:
            response.set_cookie(AI, ai, max_age=86400, httponly=True, samesite="lax", secure=secure)
        else:
            response.delete_cookie(AI, httponly=True, samesite="lax", secure=secure)
        return response

    def private_page(request: Request, name: str, status: int = 200, **context) -> Response:
        current = request.cookies.get(form_cookie, "")[:80]
        csrf = current or secrets.token_urlsafe(32)
        response = page(name, status, csrf=csrf, **context)
        response.headers["Cache-Control"] = "no-store, no-transform"
        response.headers["X-Robots-Tag"] = "noindex"
        if not current:
            response.set_cookie(form_cookie, csrf, secure=secure, httponly=True, samesite="lax")
        return response

    def valid_form(request: Request, form) -> bool:
        cookie = request.cookies.get(form_cookie, "")[:80]
        submitted = str(form.get("csrf", ""))[:80]
        return bool(cookie and secrets.compare_digest(cookie.encode(), submitted.encode()))

    async def account(request: Request) -> Response:
        if not secure and urlparse(base).hostname not in {"localhost", "127.0.0.1", "::1"}:
            return page("missing.html", 404)
        browser = request.cookies.get(browser_cookie, "")[:80]
        signed = net.browser_person(store, browser)
        if request.method != "POST":
            target = request.query_params.get("connect", "")[:80]
            target = target if net.sign_in_waiting(store, target) else ""
            return private_page(request, "account.html", signed=bool(signed), target=target,
                                claim=request.query_params.get("claim") == "1",
                                yes_next=request.query_params.get("next") == "yes")
        form = await request.form(max_fields=8, max_part_size=4096)
        if not valid_form(request, form):
            return private_page(request, "account.html", 403, error="Reload the page and try again.")
        action = form.get("action")
        target = str(form.get("connect", ""))[:80]
        target = target if net.sign_in_waiting(store, target) else ""
        yes_next = form.get("next") == "yes"
        if action == "sign-out":
            await run_in_threadpool(net.browser_sign_out, store, browser)
            response = RedirectResponse("/account", 303)
            response.delete_cookie(browser_cookie, secure=secure, httponly=True, samesite="lax")
            return response

        def submit() -> str | None:
            with vault.keys():
                if action in ("sign-in", "create", "move"):
                    legacy = str(form.get("legacy", "")).strip() if action == "move" else ""
                    if action == "move" and not 0 < len(legacy) <= 256:
                        raise net.Refused("Enter your previously issued Bridge connector link or recovery code.")
                    return net.browser_account(store, str(form.get("username", "")), str(form.get("password", "")),
                                               create=action != "sign-in", before=browser, legacy=legacy)
                with store.transaction():
                    person = net.browser_person(store, browser, open_key=True)
                    if not person:
                        raise net.NotYours()
                    if action == "contact":
                        name, address = str(form.get("name", "")).strip(), str(form.get("contact", "")).strip()
                        if not name or not net.valid_contact(address):
                            raise net.Refused("Enter a name and one email address or phone number.")
                        net.setup(store, person, name=name, contact=address)
                    elif action == "disconnect":
                        net.browser_disconnect_apps(store, person)
                    else:
                        raise net.NotYours()
                return None

        try:
            secret = await run_in_threadpool(submit)
        except net.Refused as exc:
            return private_page(request, "account.html", 400, signed=bool(signed), target=target, yes_next=yes_next,
                                claim=action == "move", error=str(exc))
        except (net.NotYours, vault.Locked):
            return private_page(request, "account.html", 403, error="Sign in again to continue.")
        location = f"/allow?r={quote(target)}" if target else "/yes" if yes_next else "/account"
        response = RedirectResponse(location, 303)
        if secret:
            response.set_cookie(browser_cookie, secret, max_age=net.BROWSER_SESSION_S, secure=secure, httponly=True,
                                samesite="lax")
        return response

    async def home(request: Request) -> Response:
        return page("home.html")

    async def health(request: Request) -> Response:
        try:
            store.one("SELECT 1 FROM kv LIMIT 1")
        except sqlite3.Error:
            return JSONResponse({"ok": False}, status_code=503)
        return JSONResponse({"ok": True, "version": version})

    async def consent(request: Request) -> Response:
        return page("consent.html")

    async def favicon(request: Request) -> Response:
        return FileResponse(static / "favicon.ico", media_type="image/x-icon", headers={"Cache-Control": DAY})

    async def challenge(request: Request) -> Response:
        return PlainTextResponse(openai_challenge) if openai_challenge else PlainTextResponse("", status_code=404)

    async def join(request: Request) -> Response:
        community = net.community_by_invite(store, request.path_params["invite"])
        if community is None:
            return page("invalid.html", 404)
        link = f"{base}/join/{community['code']}"
        if request.method != "POST":    # chat apps fetch links to preview them, some by HEAD
            return remember(page("join.html", community=community, link=link, small=net.small(store, community["id"])),
                            community["code"])
        ai = (await request.form()).get("ai", "")
        # A press, not a person: counted by the AI chosen, so presses can be read against Allows and first calls.
        # A post with no button pressed is counted apart: link scanners submit the form bare, and counted as
        # "another AI" they made about 190 presses in a week of which one was a person's (2026-10-01).
        net.log_call(store, f"join-page {ai if ai in AIS or ai == 'other' else 'none'} {community['id']}")
        ai = ai if ai in AIS else "other"
        if ai == "claude":      # straight to Claude's own dialog, in a tab of its own; the next step is on Allow
            return remember(RedirectResponse(claude_add, status_code=303), community["code"], ai)
        return remember(page("connect.html", community=community, ai=ai, link=link), community["code"], ai)

    async def allow(request: Request) -> Response:
        """Show the OAuth app and any invite before it can connect to the signed-in browser account."""
        form = await request.form() if request.method == "POST" else {}
        ref = form.get("r") or request.query_params.get("r", "")
        waiting = net.sign_in_waiting(store, ref) if ref else None
        if waiting is None:
            return page("expired.html", 400)
        require_account = any(_their_app(app, waiting["redirect_uri"]) for app in AIS)
        browser = request.cookies.get(browser_cookie, "")[:80]
        signed = bool(net.browser_person(store, browser))
        invite = request.cookies.get(INVITE, "")[:40]
        if not _their_app(request.cookies.get(AI, ""), waiting["redirect_uri"]):
            invite = ""
        if request.method != "POST":
            info = json.loads(net.client(store, waiting["client_id"]) or "{}")
            # Its name opens with the code the invite page left: the server keeps it only locked.
            community = net.community_by_invite(store, invite) if invite else None
            return private_page(request, "allow.html", ref=ref, app=(info.get("client_name") or "An app")[:60],
                                host=urlparse(waiting["redirect_uri"]).hostname or "", signed=signed,
                                require_account=require_account, community=community,
                                small=bool(community) and net.small(store, community["id"]))
        if form.get("choice") != "allow":
            gone = net.deny(store, ref) or waiting
            return RedirectResponse(construct_redirect_uri(gone["redirect_uri"], error="access_denied",
                                                           state=gone["state"]), status_code=303)
        if (require_account or signed) and not (signed and valid_form(request, form)):
            return RedirectResponse(f"/allow?r={quote(ref)}" if signed else f"/account?connect={quote(ref)}", 303)

        def authorize():
            with vault.keys():
                return net.allow(store, ref, invite, browser=browser if signed else "")

        try:
            allowed = await run_in_threadpool(authorize)
        except (net.Refused, vault.Locked):
            return page("busy.html", 429)
        if allowed is None:
            return page("expired.html", 400)
        data, code = allowed
        net.log_call(store, f"allow {urlparse(data['redirect_uri']).hostname or ''}"[:80])
        return RedirectResponse(construct_redirect_uri(data["redirect_uri"], code=code, state=data["state"]),
                                status_code=303)

    async def docs(request: Request) -> Response:
        """How Bridge works, for a directory listing and for anyone: a theme's own page, since its words name its
        operator and how to reach them. A server with none has no /docs."""
        try:
            return page("docs.html")
        except TemplateNotFound:
            return page("missing.html", 404)

    async def support(request: Request) -> Response:
        """Where a directory's support link points: the support part of the theme's docs, which says who to write to."""
        try:
            env.get_template("docs.html")
        except TemplateNotFound:
            return page("missing.html", 404)
        return RedirectResponse("/docs#support", status_code=302)

    def when(t: float) -> str:
        return datetime.fromtimestamp(t, UTC).strftime("%-d %b %Y, %H:%M UTC")

    async def yes(request: Request) -> Response:
        """The signed-in member's own introductions. GET only displays them."""
        browser = request.cookies.get(browser_cookie, "")[:80]
        if not net.browser_person(store, browser):
            return RedirectResponse("/account?next=yes", status_code=303)
        form = await request.form() if request.method == "POST" else None
        if form is not None and not valid_form(request, form):
            return page("missing.html", 403)
        yes_id = str(form.get("yes", ""))[:20] if form is not None else ""

        def check():
            with vault.keys():
                person = net.browser_person(store, browser, open_key=True)
                if not person:
                    raise net.NotYours()
                if form is None:
                    return net.browser_yeses(store, person)
                act = {"confirm": net.confirmYes, "take_back": net.revokeYes}.get(str(form.get("action", "")))
                link = net.yesLink(store, person)
                if not act or not link:
                    raise net.NotYours()
                return act(store, link, yes_id)

        try:
            result = await run_in_threadpool(check)
        except (net.NotYours, vault.Locked):
            return page("missing.html", 404)
        if form is not None:
            return RedirectResponse(f"/yes?done={quote(result)}#{quote(yes_id)}", status_code=303)
        shown = []
        for y in result:
            s = y["shown"]
            shown.append({"id": y["id"], "state": y["state"], "said": when(y["created_t"]), "until": when(y["until_t"]),
                          "needs": [{"by": n.get("by", ""), "text": said(n.get("text", "")),
                                     "community": said(n["community"]) if n.get("community") else ""}
                                    for n in s.get("needs", [])],
                          "people": s.get("people", 0),
                          "last": [{"from": m.get("from", ""), "text": said(m.get("text", ""))}
                                   for m in s.get("last", [])],
                          "name": said(s["name"], label=False) if s.get("name") else "",
                          "contact": said(s["contact"], label=False) if s.get("contact") else "",
                          "contacts": y.get("contacts", [])})
        return private_page(request, "yes.html", yeses=shown, done=request.query_params.get("done", "")[:20],
                            days=net.YES_WAITS_S // 86400)

    async def missing(request: Request, exc: Exception) -> Response:
        return page("missing.html", 404)

    own = [Route("/health", health), Route("/consent", consent),
           Route("/privacy", consent), Route("/terms", consent),
           Route("/.well-known/openai-apps-challenge", challenge),
           Route("/favicon.ico", favicon), Mount("/static", _Kept(directory=static)),
           Route("/allow", allow, methods=["GET", "POST"]),
           Route("/account", account, methods=["GET", "POST"]),
           Route("/join/{invite}", join, methods=["GET", "POST"]),
           Route("/yes", yes, methods=["GET", "POST"]), Route("/yes/{link}", yes)]
    if site:
        from .site import SiteFiles
        routes = [*own, Mount("/", app=SiteFiles(Path(site)))]
    else:
        routes = [Route("/", home), *own, Route("/docs", docs), Route("/support", support)]
    return Starlette(exception_handlers={404: missing}, routes=routes)
