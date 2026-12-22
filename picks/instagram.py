"""Publishes finished slides with Instagram's official API.

Works with both kinds of Meta token: Unified Login (starts with EAA) and Instagram Login (starts with IG)."""
import json, os, time, urllib.error, urllib.parse, urllib.request

VERSION = "v26.0"
MAX_ITEMS = 10          # Meta's pages say 10 in one place and 20 in another, so stay at 10


def _token():
    return os.environ.get("IG_TOKEN", "").strip()


def enabled():
    return bool(_token())


def _host():
    return "https://graph.instagram.com" if _token().startswith("IG") else "https://graph.facebook.com"


def _call(path, params, post=True):
    body = urllib.parse.urlencode(params)
    url = f"{_host()}/{VERSION}/{path}"
    req = urllib.request.Request(url if post else f"{url}?{body}", data=body.encode() if post else None,
                                 headers={"Authorization": f"Bearer {_token()}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Instagram said no ({e.code}): {e.read().decode()[:500]}".replace(_token(), "***")) from None


def account():
    """(id, username) of the connected account."""
    uid = os.environ.get("IG_USER_ID", "").strip()
    if _token().startswith("IG"):
        me = _call("me", {"fields": "user_id,username"}, post=False)
        me = me["data"][0] if isinstance(me.get("data"), list) else me
        return str(me.get("user_id") or me["id"]), me.get("username", "")
    ids = [uid] if uid else []
    if not ids:
        info = _call("debug_token", {"input_token": _token()}, post=False).get("data", {})
        for g in info.get("granular_scopes", []):
            if g.get("scope", "").startswith("instagram_"):
                ids += [i for i in g.get("target_ids", []) if i not in ids]
    for i in ids:
        try:
            me = _call(i, {"fields": "id,username"}, post=False)
            if me.get("username"):
                return str(me["id"]), me["username"]
        except RuntimeError:
            continue
    raise RuntimeError("The token works but the account ID was not found. Add it as a secret named IG_USER_ID.")


def _wait(cid):
    for _ in range(30):
        s = _call(cid, {"fields": "status_code"}, post=False).get("status_code")
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process an image ({s})")
        time.sleep(4)
    raise RuntimeError("Instagram took too long to process an image")


def publish(urls, caption, user):
    """One post of up to 10 slides. Returns its id."""
    if len(urls) == 1:
        cid = _call(f"{user}/media", {"image_url": urls[0], "caption": caption})["id"]
    else:
        kids = [_call(f"{user}/media", {"image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
        for k in kids:
            _wait(k)
        cid = _call(f"{user}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption})["id"]
    _wait(cid)
    return _call(f"{user}/media_publish", {"creation_id": cid})["id"]
