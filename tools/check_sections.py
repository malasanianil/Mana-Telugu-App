#!/usr/bin/env python3
"""Check news-sections.json before it is published. Changes nothing.

Usage: python3 tools/check_sections.py <published.json> [--approved id,id,...]

<published.json> is the version now on main:
  git show origin/main:news-sections.json > /tmp/published.json

Politics and Fact check items go live only after Anil's OK. Any new, changed or
removed one is an error unless its id is listed after --approved.
"""
import datetime as dt
import json
import pathlib
import re
import sys

HOLD = {"politics", "fact"}
TIPS = {"health", "food", "money"}
GROUP_B = ("newsonair.gov.in", "ddnews.gov.in", "sansad.in", "niti.gov.in", "fssai.gov.in")
TELUGU = re.compile(r"[\u0c00-\u0c7f]")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOTES = ("note", "note_te", "te", "en", "turn", "freq", "freq_te")


def check(new, old, approved, today):
    bad = []
    secs = {s["id"]: s for s in new["sections"]}
    olds = {s["id"]: s for s in old["sections"]}
    if list(secs) != list(olds):
        bad.append("the list of sections changed")
    for k, s in secs.items():
        if any(s.get(f) != olds.get(k, {}).get(f) for f in NOTES):
            bad.append(f"section {k}: a name, note or frequency changed")
        if not olds.get(k, s)["updated"] <= s["updated"] <= today:
            bad.append(f"section {k}: 'updated' went back or is in the future")
    ids, count = set(), {}
    for i in new["items"]:
        w = i.get("id", "?")
        if w in ids:
            bad.append(f"{w}: id used twice")
        ids.add(w)
        sec = i.get("sec")
        count[sec] = count.get(sec, 0) + 1
        if sec not in secs:
            bad.append(f"{w}: unknown section {sec}")
        for f in ("title", "body", "title_te", "body_te"):
            v = i.get(f) or ""
            if not v.strip():
                bad.append(f"{w}: {f} is empty")
            elif f.endswith("_te") and not TELUGU.search(v):
                bad.append(f"{w}: {f} is not in Telugu")
            elif "<" in v:
                bad.append(f"{w}: {f} holds markup")
        if i.get("pub"):
            try:
                if dt.date.fromisoformat(i["pub"]).isoformat() > today:
                    bad.append(f"{w}: published in the future")
            except ValueError:
                bad.append(f"{w}: bad date {i['pub']}")
        elif "pub" not in i:
            bad.append(f"{w}: no pub field")
        src = i.get("src") or []
        if not src or any(not s.get("name") or not re.match(r"https?://[^\s]+$", s.get("url", "")) for s in src):
            bad.append(f"{w}: a source name or link is missing")
        urls = " ".join(s.get("url", "") for s in src)
        if i.get("label") not in ("summary", "translated", "republished"):
            bad.append(f"{w}: no label")
        elif i["label"] != "summary" and any(d in urls for d in GROUP_B):
            bad.append(f"{w}: this source allows only a summary")
        if "cdc.gov" in urls and "CDC does not endorse" not in i.get("credit", ""):
            bad.append(f"{w}: the CDC line is missing")
        v = i.get("views") or []
        if sec == "politics" and (len(v) < 2 or any(not x.get(f) for x in v for f in ("who", "who_te", "te", "en"))):
            bad.append(f"{w}: needs at least two sides, in both languages")
    for k in secs:
        n = count.get(k, 0)
        if n > (7 if k in TIPS else 5) or n < 1:
            bad.append(f"section {k}: {n} items")
        if k in TIPS and n != 7:
            bad.append(f"section {k}: needs 7 tips, has {n}")
    held = lambda d: {i["id"]: i for i in d["items"] if i.get("sec") in HOLD}
    a, b = held(new), held(old)
    for w in sorted(set(a) | set(b)):
        if a.get(w) != b.get(w) and w not in approved:
            bad.append(f"{w}: Politics or Fact check item changed without Anil's OK")
    return bad


def main():
    args = sys.argv[1:]
    approved = set()
    if "--approved" in args:
        n = args.index("--approved")
        approved = set(args[n + 1].split(","))
        del args[n:n + 2]
    if len(args) != 1:
        sys.exit(__doc__)
    new = json.loads((pathlib.Path(__file__).resolve().parent.parent / "news-sections.json").read_text("utf-8"))
    old = json.loads(pathlib.Path(args[0]).read_text("utf-8"))
    bad = check(new, old, approved, dt.datetime.now(IST).date().isoformat())
    if bad:
        sys.exit("DO NOT PUBLISH:\n- " + "\n- ".join(bad))
    before = {i["id"]: i for i in old["items"]}
    print(f"OK: {len(new['items'])} items, {sum(before.get(i['id']) != i for i in new['items'])} new or changed")


if __name__ == "__main__":
    main()
