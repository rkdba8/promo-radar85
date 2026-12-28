import os, re, json, io, time
from pathlib import Path
import xml.etree.ElementTree as ET
import requests
from PIL import Image
import pytesseract
from badge_ocr import detect_badges

STORES = ("aldi", "lidl", "delhaize")
PATTERN = re.compile(r"1\s*\+\s*1\s*(?:gratuit\w*|gratis|offert\w*)|1\s*(?:achet[ée]|gekocht)\s*[:=+\-]?\s*1\s*(?:offert|gratis)|2\s*(?:pour le prix d['’]un|voor de prijs van 1)", re.I)
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "PromoRadar personal RSS reader"
STATE = Path("state.json")
def fetch(url):
    r = SESSION.get(url, timeout=30)
    r.raise_for_status()
    return r
def folders(store):
    channel = ET.fromstring(fetch(f"https://folderloep.be/{store}/rss.xml").content).find("channel")
    if channel is None or channel.findtext("link", "").rstrip("/") != f"https://folderloep.be/{store}":
        raise ValueError("Unexpected RSS channel")
    for item in channel.findall("item"):
        media = item.find("{http://search.yahoo.com/mrss/}content")
        if media is not None:
            yield item.findtext("guid") or item.findtext("link"), item.findtext("title"), item.findtext("link"), media.get("url")
def scan(cover):
    if not re.fullmatch(r"https://folderloep\.be/scans/[a-z0-9-]+/1-800\.webp", cover or ""):
        raise ValueError("Unexpected cover URL")
    hits = []
    for page in range(1, 101):
        url = cover.replace("/1-800.webp", f"/{page}-800.webp")
        r = SESSION.get(url, timeout=30, allow_redirects=False)
        if r.status_code == 404 and page > 1:
            return hits
        r.raise_for_status()
        if r.status_code != 200 or not r.headers.get("Content-Type","").startswith("image/"):
            raise ValueError("Unexpected page response")
        with Image.open(io.BytesIO(r.content)) as im:
            text = pytesseract.image_to_string(im.convert("RGB"), lang="fra+nld", config="--psm 11")
            badges = detect_badges(im) if "/aldi-" in cover else []
        if badges:
            for badge in badges:
                hits.append({"page":page, **badge})
            print(f"Page {page}: {len(badges)} spatial badge(s)", flush=True)
            time.sleep(2)
            continue
        text = " ".join(text.split())
        for m in PATTERN.finditer(text):
            hits.append({"page":page,"evidence":text[max(0,m.start()-70):m.end()+70]})
        time.sleep(2)
    raise RuntimeError("Page limit reached; folder incomplete")
def notify(title, link, hits):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat = os.environ["TELEGRAM_CHAT_ID"]
    lines = [title, link, "Mentions 1+1 détectées par OCR (à vérifier)"]
    lines += [f"Page {h['page']}: {h['evidence']}" for h in hits]
    message = "\n\n".join(lines)
    for start in range(0,len(message),3500):
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",json={"chat_id":chat,"text":message[start:start+3500],"disable_web_page_preview":True},timeout=30)
        if r.status_code != 200 or not r.json().get("ok"):
            raise RuntimeError("Telegram delivery failed")
def main():
    state = json.loads(STATE.read_text())
    errors = []
    for store in STORES:
        try:
            for ident,title,link,cover in folders(store):
                print(store, title)
                if os.getenv("SCANS_ALLOWED") != "1" or not ident or ident in state["folders"]:
                    continue
                hits = scan(cover)
                if hits:
                    notify(title,link,hits)
                state["folders"][ident] = {"hits":len(hits)}
                STATE.write_text(json.dumps(state,indent=2)+"\n")
        except Exception as e:
            errors.append(store)
            print(store, type(e).__name__)
    if errors:
        raise SystemExit("Failed sources: "+", ".join(errors))
if __name__ == "__main__":
    main()
