#!/usr/bin/env python3
"""Put the latest news into index.html, and nothing else.

Usage: python3 tools/update_news.py <updates.jsonl> <appdata.jsonl> [--check]

The two files are exports of the app database's `updates` and `appdata`
collections: one JSON object per line with "id" and "data".

Only the saved news inside <script id="snapdata"> and the version in sw.js
change, so no page design or code goes live by accident. If the news is the
same as what is already published, no file is touched. If anything looks wrong
(cut-off export, older news, bad link) it stops with an error and changes nothing.
--check runs all of this without writing.
"""
import datetime as dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SNAP = re.compile(r'(<script id="snapdata" type="application/json">)(.*?)(</script>)', re.S)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
KINDS = {"trend", "past", "day", "week", "month", "change", "nri"}


def stop(msg):
    sys.exit(f"STOPPED, nothing changed: {msg}")


def load(path):
    docs = {}
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        stop(f"cannot read {path} ({e})")
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            doc = {**row["data"], "id": row["id"]}
        except (ValueError, KeyError, TypeError) as e:
            stop(f"{path} line {n} is not a database document ({e!r})")
        if doc["id"] in docs:
            stop(f"{path} has {doc['id']} twice")
        docs[doc["id"]] = doc
    return sorted(docs.values(), key=lambda d: d["id"])


def edition(updates):
    """Time of the newest edition: 06:00 or 16:00 IST."""
    times = [d.get("at") or f"{d['date']}T06:00:00+05:30" for d in updates if d.get("kind") in ("trend", "day")]
    if not times:
        stop("no trend or day stories in the export")
    return max(times, key=dt.datetime.fromisoformat)


def check(updates, appdata, old, at):
    for d in updates:
        if d.get("kind") not in KINDS or not d.get("title") or not d.get("title_te"):
            stop(f"{d['id']} has an unknown kind or no title in both languages")
    for d in updates + appdata:
        for k in ("url", "url2"):
            if d.get(k) and not re.match(r"https?://", d[k]):
                stop(f"{d['id']} has a bad link: {d[k]!r}")
    new_t, old_t = dt.datetime.fromisoformat(at), dt.datetime.fromisoformat(old["at"])
    if new_t < old_t:
        stop(f"the export ({at}) is older than the published news ({old['at']})")
    # The 06:00 IST edition goes out the evening before in Europe, up to 5.5 hours early.
    if new_t > dt.datetime.now(IST) + dt.timedelta(hours=6):
        stop(f"the export is dated in the future ({at})")
    # Old stories are pruned a few at a time. A big drop means the export was cut off.
    for name, new in (("updates", updates), ("appdata", appdata)):
        if len(new) < 0.7 * len(old[name]):
            stop(f"{name} fell from {len(old[name])} to {len(new)} documents")


def main():
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) != 2:
        sys.exit(__doc__)
    updates, appdata = load(args[0]), load(args[1])
    index, sw = ROOT / "index.html", ROOT / "sw.js"
    html, worker = index.read_bytes().decode("utf-8"), sw.read_bytes().decode("utf-8")
    found = SNAP.findall(html)
    if len(found) != 1:
        stop(f"index.html has {len(found)} snapdata blocks, expected 1")
    old = json.loads(found[0][1])
    at = edition(updates)
    check(updates, appdata, old, at)

    by_id = lambda docs: {d["id"]: d for d in docs}
    was, now = by_id(old["updates"]), by_id(updates)
    added = [d for i, d in now.items() if i not in was]
    removed = [i for i in was if i not in now]
    changed = [i for i in now if i in was and now[i] != was[i]]
    print(f"Edition {at}: {len(added)} new, {len(changed)} changed, {len(removed)} removed, {len(now)} stories in all")
    for d in added:
        print(f"  + {d['title']}")
    if now == was and by_id(appdata) == by_id(old["appdata"]):
        print("Already up to date, nothing to publish")
        return

    data = json.dumps({"at": at, "updates": updates, "appdata": appdata}, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c")
    html = SNAP.sub(lambda m: m[1] + data + m[3], html)
    ver = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    worker, n = re.subn(r"(Version |mana-telugu-)\d{14}", lambda m: m[1] + ver, worker)
    if n != 2:
        stop(f"sw.js has {n} version marks, expected 2")
    if "--check" in sys.argv:
        print("Check only, nothing written")
        return
    index.write_bytes(html.encode("utf-8"))
    sw.write_bytes(worker.encode("utf-8"))
    print("Updated index.html and sw.js")


if __name__ == "__main__":
    main()
