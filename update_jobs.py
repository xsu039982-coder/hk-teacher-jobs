"""Hong Kong school Chinese teacher vacancies.
Direct HKTPost listing/detail pages + Google News leads (unverified).
Never label a search lead as a verified open position.
"""
import datetime as dt
import hashlib
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent
DEST = ROOT / "data" / "jobs.json"
HK = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(HK).date()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HKSchoolVacancyMonitor/1.1; research only)"}
SOURCES = [
    "https://www.hktpost.com/search/?level=%E5%B0%8F%E5%AD%B8&subject=%E4%B8%AD%E6%96%87",
    "https://www.hktpost.com/search/?level=%E4%B8%AD%E5%AD%B8&subject=%E4%B8%AD%E6%96%87",
    "https://www.hktpost.com/search/?level=%E5%B0%8F%E5%AD%B8&subject=%E6%99%AE%E9%80%9A%E8%A9%B1",
    "https://www.hktpost.com/search/?classification=%E6%95%99%E5%B8%AB&subject=%E4%B8%AD%E6%96%87",
]
QUERIES = [
    "香港 中文科 教師 招聘 中學",
    "香港 小學 中文 教師 招聘",
    "香港 中國語文 普通話 教師 招聘",
    "site:hk.jobsdb.com 中文科教師 學校",
    "site:edb.gov.hk 中文 普通話 教師 招聘",
]
def fetch(url, timeout=16):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()
def date_after(lines, label):
    for i, line in enumerate(lines):
        if line.strip() == label:
            for value in lines[i+1:i+4]:
                m = re.search(r"20\d{2}-\d\d-\d\d", value)
                if m:
                    return m.group()
    return ""
def section(lines, start, stops):
    try:
        pos = lines.index(start)
    except ValueError:
        return ""
    out = []
    for line in lines[pos+1:]:
        if line in stops or (line.startswith("###") and out):
            break
        out.append(line)
    return " ".join(out).strip()[:700]
def parse_hktpost(url, level):
    soup = BeautifulSoup(fetch(url), "html.parser")
    main = soup.get_text("\n", strip=True)
    lines = [x.strip() for x in main.splitlines() if x.strip()]
    if not ("發佈日期" in lines and "到期日" in lines and "學校" in lines):
        raise ValueError("Detail page fields absent")
    def after(label):
        try:
            return lines[lines.index(label)+1]
        except (ValueError, IndexError):
            return ""
    title = soup.title.get_text(" ",strip=True).split(" - ")[0].strip() if soup.title else ""
    school = after("學校")
    posted, deadline, status = date_after(lines, "發佈日期"), date_after(lines, "到期日"), after("狀態")
    if not title or not school or not posted or not deadline:
        raise ValueError("Incomplete vacancy record")
    if not ("中文" in title or "中國語文" in title or "普通話" in title or "Chinese" in title):
        return None
    if not ("教師" in title or "老師" in title or "教學助理" in title or "Teacher" in title or "teacher" in title):
        return None
    if deadline < TODAY.isoformat() or posted < (TODAY - dt.timedelta(days=75)).isoformat():
        return None
    if status != "開放":
        return None
    if re.search(r"補習|導師|中心|課後|興趣班", title):
        return None
    desc = section(lines, "職位描述", {"要求","申請方法","到職日期","申請數據"})
    req = section(lines, "要求", {"申請方法","申請數據","到職日期"})
    apply = section(lines, "申請方法", {"同校其他招聘","分享"})
    # A published platform detail is not necessarily an independently verified school notice.
    return {
        "id": "hktpost-"+hashlib.sha256(url.encode()).hexdigest()[:14],
        "school": school, "title": title, "level": level,
        "source": "香港教席網 · 平台列示開放（須向學校確認）",
        "posted_at": posted, "deadline": deadline, "status": "平台列示開放",
        "employment": "代課" if "代課" in title else "合約" if "合約" in title else "待核實",
        "description": ("職位："+desc+"；資格："+req+"；申請："+apply)[:1500],
        "requirements": req, "application": apply, "url": url,
    }

