"""Build the agent-friendly files from the bird data in index.html.

  python3 tools/agent_files.py

Run it after every change to the bird data (the sync does this). It writes:
  birds.json   clean, public JSON of every bird (no drawing data)
  llms.txt     plain-language guide plus the full list, for AI agents (llmstxt.org)
  sitemap.xml  for crawlers
  robots.txt   allows all crawlers and AI agents, points to the sitemap
and refreshes three generated blocks inside index.html:
  - the meta description (species count)
  - <!--agent:head--> ... <!--/agent:head-->  alternate links + schema.org JSON-LD
  - <!--agent:body--> ... <!--/agent:body-->  a <noscript> text version of the list
Everything is rebuilt from scratch each run, so it never goes stale.
"""
import datetime, html, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
import birds as B

SITE = "https://birds.roshnisubudhi.com/"
NZ = re.compile(r"new zealand|w[aā]naka|queenstown|franz josef|kaik[oō]ura|glenorchy|christchurch", re.I)


def country(s):  # same rule as ctryOf() in index.html
    if s.get("country"):
        return s["country"]
    p = s.get("place") or ""
    if NZ.search(p):
        return "New Zealand"
    if re.search("singapore", p, re.I):
        return "Singapore"
    return "India"


def first(b):  # same rule as first() in index.html
    dated = sorted((s for s in b.get("sightings", []) if s.get("date")), key=lambda s: s["date"])
    return dated[0] if dated else (b.get("sightings") or [{"date": "", "place": ""}])[0]


def public(b):
    sightings = sorted(b.get("sightings", []), key=lambda s: s.get("date") or "", reverse=True)
    f = first(b)
    return {
        "id": b["id"],
        "url": SITE + "#" + b["id"],
        "name": b["name"],
        "scientific_name": b.get("sci", ""),
        "description": b.get("desc", ""),
        "notes": b.get("notes", ""),
        "first_spotted": {"date": f.get("date", ""), "place": f.get("place", ""), "country": country(f)},
        "countries": sorted({country(s) for s in b.get("sightings", [])}),
        "sightings": [{"date": s.get("date", ""), "place": s.get("place", ""), "country": country(s)}
                      for s in sightings],
        "photos": [SITE + p["id"] for p in b.get("photos", [])],
    }


def esc(t):
    return html.escape(t or "", quote=True)


