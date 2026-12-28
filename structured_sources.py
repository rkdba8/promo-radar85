import re
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

PATTERN = re.compile(r"(?<!\d)1\s*\+\s*1\s*(?:gratuit\w*|gratis|offert\w*)", re.I)
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "PromoRadar personal promotion reader"

def fetch(url):
    r = SESSION.get(url, timeout=30)
    r.raise_for_status()
    return r

def aldi():
    url = "https://www.aldi.be/fr/offres.html"
    soup = BeautifulSoup(fetch(url).text, "html.parser")
    seen = set()
    for badge in soup.select(".tag__label"):
        if not PATTERN.search(badge.get_text(" ", strip=True)):
            continue
        tile = badge.find_parent(class_="product-tile")
        if tile is None:
            tile = next((p for p in badge.parents if p.name in ("article","a") and p.select_one(".tag__price")), None)
        if tile is None:
            print("Unresolved ALDI tile")
            continue
        text = " ".join(tile.stripped_strings)
        if text in seen: continue
        seen.add(text)
        a = tile if tile.name == "a" else tile.find("a", href=True)
        headings=[]
        for parent in [tile,*list(tile.parents)[:6]]:
            h=parent.find_previous(["h2","h3","h4"])
            if h:
                headings.append(h.get_text(" ",strip=True))
        validity=next((h for h in headings if re.search(r"\d{1,2}/\d{1,2}.*\d{1,2}/\d{1,2}",h)),None)
        app=any("app promo" in h.lower() or "appli aldi" in h.lower() for h in headings)
        yield {"store":"ALDI","text":text,"url":urljoin(url,a["href"]) if a and a.get("href") else url,"validity_label":validity,"app_required":True if app else None}

def inspect_json(value, path="$"):
    if isinstance(value, dict):
        for k,v in value.items():
            yield from inspect_json(v, path+"."+str(k))
    elif isinstance(value,list):
        for i,v in enumerate(value):
            yield from inspect_json(v,path+"["+str(i)+"]")
    elif isinstance(value,str) and PATTERN.search(value):
        yield path,value[:500]

def lidl_probe():
    base="https://folder-fr.lidl.be/fr-folder-28-12-02-01/"
    for path in ("spreads.json","page/2-3/hotspots_data.json","page/4-5/hotspots_data.json"):
        data=fetch(base+path).json()
        print("Lidl",path,"type",type(data).__name__,"keys",list(data)[:25] if isinstance(data,dict) else "list", "size",len(json.dumps(data)))
        print("Schema sample:",json.dumps(data,ensure_ascii=False)[:1500])
        for key,value in inspect_json(data):
            print("Lidl match",key,value)
