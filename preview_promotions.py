import json, os, hashlib, re
import requests
from pathlib import Path
import structured_sources as s
from playwright.sync_api import sync_playwright

def main():
    result={"offers":[],"unresolved":[],"errors":{}}
    try:
        result["offers"].extend(s.aldi())
    except Exception as e:
        result["errors"]["ALDI"]=type(e).__name__
    try:
        base=os.environ.get("LIDL_CATALOGUE_URL","https://folder-fr.lidl.be/fr-folder-28-12-02-01/").rstrip("/")+"/"
        if not re.fullmatch(r"https://folder-fr\.lidl\.be/[a-zA-Z0-9-]+/",base): raise ValueError("Invalid catalogue URL")
        for n,page in enumerate((p for spread in s.fetch(base+"spreads.json").json() for p in spread.get("pages",[])),1):
            t=page.get("text") or ""
            for m in s.PATTERN.finditer(t):
                result["unresolved"].append({"store":"Lidl","page":n,"url":base+"page/"+str(n),"context":t[max(0,m.start()-220):m.end()+220]})
    except Exception as e:
        result["errors"]["Lidl"]=type(e).__name__
    try:
        with sync_playwright() as p:
            b=p.chromium.launch()
            page=b.new_page(locale="fr-BE")
            url="https://www.delhaize.be/fr/Promolandingpage"
            r=page.goto(url,wait_until="domcontentloaded",timeout=45000)
            if r.status>=400: raise RuntimeError("HTTP "+str(r.status))
            page.wait_for_timeout(5000)
            for step in range(8):
                for item in page.get_by_text(s.PATTERN).all():
                    if not item.is_visible(): continue
                    card=item.evaluate("""e=>{for(let a=e;a;a=a.parentElement){let links=[...a.querySelectorAll('a[href]')].filter(x=>x.href.includes('/p/'));if(links.length===1 && a.innerText.length<1500 && a.innerText.length>25)return {text:a.innerText,url:links[0].href};if(links.length>1)break;}return null;}""")
                    if card: result["offers"].append({"store":"Delhaize",**card})
                    else: result["unresolved"].append({"store":"Delhaize","url":url,"context":item.inner_text()})
                page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
                page.wait_for_timeout(1500)
            result["unresolved"].append({"store":"Delhaize","url":url,"context":"Coverage not certified; bounded scroll only"})
            b.close()
    except Exception as e:
        result["errors"]["Delhaize"]=type(e).__name__
    result["offers"]=list({(x["store"],x["url"],x["text"]):x for x in result["offers"]}.values())
    result["unresolved"]=list({json.dumps(x,sort_keys=True,ensure_ascii=False):x for x in result["unresolved"]}.values())
    state_path=Path("preview_state.json")
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    new=[]
    sent_path=Path("sent_state.json")
    sent=json.loads(sent_path.read_text()) if sent_path.exists() else {}
    for offer in result["offers"]:
        key=hashlib.sha256(json.dumps(offer,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if key not in state:
            new.append(offer)
            state[key]=True
    result["new_offers"]=new
    result["telegram_enabled"]=bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))
    if result["telegram_enabled"] and not result["errors"]:
        for offer in result["offers"]:
            key=hashlib.sha256(json.dumps(offer,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            if key in sent: continue
            try:
                r=requests.post("https://api.telegram.org/bot"+os.environ["TELEGRAM_BOT_TOKEN"]+"/sendMessage",json={"chat_id":os.environ["TELEGRAM_CHAT_ID"],"text":offer["store"]+"\\n"+offer["text"]+"\\n"+offer["url"]},timeout=30)
                if r.status_code!=200 or not r.json().get("ok"): raise RuntimeError("Telegram rejected message")
                sent[key]=True
                sent_path.write_text(json.dumps(sent,indent=2))
            except Exception:
                result["errors"]["Telegram"]="Delivery failed"
                break
    if not result["errors"]:
        state_path.write_text(json.dumps(state,indent=2))
    Path("promotions.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result["errors"]: raise SystemExit(1)

if __name__=="__main__": main()