def main():
    birds = [public(b) for b in B.read()]
    birds.sort(key=lambda b: b["name"].lower())
    n = len(birds)
    today = datetime.date.today().isoformat()
    by_country = {}
    for b in birds:
        for c in b["countries"]:
            by_country[c] = by_country.get(c, 0) + 1
    countries = sorted(by_country, key=lambda c: -by_country[c])
    latest = max(birds, key=lambda b: b["first_spotted"]["date"] or "")
    summary = (f"Roshni’s bird life list: {n} species seen across {', '.join(countries[:-1])} and "
               f"{countries[-1]}, with sighting dates, places and her own photos.") if len(countries) > 1 else \
              f"Roshni’s bird life list: {n} species, with sighting dates, places and her own photos."

    # birds.json
    feed = {
        "title": "Life list of Roshni",
        "url": SITE,
        "description": summary,
        "updated": today,
        "species_count": n,
        "species_by_country": {c: by_country[c] for c in countries},
        "latest_lifer": {"id": latest["id"], "name": latest["name"], **latest["first_spotted"]},
        "fields": {
            "first_spotted": "Earliest dated sighting (the day the species became a 'lifer').",
            "sightings[].date": "YYYY-MM-DD, or YYYY-MM / YYYY when only the month or year is known, or empty.",
            "url": "Direct link to the bird on the website; opens its detail view.",
            "photos": "Roshni's own photographs. Please credit 'Roshni Subudhi' and link to the site if reused.",
        },
        "birds": birds,
    }
    with open("birds.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, indent=1)
        f.write("\n")

    # llms.txt
    L = [f"# Life list of Roshni", "",
         f"> {summary} The site is a hand-painted, Monet-inspired gallery; every bird is drawn in code, "
         f"so this file and birds.json are the easiest way to read the list.", "",
         f"- Species seen: {n}",
         "- By country: " + ", ".join(f"{c} {by_country[c]}" for c in countries),
         f"- Latest lifer: {latest['name']} ({latest['first_spotted']['date'] or 'date unknown'}"
         + (f", {latest['first_spotted']['place']}" if latest['first_spotted']['place'] else "") + ")",
         f"- Last updated: {today}",
         "- Owner: Roshni Subudhi. Photos are hers; please credit and link if you quote or reuse them.",
         "",
         "## Data", "",
         f"- [birds.json]({SITE}birds.json): every bird with scientific name, description, notes, all sightings "
         "(date, place, country) and photo URLs",
         f"- [Website]({SITE}): the interactive gallery (needs JavaScript)",
         "",
         "## Birds", "",
         "Each name links to that bird on the site (the link opens its page with photos and every sighting).", "",
         "Name (scientific name) — first spotted date, place · countries · number of sightings and photos", ""]
    for b in birds:
        f0 = b["first_spotted"]
        where = ", ".join(x for x in [f0["date"], f0["place"]] if x) or "date unknown"
        L.append(f"- [{b['name']}]({b['url']}) (*{b['scientific_name']}*) — first spotted {where} · "
                 f"{', '.join(b['countries'])} · {len(b['sightings'])} sighting{'s' * (len(b['sightings']) != 1)}, "
                 f"{len(b['photos'])} photo{'s' * (len(b['photos']) != 1)}. {b['description']}"
                 + (f" Roshni’s note: {b['notes']}" if b["notes"] else ""))
    with open("llms.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")

    # sitemap + robots
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f" <url><loc>{SITE}{p}</loc><lastmod>{today}</lastmod></url>\n"
                          for p in ["", "llms.txt", "birds.json"])
                + "</urlset>\n")
    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write("# Everyone is welcome, including AI agents and assistants.\n"
                "# The easiest way to read this life list: /llms.txt (text) or /birds.json (data).\n"
                "User-agent: *\nAllow: /\n\n"
                f"Sitemap: {SITE}sitemap.xml\n")

    # index.html blocks
    ld = {
        "@context": "https://schema.org",
        "@type": "WebSite", "name": "Life list of Roshni", "url": SITE, "description": summary,
        "author": {"@type": "Person", "name": "Roshni Subudhi"},
        "dateModified": today,
        "mainEntity": {
            "@type": "ItemList", "name": "Bird species seen by Roshni", "numberOfItems": n,
            "itemListElement": [{
                "@type": "ListItem", "position": i + 1,
                "url": b["url"],
                "item": {"@type": "Taxon", "name": b["name"], "alternateName": b["scientific_name"],
                         "taxonRank": "species"}}
                for i, b in enumerate(birds)]},
    }
    ld_txt = json.dumps(ld, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    head = ("<!--agent:head-->"
            f'<link rel="alternate" type="text/plain" title="Text version for AI agents" href="llms.txt">'
            f'<link rel="alternate" type="application/json" title="Bird data" href="birds.json">'
            f'<link rel="sitemap" type="application/xml" href="sitemap.xml">'
            f'<script type="application/ld+json">{ld_txt}</script>'
            "<!--/agent:head-->")
    items = "".join(
        f"<li><a href=\"#{esc(b['id'])}\">{esc(b['name'])}</a> (<i>{esc(b['scientific_name'])}</i>), first spotted "
        f"{esc(', '.join(x for x in [b['first_spotted']['date'], b['first_spotted']['place']] if x) or 'date unknown')}</li>" for b in birds)
    body = ("<!--agent:body--><noscript><main><h1>Life list of Roshni</h1>"
            f"<p>{esc(summary)} The full data is in <a href=\"birds.json\">birds.json</a> and "
            f"<a href=\"llms.txt\">llms.txt</a>.</p><ol>{items}</ol></main></noscript><!--/agent:body-->")

    page = open(B.PATH, encoding="utf-8").read()
    page = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="{esc(summary)}">', page, count=1)
    if "<!--agent:head-->" in page:
        page = re.sub(r"<!--agent:head-->.*?<!--/agent:head-->", lambda m: head, page, count=1, flags=re.S)
    else:
        page = page.replace("</head>", head + "</head>", 1)
    if "<!--agent:body-->" in page:
        page = re.sub(r"<!--agent:body-->.*?<!--/agent:body-->", lambda m: body, page, count=1, flags=re.S)
    else:
        page = page.replace("<body>", "<body>" + body, 1)
    open(B.PATH, "w", encoding="utf-8").write(page)
    print(f"agent files rebuilt: {n} species")


if __name__ == "__main__":
    main()
