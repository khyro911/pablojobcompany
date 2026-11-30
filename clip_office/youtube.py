"""Optional YouTube Data API v3 helpers (only used when a key is saved in Settings).

Quota: a search costs 100 units, a videos lookup costs 1 unit; the free daily quota is 10,000 units.
Results are cached for 24 hours so the same topic is not searched twice.
"""
import json, os, re, statistics, time, urllib.parse, urllib.request
from collections import Counter

API = "https://www.googleapis.com/youtube/v3/"
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jobs", "_youtube_cache.json")


class YTError(Exception):
    pass


def _get(endpoint, key, **params):
    params["key"] = key
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=25) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"]["message"]
        except Exception:
            msg = body[:300]
        raise YTError(f"YouTube API {e.code}: {msg}")
    except Exception as e:
        raise YTError(f"YouTube API unreachable: {e}")


def _cache_get(k):
    try:
        c = json.load(open(CACHE, encoding="utf-8"))
        v = c.get(k)
        if v and time.time() - v["t"] < 86400:
            return v["data"]
    except Exception:
        pass
    return None


def _cache_put(k, data):
    try:
        c = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    except Exception:
        c = {}
    c[k] = {"t": time.time(), "data": data}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(c, open(CACHE, "w", encoding="utf-8"))


def test(key):
    d = _get("videos", key, part="snippet", chart="mostPopular", maxResults=1, regionCode="US")
    items = d.get("items") or []
    return "connected ✓ (" + (items[0]["snippet"]["title"][:50] if items else "no items") + ")"


def research(key, query, days=30, max_results=15):
    """Top recent Shorts for a topic: views, tags, hashtags and title examples."""
    query = query.strip()
    ck = f"r|{query.lower()}|{days}"
    hit = _cache_get(ck)
    if hit:
        return hit
    after = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
    s = _get("search", key, part="snippet", q=query, type="video", videoDuration="short", order="viewCount",
             publishedAfter=after, maxResults=max_results, relevanceLanguage="en")
    ids = [it["id"]["videoId"] for it in s.get("items", []) if it.get("id", {}).get("videoId")]
    vids = []
    if ids:
        v = _get("videos", key, part="snippet,statistics", id=",".join(ids))
        for it in v.get("items", []):
            st, sn = it.get("statistics", {}), it.get("snippet", {})
            vids.append({"id": it["id"], "title": sn.get("title", ""), "channel": sn.get("channelTitle", ""),
                         "published": sn.get("publishedAt", ""), "views": int(st.get("viewCount", 0) or 0),
                         "likes": int(st.get("likeCount", 0) or 0), "comments": int(st.get("commentCount", 0) or 0),
                         "tags": sn.get("tags", [])[:30], "description": sn.get("description", "")[:500]})
    vids.sort(key=lambda x: -x["views"])
    tagw, hashw = Counter(), Counter()
    for x in vids:
        w = 1 + (x["views"] ** 0.5) / 100
        for t in x["tags"]:
            tagw[t.lower().strip()] += w
        for h in re.findall(r"#(\w{2,30})", x["title"] + " " + x["description"]):
            hashw["#" + h.lower()] += w
    data = {"query": query, "videos": vids[:12],
            "median_views": int(statistics.median([x["views"] for x in vids])) if vids else 0,
            "over_100k": sum(1 for x in vids if x["views"] >= 100_000),
            "top_tags": [t for t, _ in tagw.most_common(25)], "top_hashtags": [h for h, _ in hashw.most_common(12)],
            "title_examples": [f'{x["title"]} ({x["views"]:,} views)' for x in vids[:8]]}
    _cache_put(ck, data)
    return data


def video_stats(key, url_or_id):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url_or_id or "")
    vid = m.group(1) if m else (url_or_id or "").strip()
    d = _get("videos", key, part="snippet,statistics", id=vid)
    if not d.get("items"):
        raise YTError("Video not found")
    it = d["items"][0]
    st = it["statistics"]
    return {"id": vid, "title": it["snippet"]["title"], "views": int(st.get("viewCount", 0) or 0),
            "likes": int(st.get("likeCount", 0) or 0), "comments": int(st.get("commentCount", 0) or 0)}
