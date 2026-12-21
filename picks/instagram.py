"""Publishes a finished carousel with Instagram's official API."""
import json, os, time, urllib.error, urllib.parse, urllib.request

HOST = "https://graph.instagram.com/v23.0"


def enabled():
    return bool(os.environ.get("IG_TOKEN") and os.environ.get("IG_USER_ID"))


def _call(path, params, post=True):
    params = {**params, "access_token": os.environ["IG_TOKEN"]}
    body = urllib.parse.urlencode(params)
    req = (urllib.request.Request(f"{HOST}/{path}", data=body.encode()) if post
           else urllib.request.Request(f"{HOST}/{path}?{body}"))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Instagram said no ({e.code}): {e.read().decode()[:500]}") from None


def _wait(cid):
    for _ in range(30):
        s = _call(cid, {"fields": "status_code"}, post=False).get("status_code")
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process an image ({s})")
        time.sleep(4)
    raise RuntimeError("Instagram took too long to process an image")


def publish(urls, caption):
    user = os.environ["IG_USER_ID"]
    if len(urls) == 1:
        cid = _call(f"{user}/media", {"image_url": urls[0], "caption": caption})["id"]
    else:
        kids = [_call(f"{user}/media", {"image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
        for k in kids:
            _wait(k)
        cid = _call(f"{user}/media", {"media_type": "CAROUSEL", "children": ",".join(kids),
                                      "caption": caption})["id"]
    _wait(cid)
    return _call(f"{user}/media_publish", {"creation_id": cid})["id"]
