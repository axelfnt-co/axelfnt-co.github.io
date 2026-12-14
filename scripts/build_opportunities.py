#!/usr/bin/env python3
"""Build the Opportunities index and one page per opportunity.

Each opportunity is one JSON file in data/opportunities/. To add a property:
  1. Copy data/opportunities/hh-01.json to a new file and edit it.
  2. Put its images in assets/opportunities/<id>/ (see the names in the JSON).
  3. Run:  python3 scripts/build_opportunities.py

Flags in the JSON:
  status            available | under_review | in_contract | sold | withdrawn
  private           true  -> page gets noindex, no canonical or social preview,
                             and is left off the public index, sitemap and llms.txt.
  disclose_address  false -> blind version: no address, no identifying photos.

Use --preview to list private opportunities on the index (for a private preview only).
"""
import json, html, sys, pathlib
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "opportunities"
PREVIEW = "--preview" in sys.argv

STATUS = {
    "available":    ("Available", True),
    "under_review": ("Under review", True),
    "in_contract":  ("In contract", False),
    "sold":         ("Sold", False),
    "withdrawn":    ("Withdrawn", False),
}

e = html.escape


def ver(name):
    """Short fingerprint of a file, added to its link so browsers fetch the new copy after each change."""
    import hashlib
    return hashlib.sha1((ROOT / name).read_bytes()).hexdigest()[:8]
PRIVATE_BODY = "Hi Axel,\n\nI would like to hear about private opportunities.\n\nName:\nBuyer / Broker:\nWhat I am looking for:\nFunding method:\nPhone number:\n\nThank you."


def shell_parts():
    """Header, footer and scripts come from the live Deals page, so they stay identical."""
    s = (ROOT / "deals.html").read_text()
    head_icons = s[s.index('<link rel="icon"'):s.index('<meta name="theme-color"')]
    header = s[s.index('<header id="top">'):s.index('<nav id="sub"')]
    tail = s[s.index('<p class="colophon">'):]
    return head_icons, header, tail


def sub_nav(current, prefix):
    items = [("Closed deals", f"{prefix}deals"), ("Opportunities", f"{prefix}opportunities"), ("Reviews", f"{prefix}reviews")]
    lis = "\n".join(
        f'  <li><a href="{h}"{" aria-current=\"page\"" if n == current else ""}>{n}</a></li>' for n, h in items)
    return f'<nav id="sub" aria-label="Deals pages"><ul>\n{lis}\n</ul></nav>'


