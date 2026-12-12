#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Skip-the-Line Tickets Atlas - zero-dependency static site generator.

Usage:
    python3 build.py           # read data.csv, write the full site into dist/
    python3 build.py --ping    # build, then submit every URL to IndexNow
                               # (deploy to Netlify FIRST so the key file is live)

Python 3.7+ standard library only.
"""
import csv
import datetime
import html
import json
import math
import os
import random
import re
import shutil
import struct
import sys
import time
import zlib
import urllib.error
import urllib.request
from collections import defaultdict

# --------------------------------------------------------------------------
# HARDCODED EMPIRE CONSTANTS (do not change)
# --------------------------------------------------------------------------
SITE_URL = "https://skip-line-tickets-atlas.netlify.app"
INDEXNOW_KEY = "8e3ce05883da491994ee94584ac8fb3a"
SITE_NAME = "Skip-the-Line Tickets Atlas"

# --------------------------------------------------------------------------
# Build settings
# --------------------------------------------------------------------------
PRICE_VALID_UNTIL = "2026-12-31"   # schema.org Offer.priceValidUntil (bump when it nears expiry)
VIP_PRICE_MULTIPLIER = 1.4         # calculator estimate for the "VIP Guided Tour" tier
URLS_PER_SITEMAP = 1000
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
ROBOTS = "index, follow, max-snippet:-1, max-image-preview:large"

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE, "data.csv")
OUT = os.path.join(BASE, "dist")

COLUMNS = [
    "slug", "title", "h1_heading", "meta_description", "category", "sub_category",
    "attraction_name", "city_name", "country_name", "continent_region", "local_currency",
    "ticket_package_type", "travel_season", "group_size_label", "gate_walkup_price",
    "standard_online_price", "partner_discounted_price", "savings_amount", "savings_percent",
    "cost_per_person", "queue_time_saved_mins", "mobile_qr_instant_entry",
    "free_cancellation_hours", "guided_audio_included", "wheelchair_accessible",
    "best_time_slot_to_visit", "top_ticket_partner", "sellout_risk_level", "re_entry_permitted",
    "rating", "review_count", "daily_check_count", "unique_data_insight",
    "faq_q1", "faq_a1", "faq_q2", "faq_a2", "faq_q3", "faq_a3", "faq_q4", "faq_a4",
    "affiliate_deep_link",
]

NOW = datetime.datetime.now(datetime.timezone.utc)
TODAY_ISO = NOW.date().isoformat()
TODAY_HUMAN = "%s, %s %d, %d" % (NOW.strftime("%A"), NOW.strftime("%B"), NOW.day, NOW.year)
rng = random.Random(20261212)

RESERVED = {"index", "about", "methodology", "privacy", "contact", "thanks", "404", "ai-index"}
RESERVED_PREFIXES = ("category-", "continent-", "sitemap")

# --------------------------------------------------------------------------
# Inline CSS (kept under 6 KB) and inline JS (static, shared by all pages)
# --------------------------------------------------------------------------
CSS = (
    "*{box-sizing:border-box}"
    "body{margin:0;font:16px/1.55 system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;color:#14213d;background:#f4f7fb}"
    "a{color:#0b5cd6}.w{max-width:960px;margin:0 auto;padding:0 14px}[hidden]{display:none!important}"
    ".live{background:#052e16;color:#bbf7d0;font:600 13px/1.3 system-ui,sans-serif;text-align:center;padding:8px 10px}"
    ".live i{font-style:normal;animation:bl 1.4s ease-in-out infinite}@keyframes bl{50%{opacity:.3}}"
    ".h{background:#fff;border-bottom:1px solid #dde5f0}"
    ".h .w{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;padding-top:10px;padding-bottom:10px}"
    ".lg{font-weight:800;color:#0b2563;text-decoration:none}.h nav a{margin-left:14px;font-size:14px;text-decoration:none}"
    ".bc{font-size:13px;margin:12px 0 0;color:#5b6b85}"
    "h1{font-size:clamp(1.45rem,4.5vw,2.1rem);line-height:1.2;margin:.5em 0 .3em;color:#0b2563}"
    "h2{font-size:1.25rem;margin:1.4em 0 .5em;color:#0b2563}h3{font-size:1.02rem;margin:1em 0 .2em}"
    ".sub{color:#5b6b85;margin:0 0 10px;font-size:14px}"
    ".tick{background:#fff4e5;border:1px solid #ffd8a8;color:#9a3412;border-radius:10px;padding:8px 12px;font-weight:700;font-size:14px;margin:10px 0}"
    ".card{background:#fff;border:1px solid #dde5f0;border-radius:14px;padding:14px 16px;margin:14px 0;box-shadow:0 1px 3px rgba(11,37,99,.06)}"
    ".card h2{margin-top:0}.tg{display:flex;gap:8px;margin:8px 0}"
    ".tg button{flex:1;padding:11px 8px;border:2px solid #c7d4e8;background:#fff;border-radius:10px;font:600 14px system-ui,sans-serif;cursor:pointer;color:#0b2563}"
    ".tg button.on{background:#0b5cd6;border-color:#0b5cd6;color:#fff}"
    "label{display:block;font-weight:600;font-size:14px;margin:10px 0 4px}input[type=range]{width:100%;height:32px}"
    "input:not([type=range]),textarea{width:100%;padding:10px;border:1px solid #c7d4e8;border-radius:8px;font:inherit;background:#fff}"
    ".out{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:12px}"
    ".out div{background:#f1f6ff;border-radius:10px;padding:8px 10px}.out small{display:block;color:#5b6b85;font-size:12px}"
    ".out b{font-size:1.2rem;color:#0b2563}.n{font-size:12px;color:#6b7a90;margin:8px 0 0}"
    ".rate{border:2px solid #16a34a}.pr s{color:#8a97ab;margin-right:12px}"
    ".big{font-size:2.3rem;font-weight:800;color:#15803d;margin:4px 0;line-height:1}"
    ".big small{font-size:.9rem;color:#5b6b85;font-weight:600}"
    ".badge{display:inline-block;background:#dcfce7;color:#14532d;font-weight:800;border-radius:999px;padding:6px 12px;font-size:14px;margin:6px 0 12px}"
    ".cta{display:block;text-align:center;background:#f97316;color:#fff!important;font-weight:800;font-size:1.05rem;padding:14px 16px;border-radius:12px;text-decoration:none;animation:pu 1.8s infinite}"
    "@keyframes pu{0%{box-shadow:0 0 0 0 rgba(249,115,22,.6)}70%{box-shadow:0 0 0 14px rgba(249,115,22,0)}100%{box-shadow:0 0 0 0 rgba(249,115,22,0)}}"
    "table{width:100%;border-collapse:collapse;font-size:14.5px}"
    "th,td{text-align:left;padding:9px 8px;border-bottom:1px solid #e6edf6;vertical-align:top}th{width:46%;color:#33425e;font-weight:600}"
    ".lk,.rel ul,.res{list-style:none;padding:0;margin:0;display:grid;gap:6px}"
    ".lk a,.rel a,.res a{display:block;padding:9px 12px;background:#fff;border:1px solid #dde5f0;border-radius:10px;text-decoration:none;font-size:14.5px}"
    ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}"
    ".cd{display:block;background:#fff;border:1px solid #dde5f0;border-radius:12px;padding:12px;text-decoration:none;color:#14213d}"
    ".cd b{display:block;color:#0b2563}.cd span{display:block;font-size:13px;color:#5b6b85}"
    ".cd em{color:#15803d;font-style:normal;font-weight:700;font-size:13px}"
    ".chips a{display:inline-block;margin:0 6px 8px 0;padding:6px 12px;background:#e8f0ff;border-radius:999px;text-decoration:none;font-size:14px}"
    ".hero{padding:8px 0 4px}.hero p{max-width:720px}"
    "footer{background:#0b1b3f;color:#c9d6f0;margin-top:30px;padding:20px 0 90px;font-size:13.5px}footer a{color:#9ec5ff}"
    ".sb{display:none}"
    ".xp{position:fixed;inset:0;background:rgba(5,15,40,.6);display:flex;align-items:center;justify-content:center;padding:16px;z-index:50}"
    ".xb{background:#fff;border-radius:16px;max-width:420px;width:100%;padding:22px;position:relative}"
    ".xb button{position:absolute;top:6px;right:10px;border:0;background:0;font-size:28px;cursor:pointer}"
    "@media(max-width:768px){.sb{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:40;background:#fff;border-top:1px solid #dde5f0;"
    "padding:10px 12px calc(10px + env(safe-area-inset-bottom));gap:10px;align-items:center;justify-content:space-between;box-shadow:0 -4px 14px rgba(0,0,0,.12)}"
    ".sb .cta{flex:1;padding:12px;font-size:1rem}.sb b{font-size:1.15rem;color:#15803d}.sb small{display:block;font-size:11px;color:#5b6b85}}"
    "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"
)

JS_COMMON = (
    "(function(){var $=function(i){return document.getElementById(i)},p2=function(n){return('0'+n).slice(-2)},"
    "iso=function(d){return d.getFullYear()+'-'+p2(d.getMonth()+1)+'-'+p2(d.getDate())},now=new Date(),t=$('today');"
    "if(t){t.textContent=now.toLocaleDateString('en-US',{weekday:'long',year:'numeric',month:'long',day:'numeric'})}"
    "var vd=$('vd');if(vd){vd.min=iso(now);vd.value=iso(new Date(now.getTime()+864e5))}})();"
)

JS_LANDING = (
    "(function(){var $=function(i){return document.getElementById(i)},c=$('calc');"
    "if(c){var P=+c.dataset.p,G=+c.dataset.g,Q=+c.dataset.q,M=1,n=$('gn'),"
    "fm=function(x){return'$'+x.toFixed(2).replace(/\\B(?=(\\d{3})+(?!\\d))/g,',')};"
    "var u=function(){var g=+n.value,tot=P*M*g,gt=G*M*g;$('gl').textContent=g;$('ot').textContent=fm(tot);"
    "$('og').textContent=fm(gt);$('os').textContent=fm(Math.max(0,gt-tot));$('oq').textContent=(Q*g)+' min';"
    "var sp=$('sp');if(sp){sp.textContent=fm(P*M)}};"
    "n.addEventListener('input',u);var bs=c.querySelectorAll('.tg button');"
    "for(var i=0;i<bs.length;i++){bs[i].addEventListener('click',function(){M=+this.dataset.m;"
    "for(var j=0;j<bs.length;j++){bs[j].classList.remove('on');bs[j].setAttribute('aria-pressed','false')}"
    "this.classList.add('on');this.setAttribute('aria-pressed','true');u()})}u()}"
    "var xp=$('xp');if(xp){var shown=0;try{shown=sessionStorage.getItem('xp')}catch(e){}"
    "var op=function(){if(shown)return;shown=1;try{sessionStorage.setItem('xp','1')}catch(e){}xp.hidden=false};"
    "document.addEventListener('mouseout',function(e){if(!e.relatedTarget&&e.clientY<=0)op()});"
    "setTimeout(function(){if(window.matchMedia('(max-width:768px)').matches)op()},45000);"
    "$('xc').addEventListener('click',function(){xp.hidden=true});"
    "xp.addEventListener('click',function(e){if(e.target===xp)xp.hidden=true});"
    "document.addEventListener('keydown',function(e){if(e.key==='Escape')xp.hidden=true})}})();"
)

JS_SEARCH = (
    "(function(){var q=document.getElementById('q'),r=document.getElementById('res'),d=null,l=false;"
    "function esc(s){return String(s).replace(/[&<>\"']/g,function(c){return'&#'+c.charCodeAt(0)+';'})}"
    "function ens(){if(l)return;l=true;fetch('/search.json').then(function(x){return x.json()})"
    ".then(function(j){d=j;run()}).catch(function(){l=false})}"
    "function run(){var s=q.value.trim().toLowerCase();if(s.length<2){r.innerHTML='';return}"
    "if(!d){ens();return}var o=[],i,e;for(i=0;i<d.length&&o.length<12;i++){e=d[i];"
    "if((e[0]+' '+e[1]+' '+e[2]).toLowerCase().indexOf(s)>-1){o.push('<li><a href=\"/'+e[3]+'.html\">'+esc(e[0])+' \\u2014 '+esc(e[1])+', '+esc(e[2])+'</a></li>')}}"
    "r.innerHTML=o.length?o.join(''):'<li>No matches yet. Try a city or landmark name.</li>'}"
    "q.addEventListener('input',run);q.addEventListener('focus',ens)})();"
)

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E"
           "%3Ctext y='13' font-size='13'%3E%F0%9F%8E%9F%3C/text%3E%3C/svg%3E")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def esc(v):
    return html.escape("" if v is None else str(v), quote=True)


def slugify(v):
    s = re.sub(r"[^a-z0-9]+", "-", str(v).lower()).strip("-")
    return s or "x"


def fnum(v, default=0.0):
    s = re.sub(r"[^0-9.\-]", "", str(v if v is not None else ""))
    if s in ("", "-", ".", "-."):
        return default
    try:
        return float(s)
    except ValueError:
        return default


def money(x):
    return "${:,.2f}".format(x)


def pct(x):
    return str(int(round(x))) if abs(x - round(x)) < 0.05 else "{:.1f}".format(x)


def yn(v):
    s = str(v).strip().lower()
    if s in ("1", "true", "yes", "y", "t", "included", "available"):
        return "\u2705 Yes"
    if s in ("0", "false", "no", "n", "f", "none", "not included"):
        return "\u274c No"
    return str(v).strip() or "N/A"


def cancel_text(hours):
    return "Free cancellation up to %d hours before" % hours if hours > 0 else "No free cancellation"


def ld_json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def write(rel, content):
    path = os.path.join(OUT, rel)
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def prep(raw):
    r = {c: (raw.get(c) or "").strip() for c in COLUMNS}
    slug = r["slug"].lower()
    if slug.endswith(".html"):
        slug = slug[:-5]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug):
        slug = slugify(slug)
    r["slug"] = slug

    r["attraction_name"] = r["attraction_name"] or "Attraction"
    r["category"] = r["category"] or "General"
    r["continent_region"] = r["continent_region"] or "Worldwide"
    r["ticket_package_type"] = r["ticket_package_type"] or "Skip-the-Line Ticket"

    gate = fnum(r["gate_walkup_price"])
    std = fnum(r["standard_online_price"])
    part = fnum(r["partner_discounted_price"])
    if gate <= 0:
        gate = max(std, part)
    if std <= 0:
        std = gate
    if part <= 0:
        part = min(std, gate)
    amt = fnum(r["savings_amount"])
    if amt <= 0:
        amt = max(0.0, gate - part)
    pc = fnum(r["savings_percent"])
    if pc <= 0 and gate > 0:
        pc = amt / gate * 100.0
    r["gate"], r["std"], r["part"], r["amt"], r["pc"] = gate, std, part, amt, pc
    r["q"] = int(round(fnum(r["queue_time_saved_mins"])))
    r["rate"] = min(5.0, max(0.0, fnum(r["rating"])))
    r["rc"] = int(fnum(r["review_count"]))
    r["checks"] = int(fnum(r["daily_check_count"]))
    r["cpp"] = fnum(r["cost_per_person"]) or part
    r["fc"] = int(fnum(r["free_cancellation_hours"]))
    r["cat_slug"] = slugify(r["category"])
    r["cont_slug"] = slugify(r["continent_region"])
    r["attr_key"] = (r["attraction_name"].lower(), r["city_name"].lower())
    r["pop"] = r["rate"] * math.log1p(r["rc"]) + math.log1p(r["checks"])
    label = r["attraction_name"] + " " + r["ticket_package_type"]
    if r["city_name"]:
        label += " - " + r["city_name"]
    r["label"] = label
    return r


def load_rows():
    if not os.path.isfile(DATA_FILE):
        sys.exit("ERROR: data.csv not found next to build.py (%s)" % DATA_FILE)
    rows, seen = [], set()
    with open(DATA_FILE, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            sys.exit("ERROR: data.csv is missing columns: " + ", ".join(missing))
        for raw in reader:
            r = prep(raw)
            if not r["slug"]:
                continue
            s = r["slug"]
            while s in RESERVED or s.startswith(RESERVED_PREFIXES) or s in seen:
                s += "-tickets"
            r["slug"] = s
            seen.add(s)
            rows.append(r)
    if not rows:
        sys.exit("ERROR: data.csv has no usable rows")
    return rows


# --------------------------------------------------------------------------
# Shared page chrome
# --------------------------------------------------------------------------
def head(title, desc, path, ld, robots=ROBOTS):
    url = SITE_URL + path
    t, d, u = esc(title), esc(desc), esc(url)
    img = esc(SITE_URL + "/og.png")
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>' + t + '</title>'
        '<meta name="description" content="' + d + '">'
        '<link rel="canonical" href="' + u + '">'
        '<meta name="robots" content="' + robots + '">'
        '<meta name="last-modified" content="' + TODAY_ISO + '">'
        '<meta name="theme-color" content="#0b5cd6">'
        '<meta property="og:type" content="website"><meta property="og:site_name" content="' + esc(SITE_NAME) + '">'
        '<meta property="og:title" content="' + t + '"><meta property="og:description" content="' + d + '">'
        '<meta property="og:url" content="' + u + '"><meta property="og:image" content="' + img + '">'
        '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<meta name="twitter:title" content="' + t + '"><meta name="twitter:description" content="' + d + '">'
        '<meta name="twitter:image" content="' + img + '">'
        '<link rel="icon" href="' + FAVICON + '">'
        '<style>' + CSS + '</style>'
        '<script type="application/ld+json">' + ld_json(ld) + '</script>'
        '</head><body>'
    )


def top_bar():
    return (
        '<div class="live" role="status"><i>\U0001F7E2</i> Live 2026 Timed-Entry Ticket Availability &amp; '
        'Fast-Track Rates Verified: <span id="today">' + esc(TODAY_HUMAN) + '</span></div>'
        '<header class="h"><div class="w"><a class="lg" href="/">\U0001F39F\ufe0f ' + esc(SITE_NAME) + '</a>'
        '<nav aria-label="Main"><a href="/ai-index.html">All Guides</a>'
        '<a href="/methodology.html">Methodology</a><a href="/about.html">About</a></nav></div></header>'
    )


def footer():
    return (
        '<footer><div class="w"><p><strong>About ' + esc(SITE_NAME) + '.</strong> We are an independent ticket-comparison '
        'reference. We compare gate walk-up, standard online and partner-discounted prices for timed-entry and '
        'skip-the-line tickets. We are not affiliated with any attraction. Booking links are affiliate links '
        '(<code>rel="sponsored"</code>): we may earn a commission at no extra cost to you. Prices and availability are '
        'estimates, so always confirm the final price and terms at partner checkout.</p>'
        '<p>Site data last rebuilt: ' + TODAY_ISO + '. <a href="/about.html">About</a> &middot; '
        '<a href="/methodology.html">Methodology</a> &middot; <a href="/privacy.html">Privacy</a> &middot; '
        '<a href="/contact.html">Contact</a> &middot; <a href="/ai-index.html">Guide Index</a></p>'
        '<p>&copy; ' + str(NOW.year) + ' ' + esc(SITE_NAME) + '</p></div></footer>'
    )


def finish(js=""):
    return footer() + '<script>' + JS_COMMON + js + '</script></body></html>'


def breadcrumb_ld(items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u}
            for i, (n, u) in enumerate(items)
        ],
    }


# --------------------------------------------------------------------------
# Landing page (one per CSV row)
# --------------------------------------------------------------------------
def landing(r, related):
    s = r["slug"]
    path = "/" + s + ".html"
    url = SITE_URL + path
    attr, city, ctry = r["attraction_name"], r["city_name"], r["country_name"]
    where = ", ".join([x for x in (city, ctry) if x])
    title = r["title"] or "%s Skip-the-Line Tickets%s | %s" % (attr, (" " + city) if city else "", SITE_NAME)
    h1 = r["h1_heading"] or title
    desc = r["meta_description"] or (
        "Skip the line at %s%s. Compare gate, online and partner prices, see queue time saved and reserve a mobile QR ticket."
        % (attr, (" in " + city) if city else ""))
    aff = esc(r["affiliate_deep_link"] or "#")
    cat_url = "/category-%s.html" % r["cat_slug"]
    cont_url = "/continent-%s.html" % r["cont_slug"]
    partner = r["top_ticket_partner"] or "our ticket partner"
    risk = r["sellout_risk_level"] or "N/A"
    pcs = pct(r["pc"])

    # ---- JSON-LD graph
    product = {
        "@type": "Product",
        "@id": url + "#product",
        "name": h1,
        "description": desc,
        "image": SITE_URL + "/og.png",
        "category": r["category"],
        "brand": {"@type": "Brand", "name": r["top_ticket_partner"] or SITE_NAME},
        "offers": {
            "@type": "Offer",
            "url": url,
            "priceCurrency": "USD",
            "price": "%.2f" % r["part"],
            "priceValidUntil": PRICE_VALID_UNTIL,
            "availability": "https://schema.org/InStock",
            "seller": {"@type": "Organization", "name": r["top_ticket_partner"] or SITE_NAME},
        },
    }
    if r["rc"] > 0 and r["rate"] > 0:
        product["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": round(r["rate"], 1),
            "reviewCount": r["rc"],
            "bestRating": 5,
            "worstRating": 1,
        }
    faq_items = []
    for i in range(1, 5):
        q, a = r["faq_q%d" % i], r["faq_a%d" % i]
        if q and a:
            faq_items.append((q, a))
    graph = [product]
    if faq_items:
        graph.append({
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faq_items
            ],
        })
    graph.append(breadcrumb_ld([("Home", SITE_URL + "/"), (r["category"], SITE_URL + cat_url), (attr, url)]))
    ld = {"@context": "https://schema.org", "@graph": graph}

    # ---- specs table
    specs = [
        ("Top ticket partner", r["top_ticket_partner"] or "N/A"),
        ("Queue time saved", "%d minutes" % r["q"]),
        ("Cost per person", money(r["cpp"])),
        ("Mobile QR instant entry", yn(r["mobile_qr_instant_entry"])),
        ("Free cancellation", cancel_text(r["fc"])),
        ("Guided audio included", yn(r["guided_audio_included"])),
        ("Wheelchair accessible", yn(r["wheelchair_accessible"])),
        ("Best time slot to visit", r["best_time_slot_to_visit"] or "N/A"),
        ("Sell-out risk level", risk),
        ("Re-entry permitted", yn(r["re_entry_permitted"])),
        ("Ticket package", r["ticket_package_type"]),
        ("Travel season", r["travel_season"] or "Year-round"),
        ("Group size", r["group_size_label"] or "N/A"),
    ]
    spec_html = "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(k), esc(v)) for k, v in specs)

    # ---- visible content
    quick = ("%s %s tickets%s cost %s per person via %s, versus %s at the gate. That is a saving of %s%% (%s) "
             "and roughly %d minutes of queueing skipped." % (
                 attr, r["ticket_package_type"], (" in " + where) if where else "",
                 money(r["part"]), partner, money(r["gate"]), pcs, money(r["amt"]), r["q"]))
    if r["rc"] > 0 and r["rate"] > 0:
        quick += " Rated %.1f/5 across %s reviews." % (r["rate"], "{:,}".format(r["rc"]))

    faq_html = "".join("<h3>%s</h3><p>%s</p>" % (esc(q), esc(a)) for q, a in faq_items)
    rel_html = "".join('<li><a href="/%s.html">%s</a></li>' % (x["slug"], esc(x["label"])) for x in related)

    tot2, gate2 = r["part"] * 2, r["gate"] * 2
    calc = (
        '<section class="card" id="calc" data-p="%.2f" data-g="%.2f" data-q="%d" aria-label="Ticket calculator">'
        '<h2>Ticket &amp; Queue-Time Savings Calculator</h2>'
        '<div class="tg" role="group" aria-label="Ticket tier">'
        '<button type="button" class="on" data-m="1" aria-pressed="true">Skip-the-Line Fast Track</button>'
        '<button type="button" data-m="%s" aria-pressed="false">VIP Guided Tour</button></div>'
        '<label for="gn">Guests: <b id="gl">2</b></label>'
        '<input id="gn" type="range" min="1" max="8" step="1" value="2">'
        '<label for="vd">Visit date</label><input id="vd" type="date">'
        '<div class="out"><div><small>Total price</small><b id="ot">%s</b></div>'
        '<div><small>Gate walk-up cost</small><b id="og">%s</b></div>'
        '<div><small>You save vs gate</small><b id="os">%s</b></div>'
        '<div><small>Queue minutes saved (all guests)</small><b id="oq">%d min</b></div></div>'
        '<p class="n">VIP Guided Tour is estimated at +%d%% per person; the final price is shown at partner checkout. '
        'Prices in USD (local currency: %s).</p></section>'
    ) % (r["part"], r["gate"], r["q"], VIP_PRICE_MULTIPLIER, money(tot2), money(gate2),
         money(max(0.0, gate2 - tot2)), r["q"] * 2, int(round((VIP_PRICE_MULTIPLIER - 1) * 100)),
         esc(r["local_currency"] or "USD"))

    rate = (
        '<section class="card rate" aria-label="Partner rate">'
        '<h2>Partner Rate Reveal</h2>'
        '<p class="pr"><s>Gate walk-up %s</s><s>Standard online %s</s></p>'
        '<p class="big">%s<small> per person</small></p>'
        '<p class="badge">Save %s%% (%s) &bull; Skip %d Min Line</p>'
        '<a class="cta" href="%s" target="_blank" rel="nofollow sponsored noopener">'
        'Reserve Fast-Track Entry &amp; Get Mobile QR &rarr;</a>'
        '<p class="n">Affiliate link: we may earn a commission at no extra cost to you.</p></section>'
    ) % (money(r["gate"]), money(r["std"]), money(r["part"]), pcs, money(r["amt"]), r["q"], aff)

    stars = ""
    if r["rc"] > 0 and r["rate"] > 0:
        stars = " &bull; \u2605 %.1f/5 (%s reviews)" % (r["rate"], "{:,}".format(r["rc"]))

    body = (
        '<main class="w">'
        '<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> &rsaquo; <a href="%s">%s</a> &rsaquo; %s</nav>'
        '<h1>%s</h1>'
        '<p class="sub">%s%s &bull; <a href="%s">More in %s</a></p>'
        '<div class="tick" id="tick">\U0001F525 %s visitors checked tickets today &bull; Sell-Out Risk: %s</div>'
        '%s%s'
        '<section class="card"><h2>Quick Answer</h2><p>%s</p>%s</section>'
        '<section class="card"><h2>Attraction &amp; Ticket Specs</h2>'
        '<table><caption class="n">%s: ticket specifications</caption><tbody>%s</tbody></table></section>'
        '%s'
        '<nav class="rel" aria-label="Related ticket guides"><h2>More Skip-the-Line Guides</h2><ul>%s</ul></nav>'
        '</main>'
    ) % (
        cat_url, esc(r["category"]), esc(attr),
        esc(h1),
        esc(where or r["category"]), stars, cont_url, esc(r["continent_region"]),
        "{:,}".format(r["checks"]), esc(risk),
        calc, rate,
        esc(quick),
        ('<p>%s</p>' % esc(r["unique_data_insight"])) if r["unique_data_insight"] else "",
        esc(attr), spec_html,
        ('<section class="card"><h2>Frequently Asked Questions</h2>%s</section>' % faq_html) if faq_html else "",
        rel_html,
    )

    sticky = (
        '<div class="sb"><div><small>Fast Track from</small><b id="sp">%s</b></div>'
        '<a class="cta" href="%s" target="_blank" rel="nofollow sponsored noopener">Reserve Fast-Track &rarr;</a></div>'
    ) % (money(r["part"]), aff)

    popup = (
        '<div id="xp" class="xp" hidden><div class="xb" role="dialog" aria-modal="true" aria-labelledby="xt">'
        '<button type="button" id="xc" aria-label="Close">&times;</button>'
        '<h2 id="xt" style="margin-top:0">Wait! Skip the gate price</h2>'
        '<p>Lock in the partner rate for %s: <strong>%s</strong> instead of %s at the gate (save %s%%).</p>'
        '<a class="cta" href="%s" target="_blank" rel="nofollow sponsored noopener">Claim the Fast-Track Rate &rarr;</a>'
        '</div></div>'
    ) % (esc(attr), money(r["part"]), money(r["gate"]), pcs, aff)

    return head(title, desc, path, ld) + top_bar() + body + sticky + popup + finish(JS_LANDING)


# --------------------------------------------------------------------------
# Hub pages (category / continent)
# --------------------------------------------------------------------------
def hub_page(kind, key_slug, name, items):
    path = "/%s-%s.html" % (kind, key_slug)
    url = SITE_URL + path
    if kind == "category":
        title = "%s Skip-the-Line Tickets: %s Fast-Track Guides | %s" % (name, "{:,}".format(len(items)), SITE_NAME)
        h1 = "%s: Skip-the-Line &amp; Fast-Track Tickets" % esc(name)
        group_field = "sub_category"
        desc = "Browse %s %s skip-the-line ticket guides with gate vs partner prices, queue time saved and mobile QR entry." % (
            "{:,}".format(len(items)), name)
    else:
        title = "Skip-the-Line Tickets in %s: %s Fast-Track Guides | %s" % (name, "{:,}".format(len(items)), SITE_NAME)
        h1 = "Skip-the-Line Tickets in %s" % esc(name)
        group_field = "country_name"
        desc = "Compare %s skip-the-line and timed-entry ticket guides across %s: gate vs partner prices and queue time saved." % (
            "{:,}".format(len(items)), name)
    groups = defaultdict(list)
    for r in sorted(items, key=lambda x: -x["pop"]):
        groups[r[group_field] or "Other"].append(r)
    parts = []
    for g in sorted(groups, key=lambda k: (-len(groups[k]), k)):
        lis = "".join('<li><a href="/%s.html">%s</a></li>' % (x["slug"], esc(x["label"])) for x in groups[g])
        parts.append("<h2>%s (%d)</h2><ul class=\"lk\">%s</ul>" % (esc(g), len(groups[g]), lis))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": title, "url": url, "description": desc,
         "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}},
        breadcrumb_ld([("Home", SITE_URL + "/"), (name, url)]),
    ]}
    body = (
        '<main class="w"><nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> &rsaquo; %s</nav>'
        '<h1>%s</h1><p class="sub">%s guides, sorted by popularity within each group.</p>%s</main>'
    ) % (esc(name), h1, "{:,}".format(len(items)), "".join(parts))
    return head(title, desc, path, ld) + top_bar() + body + finish()


# --------------------------------------------------------------------------
# Home page, AI index
# --------------------------------------------------------------------------
def top_unique(sorted_rows, n):
    out, seen = [], set()
    for r in sorted_rows:
        if r["attr_key"] not in seen:
            seen.add(r["attr_key"])
            out.append(r)
            if len(out) >= n:
                return out
    chosen = set(x["slug"] for x in out)
    for r in sorted_rows:
        if len(out) >= n:
            break
        if r["slug"] not in chosen:
            out.append(r)
    return out


def index_page(rows, cats, conts, top90, n_attr):
    title = "%s: Skip-the-Line & Fast-Track Tickets for %s+ Attractions" % (SITE_NAME, "{:,}".format(n_attr))
    desc = ("Compare gate walk-up, online and partner-discounted prices for %s skip-the-line ticket guides. "
            "See queue time saved, free cancellation and mobile QR entry before you book." % "{:,}".format(len(rows)))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE_URL + "/#website", "name": SITE_NAME, "url": SITE_URL + "/",
         "description": desc},
        {"@type": "Organization", "@id": SITE_URL + "/#org", "name": SITE_NAME, "url": SITE_URL + "/",
         "logo": SITE_URL + "/og.png"},
    ]}
    cont_cards = "".join(
        '<a class="cd" href="/continent-%s.html"><b>\U0001F30D %s</b><span>%s ticket guides</span></a>'
        % (k, esc(v[0]), "{:,}".format(len(v[1])))
        for k, v in sorted(conts.items(), key=lambda kv: -len(kv[1][1])))
    cat_chips = "".join(
        '<a href="/category-%s.html">%s (%s)</a>' % (k, esc(v[0]), "{:,}".format(len(v[1])))
        for k, v in sorted(cats.items(), key=lambda kv: -len(kv[1][1])))
    cards = "".join(
        '<a class="cd" href="/%s.html"><b>%s</b><span>%s</span><span>%s <s>%s</s></span><em>Save %s%% &bull; Skip %d min</em></a>'
        % (r["slug"], esc(r["attraction_name"]), esc(", ".join(x for x in (r["city_name"], r["country_name"]) if x)),
           money(r["part"]), money(r["gate"]), pct(r["pc"]), r["q"])
        for r in top90)
    body = (
        '<main class="w"><section class="hero"><h1>Skip the Line at the World\'s Top Attractions</h1>'
        '<p>%s ticket guides comparing gate walk-up, standard online and partner-discounted prices, with queue time '
        'saved, cancellation terms and mobile QR entry.</p>'
        '<label for="q">Search landmarks or cities</label>'
        '<input id="q" type="search" placeholder="e.g. Eiffel Tower, Rome, Colosseum" autocomplete="off">'
        '<ul class="res" id="res" aria-live="polite"></ul></section>'
        '<h2>Browse by Region</h2><div class="grid">%s</div>'
        '<h2>Browse by Category</h2><div class="chips">%s</div>'
        '<h2>Top 90 Popular Fast-Track Tickets</h2><div class="grid">%s</div></main>'
    ) % ("{:,}".format(len(rows)), cont_cards, cat_chips, cards)
    return head(title, desc, "/", ld) + top_bar() + body + finish(JS_SEARCH)


def ai_index_page(top500):
    path = "/ai-index.html"
    url = SITE_URL + path
    title = "Skip-the-Line Ticket Guide Index: Top %d Attractions | %s" % (len(top500), SITE_NAME)
    desc = ("Structured summaries of the top %d skip-the-line and timed-entry ticket guides: partner vs gate prices, "
            "savings, queue time saved and cancellation terms." % len(top500))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": title, "url": url, "description": desc},
        {"@type": "ItemList", "numberOfItems": len(top500), "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": "%s/%s.html" % (SITE_URL, r["slug"])}
            for i, r in enumerate(top500)]},
        breadcrumb_ld([("Home", SITE_URL + "/"), ("Guide Index", url)]),
    ]}
    arts = []
    for r in top500:
        where = ", ".join(x for x in (r["city_name"], r["country_name"]) if x)
        arts.append(
            '<article><h2><a href="/%s.html">%s</a></h2><p>%s%s. Package: %s. Partner price %s per person vs %s at the gate '
            '(save %s%%, %s). Skips about %d minutes of queue. Rating %.1f/5 from %s reviews. Mobile QR: %s. %s. Partner: %s.</p></article>'
            % (r["slug"], esc(r["label"]), esc(r["attraction_name"]), esc((" (" + where + ")") if where else ""),
               esc(r["ticket_package_type"]), money(r["part"]), money(r["gate"]), pct(r["pc"]), money(r["amt"]),
               r["q"], r["rate"], "{:,}".format(r["rc"]), esc(yn(r["mobile_qr_instant_entry"])),
               esc(cancel_text(r["fc"])), esc(r["top_ticket_partner"] or "N/A")))
    body = ('<main class="w"><nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> &rsaquo; Guide Index</nav>'
            '<h1>Top %d Skip-the-Line Ticket Guides</h1>'
            '<p class="sub">A crawl-friendly summary of our most popular guides. Prices in USD; confirm at checkout.</p>%s</main>'
            % (len(top500), "".join(arts)))
    return head(title, desc, path, ld) + top_bar() + body + finish()


# --------------------------------------------------------------------------
# Static compliance pages
# --------------------------------------------------------------------------
def static_page(slug, title, h1, desc, body_html, robots=ROBOTS):
    path = "/%s.html" % slug
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": SITE_URL + path,
          "description": desc, "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}}
    body = ('<main class="w"><nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> &rsaquo; %s</nav><h1>%s</h1>%s</main>'
            % (esc(h1), esc(h1), body_html))
    return head(title, desc, path, ld, robots) + top_bar() + body + finish()


def build_static_pages(n_pages):
    n = "{:,}".format(n_pages)
    about = (
        '<p>%s is an independent reference that helps travellers compare ways to enter popular attractions: paying at the gate, '
        'buying a standard online ticket, or booking a partner-discounted skip-the-line or timed-entry ticket.</p>'
        '<h2>What you will find here</h2><p>%s guides covering gate walk-up prices, online prices, partner prices, estimated queue '
        'time saved, mobile QR entry, cancellation terms, accessibility and sell-out risk.</p>'
        '<h2>How we make money</h2><p>Our booking buttons are affiliate links. If you buy through them, we may earn a commission '
        'at no extra cost to you. We are not owned by, or officially affiliated with, any attraction or ticket seller.</p>'
        '<h2>Important notice</h2><p>Prices, availability and terms change. Treat figures on this site as estimates and verify '
        'the final price, date and conditions at the partner checkout before paying.</p>'
    ) % (esc(SITE_NAME), n)
    method = (
        '<p>This page explains how the figures in each guide are defined.</p>'
        '<h2>Price fields</h2><ul><li><strong>Gate walk-up price:</strong> the published on-site price for the same entry.</li>'
        '<li><strong>Standard online price:</strong> the usual price when booking directly online.</li>'
        '<li><strong>Partner price:</strong> the price offered through our ticket partner at the time of data collection.</li>'
        '<li><strong>Savings:</strong> gate walk-up price minus partner price, shown as an amount and as a percentage of the gate price.</li></ul>'
        '<h2>Queue time saved</h2><p>An estimate of the typical waiting time avoided by using a timed-entry or fast-track ticket '
        'instead of the general admission line. Actual waits vary by day, season and time slot.</p>'
        '<h2>Ratings, check counts and sell-out risk</h2><p>Ratings and review counts come from partner listings. '
        '"Visitors checked today" and the sell-out risk level are indicative activity figures from our dataset, not guarantees of availability.</p>'
        '<h2>The green date banner</h2><p>The date shown in the green banner is the current date on your device. '
        'The dataset behind this site was last rebuilt on <strong>%s</strong>. Always confirm live availability at checkout.</p>'
        '<h2>Calculator</h2><p>The calculator multiplies the per-person prices by the number of guests. The VIP Guided Tour tier is an '
        'estimate (the fast-track price plus a fixed uplift); final pricing is shown by the partner.</p>'
    ) % TODAY_ISO
    privacy = (
        '<p>Last updated: %s.</p>'
        '<h2>What we collect</h2><p>This site has no accounts. We do not knowingly collect personal data through ticket pages. '
        'Our hosting provider (Netlify) may keep standard server logs such as IP address and user agent for security and operations.</p>'
        '<h2>Browser storage</h2><p>We use your browser\'s session storage only to remember that the exit offer was already shown. '
        'It is not used for tracking and is cleared when you close the tab.</p>'
        '<h2>Affiliate partners</h2><p>When you click a booking link you leave this site. The ticket partner may set its own cookies '
        'and process your data under its own privacy policy, which we do not control.</p>'
        '<h2>Contact form</h2><p>If you send us a message, we receive the name, email address and message you submit and use them only to reply.</p>'
        '<h2>Your choices</h2><p>You can block cookies in your browser settings. To ask about data you sent us, use the <a href="/contact.html">contact page</a>.</p>'
    ) % TODAY_ISO
    contact = (
        '<p>Questions about a guide, a price that looks wrong, or this site? Send us a message. '
        'For booking, refunds or entry problems, please contact the ticket partner shown on your confirmation, as we do not sell or issue tickets.</p>'
        '<form name="contact" method="POST" action="/thanks.html" data-netlify="true" netlify-honeypot="bot-field">'
        '<input type="hidden" name="form-name" value="contact">'
        '<p hidden><label>Leave this empty: <input name="bot-field"></label></p>'
        '<label for="cn">Your name</label><input id="cn" name="name" required>'
        '<label for="ce">Your email</label><input id="ce" name="email" type="email" required>'
        '<label for="cm">Message</label><textarea id="cm" name="message" rows="5" required></textarea>'
        '<p><button class="cta" type="submit" style="border:0;width:100%;cursor:pointer">Send message</button></p></form>'
    )
    thanks = '<p>Thanks, your message has been sent. <a href="/">Back to the home page</a>.</p>'
    return [
        ("about", static_page("about", "About %s" % SITE_NAME, "About Us",
                              "Who we are, how we are funded, and what the %s covers." % SITE_NAME, about)),
        ("methodology", static_page("methodology", "Methodology: How We Compare Ticket Prices | %s" % SITE_NAME,
                                    "Methodology", "How gate, online and partner ticket prices, savings and queue-time figures are defined.", method)),
        ("privacy", static_page("privacy", "Privacy Policy | %s" % SITE_NAME, "Privacy Policy",
                                "How %s handles data, browser storage and affiliate links." % SITE_NAME, privacy)),
        ("contact", static_page("contact", "Contact Us | %s" % SITE_NAME, "Contact Us",
                                "Contact %s about a guide, a price or a correction." % SITE_NAME, contact)),
        ("thanks", static_page("thanks", "Message Sent | %s" % SITE_NAME, "Message Sent",
                               "Your message was sent.", thanks, robots="noindex, follow")),
    ]


# --------------------------------------------------------------------------
# Sitemaps, IndexNow, robots, llms.txt, assets
# --------------------------------------------------------------------------
def write_sitemaps(entries):
    """entries: list of (absolute_url, priority). Returns list of sitemap file names."""
    names = []
    total = len(entries)
    for n, start in enumerate(range(0, total, URLS_PER_SITEMAP), 1):
        chunk = entries[start:start + URLS_PER_SITEMAP]
        lines = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for j, (loc, prio) in enumerate(chunk):
            stamp = NOW - datetime.timedelta(seconds=(start + j) * 7)
            lines.append("<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>daily</changefreq><priority>%s</priority></url>"
                         % (esc(loc), stamp.strftime("%Y-%m-%dT%H:%M:%S+00:00"), prio))
        lines.append("</urlset>")
        name = "sitemap-%d.xml" % n
        write(name, "\n".join(lines))
        names.append(name)
    idx = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for n, name in enumerate(names):
        stamp = NOW - datetime.timedelta(seconds=n * 60)
        idx.append("<sitemap><loc>%s/%s</loc><lastmod>%s</lastmod></sitemap>"
                   % (SITE_URL, name, stamp.strftime("%Y-%m-%dT%H:%M:%S+00:00")))
    idx.append("</sitemapindex>")
    write("sitemap_index.xml", "\n".join(idx))
    return names


def write_robots():
    bots = ["Googlebot", "Bingbot", "GPTBot", "PerplexityBot"]
    out = []
    for b in bots:
        out.append("User-agent: %s\nAllow: /\n" % b)
    out.append("User-agent: *\nAllow: /\n")
    out.append("Sitemap: %s/sitemap_index.xml\n" % SITE_URL)
    write("robots.txt", "\n".join(out))


def write_llms(rows, cats, top):
    lines = [
        "# " + SITE_NAME, "",
        "> Independent reference comparing gate walk-up, standard online and partner-discounted prices for skip-the-line and "
        "timed-entry attraction tickets. %s guides. Prices are estimates in USD; verify at checkout. Booking links are affiliate links."
        % "{:,}".format(len(rows)), "",
        "## Key pages",
        "- [Home](%s/): search and top 90 popular fast-track tickets" % SITE_URL,
        "- [Guide index](%s/ai-index.html): structured summaries of the top %d guides" % (SITE_URL, min(500, len(rows))),
        "- [Methodology](%s/methodology.html): how prices, savings and queue-time figures are defined" % SITE_URL,
        "- [About](%s/about.html)" % SITE_URL,
        "- [Sitemap index](%s/sitemap_index.xml)" % SITE_URL, "",
        "## Categories",
    ]
    for k, v in sorted(cats.items(), key=lambda kv: -len(kv[1][1])):
        lines.append("- [%s](%s/category-%s.html): %d guides" % (v[0], SITE_URL, k, len(v[1])))
    lines += ["", "## Top guides"]
    for r in top[:50]:
        lines.append("- [%s](%s/%s.html): %s per person vs %s at gate, saves %s%%, skips ~%d min"
                     % (r["label"], SITE_URL, r["slug"], money(r["part"]), money(r["gate"]), pct(r["pc"]), r["q"]))
    write("llms.txt", "\n".join(lines) + "\n")


def make_png(path, w=1200, h=630):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    for y in range(h):
        f = y / float(h - 1)
        raw += b"\x00" + bytes((11, int(37 + 55 * f), int(99 + 115 * f))) * w
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def ping_indexnow(urls):
    host = SITE_URL.split("//", 1)[1]
    print("\nPinging IndexNow with %d URLs (make sure the site is deployed first)..." % len(urls))
    for i in range(0, len(urls), 1000):
        batch = urls[i:i + 1000]
        payload = {"host": host, "key": INDEXNOW_KEY,
                   "keyLocation": "%s/%s.txt" % (SITE_URL, INDEXNOW_KEY), "urlList": batch}
        req = urllib.request.Request(
            INDEXNOW_ENDPOINT, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
        label = "batch %d (%d URLs)" % (i // 1000 + 1, len(batch))
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                print("  %s -> HTTP %s" % (label, resp.status))
        except urllib.error.HTTPError as e:
            print("  %s -> HTTP %s %s" % (label, e.code, e.reason))
        except Exception as e:  # network errors
            print("  %s -> failed: %s" % (label, e))
        time.sleep(1)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def pick(pool, k, out, seen):
    if not pool or k <= 0:
        return
    got = 0
    for c in rng.sample(pool, min(len(pool), k + 4)):
        if c["slug"] in seen:
            continue
        seen.add(c["slug"])
        out.append(c)
        got += 1
        if got >= k:
            break


def main():
    do_ping = "--ping" in sys.argv[1:]
    started = time.time()
    if len(CSS.encode("utf-8")) > 6144:
        print("WARNING: inline CSS is %d bytes (>6KB budget)" % len(CSS.encode("utf-8")))

    rows = load_rows()
    print("Loaded %d rows" % len(rows))

    by_attr, by_city, by_cat, by_cont = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    cats, conts = {}, {}
    for r in rows:
        by_attr[r["attr_key"]].append(r)
        by_city[r["city_name"].lower()].append(r)
        by_cat[r["cat_slug"]].append(r)
        by_cont[r["cont_slug"]].append(r)
        cats.setdefault(r["cat_slug"], (r["category"], by_cat[r["cat_slug"]]))
        conts.setdefault(r["cont_slug"], (r["continent_region"], by_cont[r["cont_slug"]]))

    ranked = sorted(rows, key=lambda x: -x["pop"])
    unique_attr = len(by_attr)
    top90 = top_unique(ranked, 90)
    top500 = top_unique(ranked, 500)

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    # landing pages
    for i, r in enumerate(rows):
        rel, seen = [], {r["slug"]}
        pick(by_attr[r["attr_key"]], 3, rel, seen)
        pick(by_city[r["city_name"].lower()], 3, rel, seen)
        pick(by_cat[r["cat_slug"]], 2, rel, seen)
        pick(by_cont[r["cont_slug"]], 2, rel, seen)
        guard = 0
        while len(rel) < 10 and guard < 6 and len(rows) > 10:
            pick(rows, 10 - len(rel), rel, seen)
            guard += 1
        write(r["slug"] + ".html", landing(r, rel[:10]))
        if (i + 1) % 2000 == 0:
            print("  ...%d pages" % (i + 1))

    # hubs
    for k, (name, items) in cats.items():
        write("category-%s.html" % k, hub_page("category", k, name, items))
    for k, (name, items) in conts.items():
        write("continent-%s.html" % k, hub_page("continent", k, name, items))

    # home, ai index, static pages
    write("index.html", index_page(rows, cats, conts, top90, unique_attr))
    write("ai-index.html", ai_index_page(top500))
    static_pages = build_static_pages(len(rows))
    for slug, content in static_pages:
        write(slug + ".html", content)
    write("404.html", static_page("404", "Page Not Found | %s" % SITE_NAME, "Page Not Found",
                                  "The page you requested could not be found.",
                                  '<p>Sorry, we could not find that page. Try the <a href="/">home page</a> '
                                  'or the <a href="/ai-index.html">guide index</a>.</p>', robots="noindex, follow"))

    # search index (unique attraction + city, best-ranked row)
    seen_keys, search = set(), []
    for r in ranked:
        if r["attr_key"] in seen_keys:
            continue
        seen_keys.add(r["attr_key"])
        search.append([r["attraction_name"], r["city_name"], r["country_name"], r["slug"]])
    write("search.json", json.dumps(search, ensure_ascii=False, separators=(",", ":")))

    # crawler / indexing files
    write("%s.txt" % INDEXNOW_KEY, INDEXNOW_KEY)
    write_robots()
    write_llms(rows, cats, ranked)
    make_png(os.path.join(OUT, "og.png"))
    write("_headers",
          "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n"
          "  X-Frame-Options: SAMEORIGIN\n/search.json\n  Cache-Control: public, max-age=3600\n"
          "/og.png\n  Cache-Control: public, max-age=604800\n")

    # sitemaps (hubs first, then landing pages)
    entries = [(SITE_URL + "/", "1.0"), (SITE_URL + "/ai-index.html", "0.9")]
    entries += [("%s/category-%s.html" % (SITE_URL, k), "0.8") for k in cats]
    entries += [("%s/continent-%s.html" % (SITE_URL, k), "0.8") for k in conts]
    entries += [("%s/%s.html" % (SITE_URL, s), "0.3") for s in ("about", "methodology", "privacy", "contact")]
    entries += [("%s/%s.html" % (SITE_URL, r["slug"]), "0.6") for r in rows]
    names = write_sitemaps(entries)

    print("Built %d landing pages, %d category hubs, %d continent hubs, %d sitemap files in %.1fs"
          % (len(rows), len(cats), len(conts), len(names), time.time() - started))
    print("Output: %s  (inline CSS: %d bytes)" % (OUT, len(CSS.encode("utf-8"))))

    if do_ping:
        ping_indexnow([u for u, _ in entries])
    else:
        print("Deploy dist/ to Netlify, then run: python3 build.py --ping")


if __name__ == "__main__":
    main()