def discover_hktpost(stats):
    urls = {}
    for url in SOURCES:
        try:
            soup=BeautifulSoup(fetch(url),"html.parser")
            count=0
            for a in soup.find_all("a", href=True):
                target=urllib.parse.urljoin(url,a["href"])
                if not re.match(r"https://www\.hktpost\.com/post\?id=\d+",target):
                    continue
                if target not in urls:
                    card=a.find_parent(["article","li","div"])
                    text=(card.get_text(" ",strip=True) if card else a.get_text(" ",strip=True))
                    level="小学" if "小學" in url or "小學" in text else "中学" if "中學" in url or "中學" in text else "其他"
                    urls[target]=level
                count+=1
            stats["hktpost_listing_links"]+=count
            stats["hktpost_search_pages_ok"]+=1
        except Exception as exc:
            stats["errors"].append("HKTPost listing: "+str(exc)[:130])
    jobs=[]
    for url,level in list(urls.items())[:65]:
        try:
            obj=parse_hktpost(url,level)
            if obj: jobs.append(obj)
            stats["hktpost_details_ok"]+=1
        except Exception as exc:
            stats["errors"].append("HKTPost detail "+url+": "+str(exc)[:100])
        time.sleep(.12)
    return jobs

def news_leads(stats):
    leads={}
    for q in QUERIES:
        url="https://news.google.com/rss/search?"+urllib.parse.urlencode({
            "q":q+" when:14d","hl":"zh-HK","gl":"HK","ceid":"HK:zh-Hant"})
        try:
            root=ET.fromstring(fetch(url))
            stats["news_queries_ok"]+=1
            for item in root.findall(".//item")[:35]:
                title=(item.findtext("title") or "").strip()
                link=(item.findtext("link") or "").strip()
                if not link or not re.search(r"中文|中國語文|普通話|Chinese|Mandarin",title,re.I):
                    continue
                if not re.search(r"教|教師|老師|teacher|招聘|職位",title,re.I):
                    continue
                key=hashlib.sha256(link.encode()).hexdigest()[:14]
                leads[key]={"id":"lead-"+key,"school":"學校待核實","title":title[:160],
                    "level":"小学" if "小學" in title else "中学" if "中學" in title else "其他",
                    "source":"新聞搜尋線索 · 未核實","posted_at":"","deadline":"",
                    "description":"新聞搜尋結果，不代表學校仍在招聘；請打開來源核實招聘日期、資格及申請方法。",
                    "url":link}
        except Exception as exc:
            stats["errors"].append("News RSS: "+str(exc)[:150])
    return list(leads.values())[:60]

existing={"jobs":[]}
if DEST.exists():
    try: existing=json.loads(DEST.read_text(encoding="utf-8"))
    except Exception: pass
stats={"hktpost_search_pages_ok":0,"hktpost_listing_links":0,"hktpost_details_ok":0,
       "news_queries_ok":0,"errors":[]}
confirmed=discover_hktpost(stats)
leads=news_leads(stats)
# Keep confirmed third-party-platform listings only if re-checked this run.
# Do not silently re-label failed-source cache as live vacancies.
if not (stats["hktpost_search_pages_ok"] or stats["news_queries_ok"]):
    raise RuntimeError("All source requests failed; refusing to overwrite dataset.")
if not confirmed and not leads:
    stats["errors"].append("No qualifying current records; check source responses and filters.")
all_jobs=confirmed+leads
all_jobs.sort(key=lambda j:(0 if j.get("deadline") else 1,j.get("deadline") or "9999",j.get("school") or ""))
output={"updated_at":dt.datetime.now(HK).strftime("%Y-%m-%d %H:%M HKT"),
        "collection_note":"香港教席網招聘頁直接讀取並按平台開放狀態、到期日篩選；Google News 僅提供未核實線索。JobsDB及教育局未直接完整採集。",
        "stats":stats, "jobs":all_jobs}
DEST.parent.mkdir(parents=True,exist_ok=True)
DEST.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
print("Collected",len(confirmed),"HKTPost platform listings and",len(leads),"unverified news leads")
print("Source checks:",json.dumps(stats,ensure_ascii=False)[:1500])