def head(title, desc, private, prefix, icons, canonical=None, og_image=None):
    meta = []
    if private:
        meta.append('<meta name="robots" content="noindex, nofollow, noarchive">')
        meta.append('<meta name="referrer" content="no-referrer">')
    else:
        if canonical:
            meta.append(f'<link rel="canonical" href="{canonical}">')
            meta.append(f'<meta property="og:url" content="{canonical}">')
        meta += ['<meta property="og:type" content="website">', '<meta property="og:site_name" content="Axel Fuente Morel">',
                 f'<meta property="og:title" content="{e(title)}">', f'<meta property="og:description" content="{e(desc)}">']
        if og_image:
            meta += [f'<meta property="og:image" content="{og_image}">', '<meta name="twitter:card" content="summary_large_image">']
    icons = icons.replace('href="/', f'href="{prefix}')
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
{icons}<meta name="theme-color" content="#1A2415">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{chr(10).join(meta)}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Anton&family=Google+Sans:wght@400;500;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{prefix}site.css?v={ver("site.css")}">
<link rel="stylesheet" href="{prefix}opportunity.css?v={ver("opportunity.css")}">
</head>
<body>
"""


def fix_prefix(block, prefix):
    return block.replace('href="/', f'href="{prefix}') if prefix != "/" else block


# ---------- email templates ----------
def mailto(d, key, src_note=True):
    tag = f"[{d['campaign']}]"
    n = d["short_name"]
    t = {
        "walk": (f"{tag} Walkthrough Request — Buyer",
                 f"Hi Axel,\n\nI'm interested in {n} and would like to arrange a walkthrough.\n\nFull name:\nPurchasing entity, if applicable:\nIntended use:\nFunding method:\nPreferred showing dates:\nPhone number:\n\nPlease send me the instructions for submitting proof of funds securely.\n\nThank you."),
        "register": (f"{tag} Buyer Registration — Broker / Representative",
                 f"Hi Axel,\n\nI have a buyer interested in {n}.\n\nMy name:\nBrokerage or company:\nProfessional role:\nBuyer or purchasing entity:\nFunding method:\nEstimated acquisition timeline:\nPreferred showing dates:\nPhone number:\n\nPlease confirm the buyer registration process, showing requirements and applicable brokerage arrangements.\n\nThank you."),
        "rep_walk": (f"{tag} Walkthrough Request — Broker / Representative",
                 f"Hi Axel,\n\nI represent a buyer and would like to arrange a walkthrough of {n}.\n\nMy name:\nBrokerage or company:\nBuyer or purchasing entity:\nFunding method:\nPreferred showing dates:\nPhone number:\n\nPlease confirm the registration and proof of funds steps.\n\nThank you."),
        "offer": (f"{tag} Purchase Offer",
                 f"Hi Axel,\n\nI would like to submit the following offer for {n}.\n\nBuyer or purchasing entity:\nPurchase price:\nFunding method:\nProposed contract deposit:\nProposed closing timeline:\nContingencies, if any:\nAdditional terms or conditions:\nAttorney information, if available:\nBuyer representative, if applicable:\nPhone number:\n\nPlease confirm receipt and provide instructions for submitting supporting documentation securely.\n\nThank you."),
        "rep_offer": (f"{tag} Purchase Offer — Broker / Representative",
                 f"Hi Axel,\n\nI would like to submit my client's offer for {n}.\n\nMy name and brokerage:\nBuyer or purchasing entity:\nPurchase price:\nFunding method:\nProposed contract deposit:\nProposed closing timeline:\nContingencies, if any:\nAdditional terms or conditions:\nBuyer's attorney, if available:\nPhone number:\n\nPlease confirm receipt and provide instructions for submitting supporting documentation securely.\n\nThank you."),
        "info": (f"{tag} Additional Information Request",
                 "Hi Axel,\n\nI've reviewed the property information and would like to clarify the following before moving forward:\n\nQuestion or document requested:\n\nMy name:\nBuyer / Broker / Representative:\nPhone number:\n\nThank you."),
        "coop": (f"{tag} Broker's Compensation Request",
                 f"Hi Axel,\n\nI represent a buyer for {n} and would like to confirm the buyer broker's compensation.\n\nName:\nBrokerage:\nLicense type:\nBuyer profile:\nPhone number:\n\nPlease share the compensation terms and the registration process.\n\nThank you."),
    }[key]
    return f'mailto:{d["inbox"]}?subject={quote(t[0])}&body={quote(t[1])}'


def a_mail(d, key, text, cls="cta", track=None):
    return (f'<a class="{cls}" href="{e(mailto(d, key))}" data-mail="{key}" data-track="{track or key}">{text}</a>')


def picture(d, img, sizes, cls="", eager=False, prefix="/"):
    base = f'{prefix}assets/opportunities/{d["id"]}/{img["name"]}'
    ws = img["widths"]
    srcset = lambda ext: ", ".join(f"{base}-{w}.{ext} {w}w" for w in ws if w <= img["w"] or w == ws[0])
    big = max(w for w in ws if w <= img["w"])
    return (f'<picture><source type="image/webp" srcset="{srcset("webp")}" sizes="{sizes}">'
            f'<img src="{base}-{ws[0]}.jpg" srcset="{srcset("jpg")}" sizes="{sizes}" width="{img["w"]}" height="{img["h"]}" '
            f'alt="{e(img["alt"])}" {"fetchpriority=\"high\"" if eager else "loading=\"lazy\""} decoding="async" '
            f'data-full="{base}-{big}.jpg"{f" class=\"{cls}\"" if cls else ""}></picture>')


RAIL_IDLE = """    // Names show only while scrolling; once scrolling stops, back to numbers.
    var idle;
    window.addEventListener('scroll', function(){
      rail.classList.add('is-scrolling');
      clearTimeout(idle);
      idle = setTimeout(function(){ rail.classList.remove('is-scrolling'); }, 700);
    }, { passive: true });
