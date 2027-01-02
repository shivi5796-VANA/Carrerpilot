"""CareerPilot job feed. Uses free public Greenhouse, Lever and Ashby job boards (no key, no payment)."""
import json, re, urllib.request
from datetime import datetime, timezone, timedelta

# Add a company by using the name that appears in its job board address.
BOARDS = {
    "lever": ["Sprinto", "netomi", "hevodata", "firemon", "jumpcloud", "paytm"],
    "greenhouse": [],
    "ashby": [],
}
TITLES = ("customer success", "customer experience", "customer onboarding", "customer lifecycle",
          "retention", "business operations", "strategy & operations", "strategy and operations",
          "operations lead", "operations manager", "program manager", "program operations",
          "delivery manager", "implementation manager", "service excellence", "process improvement")
EXCLUDE = (r"engineer", r"developer", r"scientist", r"intern(ship)?\b", r"technical program", r"architect", r"sdr\b",
           r"growth", r"telco", r"acquisition", r"sales\b", r"marketing")
# Requirements in the full description that rule a role out.
BODY_EXCLUDE = (r"telecom vas", r"virtual private cloud", r"s3 buckets", r"strong sql",
                r"technical program management", r"software development life ?cycle")
MAX_MIN_YEARS = 8  # skip postings that ask for more experience than this
PLACES = (("gurugram", 20), ("gurgaon", 20), ("delhi", 18), ("noida", 18), ("pune", 14))
OUT = "jobs.json"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CareerPilot/2.0"})
    return json.load(urllib.request.urlopen(req, timeout=25))

def iso(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, timezone.utc).date().isoformat()
    return (value or "")[:10]

def fetch(kind, name):
    """Yield (title, location, url, date, is_remote, description)."""
    if kind == "lever":
        for j in get(f"https://api.lever.co/v0/postings/{name}?mode=json"):
            c = j.get("categories") or {}
            places = " / ".join(c.get("allLocations") or [c.get("location") or ""])
            yield j["text"], places, j["hostedUrl"], iso(j.get("createdAt")), j.get("workplaceType") == "remote", " ".join(
                [j.get("descriptionPlain") or "", j.get("additionalPlain") or ""] + [x.get("content", "") for x in j.get("lists") or []])
    elif kind == "greenhouse":
        for j in get(f"https://boards-api.greenhouse.io/v1/boards/{name}/jobs?content=true")["jobs"]:
            place = (j.get("location") or {}).get("name", "")
            yield j["title"], place, j["absolute_url"], iso(j.get("first_published") or j.get("updated_at")), "remote" in place.lower(), j.get("content") or ""
    else:
        for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{name}")["jobs"]:
            yield j["title"], j.get("location", ""), j["jobUrl"], iso(j.get("publishedAt")), bool(j.get("isRemote")), j.get("descriptionPlain") or ""

def place_points(location, remote):
    low = location.lower()
    for word, points in PLACES:
        if word in low:
            return points
    # Remote counts only when the posting itself names India.
    if "india" in low and (remote or "remote" in low):
        return 18
    return None

def score(title, location, remote):
    t = title.lower()
    if any(re.search(r"\b" + w, t) for w in EXCLUDE):
        return None
    if not any(w in t for w in TITLES):
        return None
    place = place_points(location, remote)
    if place is None:
        return None
    value = 50 + place
    value += 20 if ("customer success" in t or "customer experience" in t or "operations" in t) else 12
    if re.search(r"\b(senior|sr|lead|manager)\b", t):
        value += 8
    if re.search(r"\b(director|vp|head|principal|associate|executive)\b", t):
        value -= 20
    return max(0, min(95, value))

def fits(description):
    text = re.sub(r"<[^>]+>|&[a-z#0-9]+;", " ", description).lower()
    if any(re.search(w, text) for w in BODY_EXCLUDE):
        return False
    years = re.search(r"(\d{1,2})\s*(?:\+|-|–|to)?\s*(?:\d{1,2})?\s*\+?\s*years", text)
    return not years or int(years.group(1)) <= MAX_MIN_YEARS

def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            old = {j["url"]: j for j in json.load(f).get("jobs", [])}
    except (OSError, ValueError):
        old = {}
    cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).date().isoformat()
    found, failed, loaded = {}, [], 0
    for kind, names in BOARDS.items():
        for name in names:
            try:
                for title, location, url, posted, remote, description in fetch(kind, name):
                    loaded += 1
                    value = score(title, location, remote)
                    if value is None or not fits(description):
                        continue
                    found[url] = {"id": url, "role": title, "company": name.title(), "location": location,
                                  "score": value, "url": url, "status": "New", "posted": posted,
                                  "notes": "Older than 30 days, confirm it is still active." if posted < cutoff else "Open on the employer's job board at last refresh. Check experience requirement.",
                                  "source": f"Employer job board ({kind})"}
            except Exception as exc:
                failed.append(name)
                print("Board failed:", name, repr(exc))
    if not loaded and old:
        print("Nothing fetched; keeping the existing feed.")
        return
    jobs = sorted(found.values(), key=lambda j: (j["score"], j["posted"]), reverse=True)[:100]
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.now(timezone.utc).isoformat(),
                   "source": "Employer job boards (Greenhouse, Lever, Ashby)",
                   "failed_boards": failed, "jobs": jobs}, f, ensure_ascii=False, indent=2)
    print("Wrote", len(jobs), "jobs; failed boards:", failed)

if __name__ == "__main__":
    main()
