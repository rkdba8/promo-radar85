import re
import cv2
import numpy as np
import pytesseract

def detect_badges(image):
    im = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv,(0,100,100),(12,255,255)) | cv2.inRange(hsv,(170,100,100),(179,255,255))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    hits = []
    for x,y,w,h,a in stats[1:]:
        if w<45 or h<35 or a<1500 or not .55<w/h<2.8:
            continue
        crop = im[max(0,y-3):y+h+3,max(0,x-3):x+w+3]
        gray = cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        crop = 255-cv2.inRange(gray,180,255)
        crop = cv2.resize(crop,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
        text = pytesseract.image_to_string(crop,lang="fra+nld",config="--psm 6")
        if re.search(r"1\s*\+\s*1\s*[|lI]?\s*(?:GRATIS|GRATUIT|OFFERT)",text,re.I):
            hits.append({"box":[int(v) for v in (x,y,w,h)],"evidence":"1+1 GRATIS/GRATUIT (badge OCR)"})
    return hits
