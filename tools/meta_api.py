#!/usr/bin/env python3
"""Yattayo – client minimale per la Graph API di Meta (Facebook Page + Instagram).

Nessun token in questo file né negli argomenti: l'autenticazione è aggiunta
dal proxy dell'ambiente cloud (segreto di rete "Bearer" su graph.facebook.com).
In alternativa, se è impostata la variabile META_PAGE_TOKEN, viene usata come
intestazione Authorization.

I Reel di Facebook (fb-reel) caricano il video tramite rupload.facebook.com: anche
quell'host deve avere un segreto di rete con intestazione "Authorization: OAuth <token Pagina>".

Solo libreria standard. Ogni comando stampa JSON su stdout.

Esempi:
  python3 tools/meta_api.py check
  python3 tools/meta_api.py metrics --days 7
  python3 tools/meta_api.py comments --days 3
  python3 tools/meta_api.py ig-image --image-url URL --caption-file cap.txt
  python3 tools/meta_api.py ig-carousel --image-url URL1 --image-url URL2 --caption-file cap.txt
  python3 tools/meta_api.py ig-reel --video-url URL.mp4 --thumb-offset 1800 --caption-file cap.txt
  python3 tools/meta_api.py fb-reel --video-url URL.mp4 --caption-file cap.txt
  python3 tools/meta_api.py fb-video --video-url URL.mp4 --caption-file cap.txt   (ripiego: video normale)
  python3 tools/meta_api.py fb-photo --image-url URL --caption-file cap.txt
  python3 tools/meta_api.py fb-post --message-file msg.txt --link https://yattayo.ai/...
  python3 tools/meta_api.py ig-reply --comment-id ID --message "Grazie!"
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API_VERSION = "v24.0"
API = f"https://graph.facebook.com/{API_VERSION}"
RUPLOAD = f"https://rupload.facebook.com/video-upload/{API_VERSION}"
PAGE_ID = "1181203425078104"
IG_ID = "17841416249661917"


class GraphError(Exception):
    pass


def call(method, path, params=None, retries=2):
    params = {k: v for k, v in (params or {}).items() if v is not None}
    url = f"{API}/{path.lstrip('/')}"
    data = None
    if method == "GET":
        if params:
            url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    tok = os.environ.get("META_PAGE_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            try:
                err = json.loads(body).get("error", {})
            except ValueError:
                err = {"message": body[:300]}
            transient = e.code >= 500 or err.get("is_transient")
            if transient and attempt < retries and method == "GET":
                time.sleep(3 * (attempt + 1))
                continue
            raise GraphError(f"HTTP {e.code}: {err.get('message')} (code {err.get('code')}, subcode {err.get('error_subcode')})")
        except urllib.error.URLError as e:
            if attempt < retries and method == "GET":
                time.sleep(3 * (attempt + 1))
                continue
            raise GraphError(f"Rete: {e.reason}")


def raw_post(url, headers):
    """POST senza corpo verso un URL assoluto (usato per rupload.facebook.com)."""
    req = urllib.request.Request(url, data=b"", method="POST")
    for k, v in headers.items():
        req.add_header(k, v)
    tok = os.environ.get("META_PAGE_TOKEN")
    if tok:
        req.add_header("Authorization", f"OAuth {tok}")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise GraphError(f"HTTP {e.code} su {urllib.parse.urlparse(url).netloc}: {body[:300]}")
    except urllib.error.URLError as e:
        raise GraphError(f"Rete ({urllib.parse.urlparse(url).netloc}): {e.reason}")


def get_all(path, params, limit_pages=10):
    out, nxt, n = [], None, 0
    p = dict(params)
    while n < limit_pages:
        if nxt:
            p["after"] = nxt
        r = call("GET", path, p)
        out += r.get("data", [])
        nxt = r.get("paging", {}).get("cursors", {}).get("after") if r.get("paging", {}).get("next") else None
        n += 1
        if not nxt:
            break
    return out


def read_text(value, file):
    if file:
        with open(file, encoding="utf-8") as f:
            return f.read().strip()
    return value


# ---------- comandi di lettura ----------

def cmd_check(a):
    page = call("GET", PAGE_ID, {"fields": "name,followers_count,instagram_business_account"})
    ig = call("GET", IG_ID, {"fields": "username,followers_count,media_count"})
    lim = call("GET", f"{IG_ID}/content_publishing_limit", {"fields": "quota_usage,config"})
    return {"page": page, "instagram": ig, "ig_publishing_limit": lim.get("data")}


def _series(obj_id, metric, since, until, extra=None):
    p = {"metric": metric, "period": "day", "since": since, "until": until}
    p.update(extra or {})
    try:
        r = call("GET", f"{obj_id}/insights", p)
    except GraphError as e:
        return {"error": str(e)}
    res = {}
    for m in r.get("data", []):
        if "total_value" in m:
            res[m["name"]] = m["total_value"].get("value")
        else:
            vals = m.get("values", [])
            if vals and "end_time" not in vals[-1]:
                res[m["name"]] = vals[-1].get("value")
            else:
                res[m["name"]] = {v["end_time"][:10]: v["value"] for v in vals}
    return res


def cmd_metrics(a):
    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=a.days)
    s_ts, u_ts = int(start.timestamp()), int(now.timestamp())
    s_d, u_d = start.date().isoformat(), now.date().isoformat()

    fb = {}
    for m in ["page_total_media_view_unique", "page_post_engagements", "page_daily_follows_unique", "page_follows", "page_total_actions", "page_views_total"]:
        fb.update(_series(PAGE_ID, m, s_d, u_d))
    fb_info = call("GET", PAGE_ID, {"fields": "followers_count,fan_count"})

    fb_posts = []
    for p in get_all(f"{PAGE_ID}/posts", {"fields": "id,created_time,permalink_url,message", "since": s_ts, "limit": 25}, 3):
        row = {"id": p["id"], "created_time": p["created_time"], "permalink": p.get("permalink_url"),
               "message": (p.get("message") or "")[:80]}
        ins = _series(p["id"], "post_total_media_view_unique,post_clicks", None, None, {"period": "lifetime"})
        row.update(ins)
        fb_posts.append(row)

    ig_info = call("GET", IG_ID, {"fields": "followers_count,media_count"})
    ig = _series(IG_ID, "reach", s_ts, u_ts)
    ig.update(_series(IG_ID, "total_interactions,saves,shares,profile_links_taps,accounts_engaged,views", s_ts, u_ts,
                      {"metric_type": "total_value"}))
    ig_media = []
    for m in get_all(f"{IG_ID}/media", {"fields": "id,timestamp,media_type,media_product_type,permalink,like_count,comments_count,caption", "since": s_ts, "limit": 25}, 3):
        row = {k: m.get(k) for k in ["id", "timestamp", "media_type", "permalink", "like_count", "comments_count"]}
        row["caption"] = (m.get("caption") or "")[:80]
        try:
            r = call("GET", f"{m['id']}/insights", {"metric": "reach,saved,shares,total_interactions,views"})
            for x in r.get("data", []):
                row[x["name"]] = x["values"][0]["value"] if x.get("values") else x.get("total_value", {}).get("value")
        except GraphError as e:
            row["insights_error"] = str(e)
        ig_media.append(row)

    return {"range": [s_d, u_d],
            "facebook": {"followers_count": fb_info.get("followers_count"), "fan_count": fb_info.get("fan_count"),
                         "daily": fb, "posts": fb_posts},
            "instagram": {"followers_count": ig_info.get("followers_count"), "media_count": ig_info.get("media_count"),
                          "account": ig, "media": ig_media}}


def cmd_comments(a):
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)
    out = []
    # media pubblicati negli ultimi media_days giorni (i commenti possono arrivare su post più vecchi)
    media_since = int((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.media_days)).timestamp())
    me = call("GET", IG_ID, {"fields": "username"})["username"]
    for m in get_all(f"{IG_ID}/media", {"fields": "id,permalink,timestamp,comments_count", "since": media_since, "limit": 50}, 5):
        if not m.get("comments_count"):
            continue
        for c in get_all(f"{m['id']}/comments", {"fields": "id,text,timestamp,username,like_count,hidden,replies{id,username,text,timestamp}", "limit": 50}, 5):
            ts = dt.datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            if ts < since:
                continue
            replies = c.get("replies", {}).get("data", [])
            out.append({"comment_id": c["id"], "media_id": m["id"], "permalink": m.get("permalink"),
                        "username": c.get("username"), "text": c.get("text"), "timestamp": c["timestamp"],
                        "hidden": c.get("hidden"),
                        "already_replied_by_us": any(r.get("username") == me for r in replies),
                        "replies": replies})
    return {"since": since.isoformat(), "comments": out}


# ---------- comandi di scrittura ----------

def _wait_container(cid, timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = call("GET", cid, {"fields": "status_code,status"})
        code = st.get("status_code")
        if code == "FINISHED":
            return st
        if code in ("ERROR", "EXPIRED"):
            raise GraphError(f"Container {cid} in stato {code}: {st.get('status')}")
        time.sleep(4)
    raise GraphError(f"Container {cid} non pronto dopo {timeout}s")


def _ig_publish(creation_id, dry_run):
    _wait_container(creation_id)
    if dry_run:
        return {"dry_run": True, "container_id": creation_id}
    r = call("POST", f"{IG_ID}/media_publish", {"creation_id": creation_id})
    mid = r["id"]
    info = call("GET", mid, {"fields": "id,permalink,timestamp"})
    return {"media_id": mid, "permalink": info.get("permalink"), "timestamp": info.get("timestamp")}


def cmd_ig_image(a):
    cap = read_text(a.caption, a.caption_file)
    c = call("POST", f"{IG_ID}/media", {"image_url": a.image_url, "caption": cap})
    return _ig_publish(c["id"], a.dry_run)


def cmd_ig_carousel(a):
    if not 2 <= len(a.image_url) <= 10:
        raise GraphError("Il carosello richiede da 2 a 10 immagini")
    cap = read_text(a.caption, a.caption_file)
    children = []
    for u in a.image_url:
        c = call("POST", f"{IG_ID}/media", {"image_url": u, "is_carousel_item": "true"})
        _wait_container(c["id"])
        children.append(c["id"])
    c = call("POST", f"{IG_ID}/media", {"media_type": "CAROUSEL", "children": ",".join(children), "caption": cap})
    return _ig_publish(c["id"], a.dry_run)


def cmd_ig_reel(a):
    """Reel Instagram da un URL pubblico .mp4 (9:16). Non pubblica su Facebook."""
    cap = read_text(a.caption, a.caption_file)
    params = {"media_type": "REELS", "video_url": a.video_url, "caption": cap,
              "share_to_feed": "true" if a.share_to_feed else "false"}
    if a.thumb_offset is not None:
        params["thumb_offset"] = str(a.thumb_offset)
    c = call("POST", f"{IG_ID}/media", params)
    _wait_container(c["id"], timeout=a.timeout)
    if a.dry_run:
        return {"dry_run": True, "container_id": c["id"]}
    r = call("POST", f"{IG_ID}/media_publish", {"creation_id": c["id"]})
    mid = r["id"]
    info = call("GET", mid, {"fields": "id,permalink,timestamp,media_type,media_product_type"})
    return {"media_id": mid, "permalink": info.get("permalink"), "timestamp": info.get("timestamp"),
            "media_product_type": info.get("media_product_type")}


def _fb_video_wait(video_id, timeout):
    """Attende che il video della Pagina sia elaborato e pubblicato."""
    t0, st = time.time(), {}
    while time.time() - t0 < timeout:
        st = call("GET", video_id, {"fields": "status,permalink_url,post_id"})
        s = st.get("status", {})
        vs = s.get("video_status")
        pub = s.get("publishing_phase", {}).get("status")
        if vs == "error" or s.get("processing_phase", {}).get("status") == "error":
            raise GraphError(f"Video {video_id} in errore: {json.dumps(s)[:300]}")
        if vs == "ready" and pub in (None, "complete"):
            return st
        time.sleep(6)
    return dict(st, warning=f"elaborazione non conclusa dopo {timeout}s: controlla la Pagina prima di riprovare")


def cmd_fb_reel(a):
    """Reel della Pagina Facebook da un URL pubblico .mp4 (9:16, 3-90 s)."""
    cap = read_text(a.caption, a.caption_file)
    start = call("POST", f"{PAGE_ID}/video_reels", {"upload_phase": "start"})
    vid = start["video_id"]
    up = raw_post(f"{RUPLOAD}/{vid}", {"file_url": a.video_url})
    if not up.get("success", True):
        raise GraphError(f"Upload del video non riuscito: {up}")
    if a.dry_run:
        return {"dry_run": True, "video_id": vid, "upload": up}
    fin = call("POST", f"{PAGE_ID}/video_reels", {"upload_phase": "finish", "video_id": vid,
                                                   "video_state": "PUBLISHED", "description": cap})
    if not fin.get("success", False):
        raise GraphError(f"Fase finale non riuscita: {fin}")
    st = _fb_video_wait(vid, a.timeout)
    out = {"video_id": vid, "post_id": st.get("post_id"), "permalink": st.get("permalink_url")}
    if st.get("warning"):
        out["warning"] = st["warning"]
    if out["permalink"] and out["permalink"].startswith("/"):
        out["permalink"] = "https://www.facebook.com" + out["permalink"]
    return out


def cmd_fb_video(a):
    """Ripiego: video normale della Pagina (file_url su graph.facebook.com), se fb-reel non è disponibile."""
    cap = read_text(a.caption, a.caption_file)
    if a.dry_run:
        return {"dry_run": True}
    r = call("POST", f"{PAGE_ID}/videos", {"file_url": a.video_url, "description": cap})
    st = _fb_video_wait(r["id"], a.timeout)
    out = {"video_id": r["id"], "post_id": st.get("post_id"), "permalink": st.get("permalink_url")}
    if out["permalink"] and out["permalink"].startswith("/"):
        out["permalink"] = "https://www.facebook.com" + out["permalink"]
    if st.get("warning"):
        out["warning"] = st["warning"]
    return out


def cmd_fb_photo(a):
    cap = read_text(a.caption, a.caption_file)
    if a.dry_run:
        return {"dry_run": True}
    r = call("POST", f"{PAGE_ID}/photos", {"url": a.image_url, "caption": cap})
    pid = r.get("post_id") or r.get("id")
    info = call("GET", pid, {"fields": "permalink_url"}) if r.get("post_id") else {}
    return {"post_id": r.get("post_id"), "photo_id": r.get("id"), "permalink": info.get("permalink_url")}


def cmd_fb_post(a):
    msg = read_text(a.message, a.message_file)
    if a.dry_run:
        return {"dry_run": True}
    r = call("POST", f"{PAGE_ID}/feed", {"message": msg, "link": a.link})
    info = call("GET", r["id"], {"fields": "permalink_url"})
    return {"post_id": r["id"], "permalink": info.get("permalink_url")}


def cmd_ig_reply(a):
    msg = read_text(a.message, a.message_file)
    if a.dry_run:
        return {"dry_run": True}
    r = call("POST", f"{a.comment_id}/replies", {"message": msg})
    return {"reply_id": r.get("id"), "comment_id": a.comment_id}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    p = sub.add_parser("metrics"); p.add_argument("--days", type=int, default=7)
    p = sub.add_parser("comments"); p.add_argument("--days", type=int, default=3); p.add_argument("--media-days", type=int, default=30)

    def text_args(p, name):
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument(f"--{name}"); g.add_argument(f"--{name}-file")

    for name, fn in [("ig-image", cmd_ig_image), ("fb-photo", cmd_fb_photo)]:
        p = sub.add_parser(name); p.add_argument("--image-url", required=True); text_args(p, "caption")
        p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=fn)
    p = sub.add_parser("ig-carousel"); p.add_argument("--image-url", action="append", required=True); text_args(p, "caption")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_ig_carousel)
    p = sub.add_parser("ig-reel"); p.add_argument("--video-url", required=True); text_args(p, "caption")
    p.add_argument("--thumb-offset", type=int, help="ms del fotogramma di copertina")
    p.add_argument("--no-share-to-feed", dest="share_to_feed", action="store_false")
    p.add_argument("--timeout", type=int, default=600, help="attesa max elaborazione video (s)")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_ig_reel)
    for name, fn in [("fb-reel", cmd_fb_reel), ("fb-video", cmd_fb_video)]:
        p = sub.add_parser(name); p.add_argument("--video-url", required=True); text_args(p, "caption")
        p.add_argument("--timeout", type=int, default=600, help="attesa max elaborazione video (s)")
        p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=fn)
    p = sub.add_parser("fb-post"); text_args(p, "message"); p.add_argument("--link"); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_fb_post)
    p = sub.add_parser("ig-reply"); p.add_argument("--comment-id", required=True); text_args(p, "message")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_ig_reply)

    a = ap.parse_args()
    fn = {"check": cmd_check, "metrics": cmd_metrics, "comments": cmd_comments}.get(a.cmd) or a.fn
    try:
        res = fn(a)
        print(json.dumps({"ok": True, "result": res}, ensure_ascii=False, indent=1))
    except GraphError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