"""

def build_page(d, icons, header, tail):
    prefix = "../"
    blind = not d.get("disclose_address", False)
    label, open_ = STATUS[d["status"]]
    title = f'{d["campaign"]} · {"A townhouse in Sugar Hill" if blind else d["address"]} | Axel Fuente Morel'
    desc = d["index_blurb"]
    out = [head(title, desc, d["private"], prefix, icons)]
    out.append(fix_prefix(header, prefix))
    out.append(sub_nav("Opportunities", prefix))
    out.append('<div id="page">')

    # 00 hero
    where = d["blind_area_line"] if blind else f'{d["address"]} · {d["area_line"]}'
    facts = " · ".join(d["facts_line"])
    ctas = ""
    if open_:
        dl = (f'<p class="op-deadline" data-deadline="{d["deadline"]}"><span class="op-deadline-k">Offers due</span> '
              f'<span class="op-deadline-v">{e(d["deadline_short"])}{(' <span class="op-deadline-t">' + e(d["deadline_time"]) + '</span>') if d.get("deadline_time") else ""}</span> <span class="op-deadline-n" aria-live="polite"></span></p>') if d.get("deadline") else ""
        steps = ('<ol class="op-steps">' + "".join(f'<li><b>{e(a)}</b><span>{e(b)}</span></li>' for a, b in d["steps"]) + '</ol>') if d.get("steps") else ""
        ctas = dl + (f'<p class="op-actions">{a_mail(d, "walk", "Request a walkthrough", "btn", "hero-walk")}'
                f'{a_mail(d, "offer", "Submit an offer", "cta", "hero-offer")}</p>'
                f'<p class="op-quiet">{e(d["hero_note"])}</p>') + steps
    else:
        ctas = f'<p class="op-quiet">This property is {label.lower()}. It is no longer taking walkthroughs or offers.</p>'
    out.append(f'''<section class="hero op-hero">
  <p class="label"><span class="acc">00</span> <span class="sep" aria-hidden="true"></span> <span data-t="{d["market"]}">{d["market"]}</span></p>
  <div class="op-hero-body">
    <h1>{e(d["title"])}<span class="two">{e(d["title_two"])}</span></h1>
    <p class="op-where">{e(where)}</p>
    <p class="op-price"><span class="op-price-n">{e(d["price"])}</span> <span class="tag op-status op-status-{d["status"]}">{label}</span></p>
    <p class="op-facts">{e(facts)}</p>
    {ctas}
  </div>
</section>''')
    out.append('<main id="content" class="op">')
    hero = d["hero_image"]
    if not (blind and hero.get("identifying")):
        out.append(f'<figure class="op-wide op-lead op-photo">'
                   f'{picture(d, hero, "(max-width: 1000px) 100vw, 1060px", eager=True, prefix=prefix)}'
                   f'<figcaption>{e(hero["caption"])}</figcaption></figure>')

    # 01
    out.append('<h2 id="opportunity">The opportunity.</h2>')
    out += [f"<p>{p}</p>" for p in d["opportunity"]]

    # 02 numbers: one calm grid, sources in one line underneath
    cells = []
    for r in d["numbers"]:
        cls = "op-fact" + (" op-fact-big" if r.get("big") else "") + (" op-fact-wide" if r.get("wide") else "")
        cells.append(f'<div class="{cls}"><dt>{e(r["label"])}</dt><dd>{" · ".join((f'<span class="op-nw">{e(x)}</span>' if len(x) <= 18 else e(x)) for x in r["value"].split(" · "))}</dd></div>')
    out.append('<h2 id="numbers">The numbers.</h2>')
    out.append('<dl class="op-wide op-grid">' + "".join(cells) + '</dl>')
    if d.get("numbers_note"):
        out.append(f'<p class="op-small">{e(d["numbers_note"])}</p>')

    # comps: how the price compares
    C = d.get("comps")
    if C:
        import statistics
        sold = C["sold"]; psfs = [c["psf"] for c in sold]
        ask_psf = round(int(d["price"].replace("$", "").replace(",", "")) / d["building_sf"])
        med = int(statistics.median(psfs) + 0.5); near = [c["psf"] for c in sold if c["mi"] <= 0.25]
        near_med = int(statistics.median(near) + 0.5) if near else None
        above = sum(p > ask_psf for p in psfs)
        lo, hi = 300, 850
        def pct(v): return max(2, min(100, (v - lo) / (hi - lo) * 100))
        def money(v): return f"${v/1e6:.2f}M".replace(".00M", "M") if v % 10000 else f"${v/1e6:g}M"
        rows = [dict(c, kind="sold") for c in sold] + [dict(c, kind="contract") for c in C.get("contract", [])]
        rows.append(dict(address=(d["address"] if not blind else "This house"), area="Asking price", bdba="5 bd · 3.5 ba", sf=4320, price=int(d["price"].replace("$", "").replace(",", "")), psf=ask_psf, date="", mi=0, kind="subject"))
        rows.sort(key=lambda r: -r["psf"])
        items = []
        for r in rows:
            if r["kind"] == "subject":
                meta = f'Asking {e(d["price"])} · {r["sf"]:,} SF'
                tag = '<span class="tag">This house</span>'
            else:
                meta = f'{e(r["area"])} · {e(r["bdba"])} · {r["sf"]:,} SF · {money(r["price"])} · {e(r["date"] if r["kind"]=="contract" else "Sold " + r["date"])} · {r["mi"]} mi'
                tag = '<span class="op-state">In contract</span>' if r["kind"] == "contract" else ""
            items.append(f'<li class="op-c op-c-{r["kind"]}"><div class="op-c-name"><b>{e(r["address"])}</b>{tag}<span>{meta}</span></div>'
                         f'<div class="op-c-bar" aria-hidden="true"><i style="width:{pct(r["psf"]):.1f}%"></i></div><div class="op-c-psf">${r["psf"]:,}</div></li>')
        out.append('<h2 id="comps">How the price compares.</h2>')
        out.append(f'<p>The asking price works out to ${ask_psf} a square foot. I compared it with {len(sold)} townhouse sales nearby, from December 2024 to September 2026, plus one house in contract.</p>')
        stats = [(f"${ask_psf}", "Asking, per SF"), (f"${med}", f"Median of {len(sold)} sales")]
        if near_med: stats.append((f"${near_med}", f"Median of the {len(near)} closest, within a quarter mile"))
        stats.append((f"{above} of {len(sold)}", f"Sold for more per SF than this asking price"))
        out.append('<div class="op-stats">' + "".join(f'<div><span class="op-n op-n-big">{a}</span><span class="op-src">{e(b)}</span></div>' for a, b in stats) + '</div>')
        out.append('<p class="op-wide op-c-head"><span>Sale</span><span>Price per square foot</span></p>')
        out.append('<ol class="op-wide op-comps">' + "".join(items) + '</ol>')
        out.append('<p>The sales at the low end tended to have fewer baths or need more work. The ones at the top had more baths or were in better condition. This house needs façade work and has open violations, so compare carefully and price the work into your number.</p>')
        out.append(f'<p class="op-small">{e(C["source"])} Price per square foot uses each sale\'s recorded size. This is a comparison, not an appraisal.</p>')

    # 03 property
    gal = [g for g in d["gallery"] if not (blind and g.get("identifying"))]
    out.append('<h2 id="property">The property.</h2>')
    if gal:
        items = []
        for g in gal:
            full = g.get("span") == "F"
            sizes = "(max-width: 1000px) 100vw, 1060px" if full else "(max-width: 640px) 100vw, (max-width: 1000px) 50vw, 520px"
            items.append(f'<figure class="op-photo op-g {"op-g-full" if full else "op-g-half"}">{picture(d, g, sizes, prefix=prefix)}'
                         f'<figcaption><b>{e(g["label"])}</b>{(" " + e(g["caption"])) if g.get("caption") else ""}</figcaption></figure>')
        out.append('<div class="op-wide op-gallery">' + "".join(items) + '</div>')
    fac = [g for g in d.get("facades", []) if not (blind and g.get("identifying"))]
    if fac:
        strip = "".join(f'<figure class="op-photo">{picture(d, g, "(max-width: 640px) 50vw, 260px", prefix=prefix)}<figcaption><b>{e(g["caption"].split(",")[1].split(".")[0].strip())}</b></figcaption></figure>' for g in fac)
        out.append('<p class="op-wide op-strip-head"><span>The façade, 2020 to 2026</span><span>Historical photos</span></p>')
        out.append('<div class="op-wide op-strip">' + strip + '</div>')
    out.append(f'<p class="op-small">{e(d["gallery_note"])}</p>')

    # 04 plans
    P = d["plans"]
    sets = "".join(f'<button type="button" role="tab" aria-selected="{"true" if i == 0 else "false"}" data-set="{s["key"]}">{e(s["label"])}</button>' for i, s in enumerate(P["sets"]))
    floors = "".join(f'<button type="button" aria-pressed="{"true" if k == "all" else "false"}" data-floor="{k}">{e(n)}</button>' for k, n in P["floors"])
    notes = "".join(f'<p class="op-plan-note" data-note="{s["key"]}"{"" if i == 0 else " hidden"}>{e(s["note"])}</p>' for i, s in enumerate(P["sets"]))
    first = P["sets"][0]["key"]
    out.append('<h2 id="plans">Floor plans.</h2>')
    out.append(f'''<div class="op-wide op-plans" data-base="{prefix}assets/opportunities/{d["id"]}/plan-" data-v="{ver("assets/opportunities/" + d["id"] + "/plan-historical-fourth.png")}">
<div class="op-tabs" role="tablist" aria-label="Layout">{sets}</div>
<div class="op-floors" aria-label="Floor">{floors}</div>
<figure class="op-plan"><button class="op-zoom" type="button" data-plan aria-label="Open the plan full screen"><img src="{prefix}assets/opportunities/{d["id"]}/plan-{first}-all.png?v={ver("assets/opportunities/" + d["id"] + "/plan-" + first + "-all.png")}" alt="{e(P["sets"][0]["label"])}, all floors" width="2270" height="1742" decoding="async"></button></figure>
{notes}
</div>''')
    out.append(f'<p class="op-small">{e(P["disclaimer"])} Tap a plan to open it full screen and zoom.</p>')

    # 05 ways
    out.append('<h2 id="ways">Three ways to look at it.</h2>')
    ways = []
    for i, w in enumerate(d["ways"], 1):
        ways.append(f'<section class="op-way"><p class="op-way-label"><span>{i:02d}</span> {e(w["label"])}</p><h3>{e(w["title"])}</h3>' + "".join(f"<p>{p}</p>" for p in w["body"]) + '</section>')
    out.append('<div class="op-ways">' + "".join(ways) + '</div>')
    out.append('<p class="op-small">These are possible strategies, not approved or promised outcomes.</p>')

    # 06 location
    out.append('<h2 id="location">Location and architecture.</h2>')
    out += [f"<p>{p}</p>" for p in d["location"]]
    if not blind:
        out.append('<p class="op-links">' + " ".join(f'<a class="cta" href="{h}" target="_blank" rel="noopener">{e(t)}</a>' for t, h in d["location_links"]) + '</p>')

    # 07 conditions
    out.append('<h2 id="conditions">What you should know before buying.</h2>')
    out.append(f'<p>{e(d["conditions_intro"])}</p>')
    crow = "".join(
        f'<tr><th scope="row">{e(c["issue"])}<span class="op-state op-state-{c["state"].lower()}">{e(c["state"])}</span></th>'
        f'<td data-k="Status">{e(c["status"])}</td><td data-k="What it means">{e(c["impact"])}</td><td data-k="Next step">{e(c["next"])}</td></tr>'
        for c in d["conditions"])
    out.append('<div class="op-wide"><table class="op-cond"><thead><tr><th scope="col">Issue</th><th scope="col">Current status</th><th scope="col">What it means</th><th scope="col">Next step</th></tr></thead><tbody>' + crow + '</tbody></table></div>')

    # open DOB permits: one row per job, same table style as the conditions
    if d.get("permits"):
        prow = "".join(
            f'<tr><th scope="row">{e(r["work"])}<span class="op-src">{e(r["job"])}</span><span class="op-state op-state-{r["state"].lower()}">{e(r["state"])}</span></th>'
            f'<td data-k="What it covers">{e(r["covers"])}</td><td data-k="Dates">{e(r["dates"])}</td><td data-k="Next step">{e(r["next"])}</td></tr>'
            for r in d["permits"])
        out.append(f'<p class="op-wide op-strip-head"><span>{e(d.get("permits_head", "DOB permits"))}</span><span>{e(d.get("permits_tag", ""))}</span></p>')
        out.append('<div class="op-wide"><table class="op-cond"><thead><tr><th scope="col">Permit</th><th scope="col">What it covers</th><th scope="col">Dates</th><th scope="col">Next step</th></tr></thead><tbody>' + prow + '</tbody></table></div>')
        if d.get("permits_note"):
            out.append(f'<p class="op-small">{e(d["permits_note"])}</p>')

    # façade history: what happened, in plain words, with dated records
    if d.get("facade_timeline"):
        out.append('<h2 id="facade">What happened to the façade.</h2>')
        out += [f"<p>{e(p_)}</p>" for p_ in d["facade_intro"]]
        rows = "".join(f'<li class="op-tl-{st.lower()}"><span class="op-tl-d">{e(dt)}</span><span class="op-tl-t">{e(tx)}</span><span class="op-state op-state-{st.lower()}">{e(st)}</span></li>' for dt, tx, st in d["facade_timeline"])
        out.append(f'<ol class="op-wide op-tl">{rows}</ol>')
        out.append(f'<p class="op-small">{e(d["facade_note"])}</p>')

    # 08 documents
    out.append('<h2 id="documents">The document room.</h2>')
    drows = []
    for doc in d["documents"]:
        if doc.get("links"):
            links = " ".join(f'<a href="{h}" target="_blank" rel="noopener" data-track="doc">{e(t)}</a>' for t, h in doc["links"])
            drows.append(f'<tr><th scope="row">{e(doc["name"])}<span class="op-src op-links-inline">{links}</span></th><td>{e(doc["state"])}</td></tr>')
            continue
        href = doc.get("href")
        if blind and href and href.startswith("http"):
            href = None
        name = (f'<a href="{href}"{" target=\"_blank\" rel=\"noopener\"" if href.startswith("http") else ""} data-track="doc">{e(doc["name"])}</a>' if href else e(doc["name"]))
        if not href and doc["state"] == "On request":
            name = f'{e(doc["name"])} <a class="op-req" href="{e(mailto(d, "info"))}" data-mail="info" data-track="doc-request">Request</a>'
        note = f'<span class="op-src">{e(doc["note"])}</span>' if doc.get("note") else ""
        drows.append(f'<tr><th scope="row">{name}{note}</th><td>{e(doc["state"])}</td></tr>')
    out.append('<table class="op-docs">' + "".join(drows) + '</table>')
    if not blind:
        out.append(f'<p class="op-small">City identifiers: {e(d["ids"])}. Confidential documents are shared privately, never on this page.</p>')

    # 09 terms
    out.append('<h2 id="terms">Transaction terms.</h2>')
    out.append(f'<p>{e(d["terms_intro"])}</p>')
    out.append('<table class="op-spec op-terms">' + "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td></tr>' for a, b in d["terms"]) + '</table>')
    out += [f"<p>{e(p)}</p>" for p in d["terms_after"]]

    # 10 next step
    out.append('<h2 id="next">Take the next step.</h2>')
    if open_:
        out.append(f'''<div class="op-paths">
<section class="op-path"><h3>I am a buyer.</h3><p>For buyers, investors, operators and people who plan to live there.</p>
<ul class="op-acts"><li>{a_mail(d, "walk", "Request a walkthrough")}</li><li>{a_mail(d, "offer", "Submit an offer")}</li><li>{a_mail(d, "info", "Ask for more information")}</li></ul></section>
<section class="op-path"><h3>I represent a buyer.</h3><p>For licensed agents, brokers and other authorized representatives.</p>
<ul class="op-acts"><li>{a_mail(d, "rep_walk", "Request a walkthrough")}</li><li>{a_mail(d, "rep_offer", "Submit my client's offer")}</li><li>{a_mail(d, "coop", "Ask about broker&#x27;s compensation")}</li></ul>
<p class="op-small">Your representation of your buyer is respected and documented through the proper brokerage steps.</p></section>
</div>''')
    else:
        out.append(f'<p>This property is {label.lower()}. If you want to hear about the next one, <a href="mailto:{d["inbox"]}?subject={quote("Future opportunities")}">email me</a>.</p>')
    out.append(f'''<p class="op-mailbox">Every link opens an email to <b>{d["inbox"]}</b> with a short form inside. No email app? <button type="button" class="op-copy" data-copy="{d["inbox"]}">Copy the address</button></p>
<p class="op-small">Don't email bank statements or account numbers. I'll send a secure way to share proof of funds. I never ask for passwords or login details.</p>''')

    # 11 faq
    out.append('<h2 id="faq">Questions.</h2>')
    out.append('<table class="faq op-faq">' + "".join(f'<tr><td>{e(q)}</td><td>{a}</td></tr>' for q, a in d["faq"]) + '</table>')

    # closing
    # Editorial order: what it is, the facts, see it, the price case, the risks, the paths, the logistics.
    ORDER = ["opportunity", "numbers", "property", "plans", "comps", "facade", "conditions", "ways", "location", "terms", "documents", "next", "faq"]
    first = next(i for i, x in enumerate(out) if x.startswith('<h2 id="opportunity"'))
    segs, cur = {}, None
    for x in out[first:]:
        if x.startswith('<h2 id="'):
            cur = x[8:x.index('"', 8)]; segs[cur] = []
        segs[cur].append(x)
    out = out[:first] + [x for k in ORDER if k in segs for x in segs[k]]
    out.append('<h2 id="interested">Interested in the property?</h2>')
    out.append(f'<p>{e(d["closing_line"])}</p>')
    if open_:
        out.append(f'<p class="op-actions">{a_mail(d, "walk", "Request a walkthrough", "btn", "close-walk")}{a_mail(d, "offer", "Submit an offer", "cta", "close-offer")}</p>'
                   f'<p>{a_mail(d, "info", "Have another question?", "cta", "close-info")}</p>')
    B = d.get("brokerage")
    broker = (f'Axel Fuente Morel, Licensed Real Estate Salesperson. Direct: +1 (929) 543-9554. '
              f'Brokerage: {e(B["name"])}, {e(B["address"])}. Office: <a href="tel:{B["tel"]}">{e(B["phone"])}</a>. ') if B else ""
    out.append(f'<p class="op-legal menu-fine">{broker}{e(d["legal"])} <a href="https://www.dos.ny.gov/licensing/fairhousing.html" target="_blank" rel="noopener">NYS Fair Housing Notice</a>. Updated {e(d["updated"])}.</p>')
    out.append(f'''<div class="thanks">
<a class="sig-strong" href="{prefix}">With gratitude,</a><br>
<a href="{prefix}">Axel Fuente Morel | Real Estate</a><br>
<a href="{prefix}deals">Acquisitions, dispositions and collaborations.</a><br>
<a class="sig-strong" href="tel:+19295439554">+1 (929) 543-9554</a>
<div class="social"><a href="https://instagram.com/axelfnt.co" target="_blank" rel="noopener" aria-label="Instagram"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3"/></svg></a><a href="https://www.linkedin.com/in/axel-fuente-morel-374480197" target="_blank" rel="noopener" aria-label="LinkedIn"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h3.5v11H4zM5.75 3.5a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM10 9h3.4v1.6c.5-.9 1.7-1.9 3.5-1.9 3.6 0 4.1 2.3 4.1 5.3V20h-3.5v-5.3c0-1.3 0-2.9-1.8-2.9s-2.2 1.4-2.2 2.8V20H10z"/></svg></a><a href="mailto:{d["inbox"]}" aria-label="Email"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="5" width="19" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3.5 6.5 12 13l8.5-6.5" fill="none" stroke="currentColor" stroke-width="2"/></svg></a></div>
</div>''')
    out.append('</main>\n</div>')
    if open_:
        out.append(f'<div class="op-bar" role="region" aria-label="Quick actions">{a_mail(d, "walk", "Walkthrough", "op-bar-a", "bar-walk")}{a_mail(d, "offer", "Submit offer", "op-bar-a op-bar-b", "bar-offer")}</div>')

    # lightbox data
    lb = [] and [{"src": f'{prefix}assets/opportunities/{d["id"]}/{g["name"]}-{max(w for w in g["widths"] if w <= g["w"])}.jpg', "alt": g["alt"], "cap": g["caption"]} for g in gal]
    if not (blind and hero.get("identifying")):
        pass
    out.append(f'<dialog class="op-lb" aria-label="Photo viewer"><button type="button" class="op-lb-x" aria-label="Close">Close</button>'
               f'<button type="button" class="op-lb-p" aria-label="Previous">←</button><figure><img alt=""><figcaption></figcaption></figure>'
               f'<button type="button" class="op-lb-n" aria-label="Next">→</button></dialog>')
    out.append(f'<script>window.OP={json.dumps({"gallery": lb, "campaign": d["campaign"]})};</script>')
    out.append(f'<script src="{prefix}opportunity.js?v={ver("opportunity.js")}" defer></script>')
    out.append(fix_prefix(tail, prefix))
    return "\n".join(out)


def build_index(ds, icons, header, tail):
    prefix = "/"
    shown = [d for d in ds if PREVIEW or not d["private"]]
    out = [head("Opportunities: Properties for Sale | Axel Fuente Morel",
                "Properties Axel Fuente Morel is offering for sale in New York City, with the facts, the conditions and how to take the next step.",
                False, prefix, icons, canonical="https://www.axelfnt.co/opportunities")]
    out.append(header)
    out.append(sub_nav("Opportunities", prefix))
    out.append('<div id="page">\n<section class="hero">\n  <p class="label"><span class="acc">00</span> <span class="sep" aria-hidden="true"></span> <span data-t="Opportunities">Opportunities</span></p>\n  <h1>Properties<span class="two">I\'m offering.</span></h1>\n</section>\n<main id="content">')
    out.append("<p>Each one comes with the facts, the problems and what it takes to close. Some are shared privately first, with registered buyers and agents.</p>")
    out.append('<h2>Current.</h2>')
    if shown:
        cards = []
        for d in shown:
            label, _ = STATUS[d["status"]]
            blind = not d.get("disclose_address", False)
            name = d["blind_area_line"] if blind else f'{d["address"]} · {d["area_line"]}'
            priv = ' <span class="tag">Private</span>' if d["private"] else ""
            cards.append(f'<tr><td>{d["campaign"]}</td><td><a href="/opportunities/{d["id"]}">{e(d["title"])} {e(d["title_two"])}</a><br><span class="op-src">{e(name)} · {e(" · ".join(d["facts_line"]))}</span></td>'
                         f'<td><span class="tag op-status op-status-{d["status"]}">{label}</span>{priv}</td><td class="num">{e(d["price"])}</td></tr>')
        out.append('<table class="deals op-index">' + "".join(cards) + '</table>')
    else:
        out.append(f'<p>Nothing public right now. To hear about private opportunities first, <a href="mailto:dispositions@axelfnt.co?subject={quote("Private opportunities")}&amp;body={quote(PRIVATE_BODY)}">tell me what you\'re looking for</a>.</p>')
    out.append('<p class="op-small">Every property listed here is offered subject to errors, omissions, prior sale or withdrawal. Equal Housing Opportunity.</p>')
    out.append('</main>\n</div>')
    out.append(tail)
    return "\n".join(out)


def main():
    icons, header, tail = shell_parts()
    ds = [json.loads(p.read_text()) for p in sorted(DATA.glob("*.json"))]
    (ROOT / "opportunities").mkdir(exist_ok=True)
    for d in ds:
        page = build_page(d, icons, header, tail)
        # Side guide on property pages: section names only while scrolling, numbers at rest.
        anchor = "    hs.forEach(function(h){ io.observe(h); });\n"
        assert anchor in page
        page = page.replace(anchor, anchor + RAIL_IDLE, 1)
        (ROOT / "opportunities" / f'{d["id"]}.html').write_text(page)
        print("built opportunities/%s.html" % d["id"])
    (ROOT / "opportunities.html").write_text(build_index(ds, icons, header, tail))
    print("built opportunities.html", "(preview: private listed)" if PREVIEW else "")


if __name__ == "__main__":
    main()
