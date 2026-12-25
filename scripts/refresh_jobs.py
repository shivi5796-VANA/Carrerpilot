import json, re, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

QUERIES = [
    '"customer success manager" Gurugram OR Gurgaon OR Delhi OR India remote jobs',
    '"customer experience manager" India Gurugram jobs',
    '"program manager" OR "program operations" Gurugram OR Delhi OR India remote jobs',
    '"business operations manager" OR "AI operations" India jobs',
    '"implementation manager" OR "delivery manager" India remote jobs',
    '"customer success operations" India jobs',
    'site:jobs.lever.co India "customer success" OR "program manager"',
    'site:boards.greenhouse.io India "customer success" OR "program manager"',
]
TERMS = ("customer success","customer experience","program manager","program operations",
         "business operations","ai operations","implementation manager",
         "customer operations","delivery manager","customer success operations")
NEGATIVE = ("internship","intern -","field sales","telecaller","commission only","remote - brazil","remote - usa","remote - united states")
def clean(s):
    return re.sub(r"\\s+"," ",re.sub(r"<[^>]+>"," ",s or "")).strip()
def score(title, desc):
    t=(title+" "+desc).lower()
    value=35
    for words, points in [
        (("customer success","customer experience","customer operations"),25),
        (("program manager","program operations","business operations"),24),
        (("implementation","delivery manager","ai operations"),18),
        (("gurugram","gurgaon","delhi","india","remote"),10),
        (("senior","lead","manager","head"),8),
    ]:
        if any(w in t for w in words): value+=points
    if any(w in t for w in NEGATIVE): value-=45
    return max(0,min(95,value))
found={}
cutoff=datetime.now(timezone.utc)-timedelta(days=30)
for query in QUERIES:
    rss="https://news.google.com/rss/search?q="+urllib.parse.quote(query)+"&hl=en-IN&gl=IN&ceid=IN:en"
    request=urllib.request.Request(rss,headers={"User-Agent":"Mozilla/5.0 CareerPilot/1.0"})
    try:
        root=ET.fromstring(urllib.request.urlopen(request,timeout=25).read())
        for node in root.findall(".//item"):
            title=clean(node.findtext("title"))
            if title.rsplit(" - ",1)[-1].lower() in ("lever","greenhouse","global south opportunities","shopify"):
                title=title.rsplit(" - ",1)[0]
            link=(node.findtext("link") or "").strip()
            description=clean(node.findtext("description"))
            if not title or not link: continue
            text=(title+" "+description).lower()
            if not any(term in text for term in TERMS): continue
            pub=node.findtext("pubDate") or ""
            try:
                dt=parsedate_to_datetime(pub)
                if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
                if dt < cutoff: continue
                posted=dt.date().isoformat()
            except Exception:
                posted=""
            parts=title.split(" - ",1)
            company=parts[0] if len(parts)>1 else "See employer listing"
            role=parts[1] if len(parts)>1 else title
            found[link]={
                "role":role,"company":company,
                "location":"India / Gurugram / Delhi NCR / Remote (verify)",
                "score":score(title,description),"url":link,"status":"New",
                "posted":posted,
                "notes":"Public search lead. Verify job title, location, eligibility and live status on the employer's careers page.",
                "source":"Google News public job index"
            }
    except Exception as exc:
        print("RSS query failed:",query,repr(exc))
jobs=sorted(found.values(),key=lambda x:(x.get("posted",""),x["score"]),reverse=True)[:150]
payload={"updated_at":datetime.now(timezone.utc).isoformat(),
         "source":"Public RSS job discovery; employer verification required",
         "jobs":jobs}
with open("jobs.json","w",encoding="utf-8") as f:
    json.dump(payload,f,ensure_ascii=False,indent=2)
print("Wrote",len(jobs),"unique job leads")
