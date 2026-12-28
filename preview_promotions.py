import json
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
        base="https://folder-fr.lidl.be/fr-folder-28-12-02-01/"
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
            for item in page.get_by_text(s.PATTERN).all():
                if not item.is_visible(): continue
                card=item.evaluate("""e=>{for(let a=e;a;a=a.parentElement){let links=[...a.querySelectorAll('a[href]')].filter(x=>x.href.includes('/p/'));if(links.length===1 && a.innerText.length<1500 && a.innerText.length>25)return {text:a.innerText,url:links[0].href};if(links.length>1)break;}return null;}""")
                if card: result["offers"].append({"store":"Delhaize",**card})
                else: result["unresolved"].append({"store":"Delhaize","url":url,"context":item.inner_text()})
            b.close()
    except Exception as e:
        result["errors"]["Delhaize"]=type(e).__name__
    result["offers"]=list({(x["store"],x["url"],x["text"]):x for x in result["offers"]}.values())
    Path("promotions.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result["errors"]: raise SystemExit(1)

if __name__=="__main__": main()
