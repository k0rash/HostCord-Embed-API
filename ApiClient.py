import argparse
import json
import os
import socket
import sys

import requests

DEFAULT_URL = os.environ.get("EMBED_API_URL", "url-api")
DEFAULT_KEY = os.environ.get("EMBED_API_KEY", "change-me")


_orig_getaddrinfo = socket.getaddrinfo
_dns_override = {}


def _patched_getaddrinfo(host, *args, **kwargs):
    if host in _dns_override:
        return _orig_getaddrinfo(_dns_override[host], *args, **kwargs)
    return _orig_getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _patched_getaddrinfo


def resolve_via_doh(host):
    for url in ("https://1.1.1.1/dns-query", "https://8.8.8.8/resolve"):
        try:
            r = requests.get(url, params={"name": host, "type": "A"},
                             headers={"accept": "application/dns-json"}, timeout=10)
            for ans in r.json().get("Answer", []):
                if ans.get("type") == 1:
                    return ans["data"]
        except Exception:
            continue
    return None


def system_resolves(host):
    try:
        _orig_getaddrinfo(host, 443)
        return True
    except socket.gaierror:
        return False


def fail(message, hint=None):
    print(json.dumps({"ok": False, "error": message, **({"hint": hint} if hint else {})},
                     indent=2, ensure_ascii=False), file=sys.stderr)
    sys.exit(1)


class EmbedAPI:
    def __init__(self, base_url=DEFAULT_URL, key=DEFAULT_KEY, timeout=120):
        self.base = base_url.rstrip("/")
        self.s = requests.Session()
        self.s.headers["X-API-Key"] = key
        self.timeout = timeout

    def _get(self, path, **params):
        params = {k: ("1" if v is True else v) for k, v in params.items() if v not in (None, False, "")}
        url = f"{self.base}{path}"
        host = self.base.split("://")[-1].split("/")[0]
        hostname = host.split(":")[0]
        if hostname not in _dns_override and not system_resolves(hostname):
            ip = resolve_via_doh(hostname)
            if ip:
                _dns_override[hostname] = ip
                print(f"[info] Windows DNS failed for {hostname}, using {ip} (Cloudflare DNS)",
                      file=sys.stderr)
        try:
            r = self.s.get(url, params=params, timeout=self.timeout)
        except requests.exceptions.ConnectionError as e:
            msg = str(e)
            if "NameResolution" in msg or "getaddrinfo" in msg:
                fail(f"Domain not found: {host}",
                     "Check the spelling, or flush the DNS cache: ipconfig /flushdns")
            if "SSL" in msg or "certificate" in msg.lower():
                fail(f"HTTPS certificate problem on {host}")
            fail(f"Cannot reach {host}",
                 "Is the API running? (pm2 status / pm2 logs apiembed)")
        except requests.exceptions.Timeout:
            fail(f"{host} is not responding (timed out after {self.timeout}s)")
        except requests.exceptions.RequestException as e:
            fail(f"Network error: {e.__class__.__name__}")

        if r.status_code == 401:
            fail("Invalid API key", "Pass --key YOUR_KEY or set EMBED_API_KEY")
        if r.status_code == 404:
            try:
                err = r.json().get("error")
            except ValueError:
                err = None
            fail(f"Not found ({path})")
        if r.status_code == 405:
            fail("Method not allowed: the API is read-only")
        if r.status_code in (502, 503, 504, 520, 521, 522, 523, 524):
            fail(f"The server behind {host} is not responding (HTTP {r.status_code})",
                 "Check that apiembed is running and that the tunnel/proxy points to the right port")
        if r.status_code >= 400:
            fail(f"HTTP error {r.status_code}")
        try:
            return r.json()
        except ValueError:
            fail("Received a non-JSON response",
                 "The domain may point to something other than the API (Cloudflare page?)")

    def stats(self):
        return self._get("/api/embeds/stats")

    def list(self, type=None, kind=None, id=None, q=None, available=False,
             seal=True, ttl=None, page=None, per_page=None):
        return self._get("/api/embeds", type=type, kind=kind, id=id, q=q,
                         available=available, seal=None if seal else "0",
                         ttl=ttl, page=page, per_page=per_page)

    def one(self, cid, seal=True, ttl=None):
        return self._get(f"/api/embeds/{cid}", seal=None if seal else "0", ttl=ttl)

    def source(self, type=None, kind=None, seal=False, ttl=None):
        return self._get("/api/source", type=type, kind=kind, seal=seal, ttl=ttl)

    def search(self, query, **filters):
        return self.list(q=query, **filters)


def label(e):
    t = e.get("title") or "?"
    if e.get("season_index") is not None:
        t += f"  S{e.get('season_number')}E{e.get('episode_number')}"
        if e.get("episode_name"):
            t += f" - {e['episode_name']}"
    return t


def print_rows(rows):
    for e in rows:
        mark = "OK " if e.get("available") else "-- "
        print(f"{mark}[{e['id']:>5}] {label(e)}")
        if e.get("embed_url"):
            print(f"        embed : {e['embed_url']}")
        if e.get("embed_url_sealed"):
            print(f"        sealed: {e['embed_url_sealed']}")


def print_one(d):
    print(f"[{d['id']}] {d.get('title')}  ({d['type']}/{d['kind']})  -> {d['watch_url']}")
    if d["type"] == "movie":
        print(f"  embed : {d.get('embed_url')}")
        if d.get("embed_url_sealed"):
            print(f"  sealed: {d['embed_url_sealed']}")
        return
    for s in d.get("seasons", []):
        print(f"  Season {s['season_number']} - {s.get('season_name') or ''} ({len(s['episodes'])} eps)")
        for ep in s["episodes"]:
            mark = "OK" if ep.get("available") else "--"
            print(f"    {mark} E{ep.get('episode_number')} {ep.get('episode_name') or ''}  {ep.get('embed_url') or ''}")


def show(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description="Client API embeds Hostcord")
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--key", default=DEFAULT_KEY)
    p.add_argument("--text", action="store_true", help="human-readable output instead of JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("stats")

    def common(sp):
        sp.add_argument("--type", choices=["movie", "series"])
        sp.add_argument("--kind", choices=["movie", "serie", "anime"])
        sp.add_argument("--available", action="store_true")
        sp.add_argument("--no-seal", action="store_true")
        sp.add_argument("--ttl", type=int)

    sp = sub.add_parser("list"); common(sp)
    sp.add_argument("--id"); sp.add_argument("--q")
    sp.add_argument("--page", type=int, default=1)
    sp.add_argument("--per-page", type=int, default=50)

    sp = sub.add_parser("search"); common(sp)
    sp.add_argument("query")
    sp.add_argument("--per-page", type=int, default=50)

    sp = sub.add_parser("one")
    sp.add_argument("cid")
    sp.add_argument("--no-seal", action="store_true")
    sp.add_argument("--ttl", type=int)

    sp = sub.add_parser("source")
    sp.add_argument("--type", choices=["movie", "series"])
    sp.add_argument("--kind", choices=["movie", "serie", "anime"])
    sp.add_argument("--seal", action="store_true")
    sp.add_argument("--ttl", type=int)
    sp.add_argument("--out", help="save the JSON to a file")

    a = p.parse_args()
    api = EmbedAPI(a.url, a.key)

    if a.cmd == "stats":
        show(api.stats())
    elif a.cmd == "list":
        d = api.list(type=a.type, kind=a.kind, id=a.id, q=a.q, available=a.available,
                     seal=not a.no_seal, ttl=a.ttl, page=a.page, per_page=a.per_page)
        if a.text:
            print(f"total = {d['total']}  (page {d['page']}, {d['per_page']}/page)")
            print_rows(d["embeds"])
        else:
            show(d)
    elif a.cmd == "search":
        d = api.search(a.query, type=a.type, kind=a.kind, available=a.available,
                       seal=not a.no_seal, ttl=a.ttl, per_page=a.per_page)
        if a.text:
            print(f"{d['total']} result(s)")
            print_rows(d["embeds"])
        else:
            show(d)
    elif a.cmd == "one":
        d = api.one(a.cid, seal=not a.no_seal, ttl=a.ttl)
        print_one(d) if a.text else show(d)
    elif a.cmd == "source":
        d = api.source(type=a.type, kind=a.kind, seal=a.seal, ttl=a.ttl)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(d, f, indent=2, ensure_ascii=False)
            print(f"{d['total_contents']} items saved to {a.out}")
        else:
            show(d)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
