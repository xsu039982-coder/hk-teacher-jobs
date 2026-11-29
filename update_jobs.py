"""Hong Kong Chinese teacher vacancies from five user-approved sites ONLY.
Listings without credible current status must not be presented as open.
"""
import datetime as dt
import hashlib
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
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
    "https://www.hktpost.com/search/?classification=%E6%95%99%E5%B8%AB&keyword=Chinese%20Teacher",
    "https://www.hktpost.com/search/?classification=%E6%95%99%E5%B8%AB&keyword=Mandarin",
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
    if not RELEVANT.search(title):
        return None
    if not TEACHING.search(title):
        return None
    if deadline < TODAY.isoformat():
        return None
    if status != "開放":
        return None
    if re.search(r"補習|導師|中心|課後|興趣班|幼稚園|幼兒園|kindergarten|preschool", title, re.I) or re.search(r"幼稚園|幼兒園", school):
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
        "employment": "代課" if "代課" in title else "兼職" if "兼職" in title and "全職" not in title else "全職/兼職" if "兼職" in title and "全職" in title else "合約" if "合約" in title else "全職" if "全職" in title else "待核實",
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


# Third-party platforms: fetch publicly accessible listings and keep only
# INDIVIDUAL vacancy links. A visible card is not evidence the vacancy is open.
PLATFORM_SEARCHES = {
 "JobsDB": [
  "https://hk.jobsdb.com/%E4%B8%AD%E6%96%87%E6%95%99%E5%B8%AB-jobs",
  "https://hk.jobsdb.com/%E6%99%AE%E9%80%9A%E8%A9%B1%E6%95%99%E5%B8%AB-jobs",
  "https://hk.jobsdb.com/%E4%B8%AD%E5%9C%8B%E8%AA%9E%E6%96%87-jobs",
  "https://hk.jobsdb.com/%E4%B8%AD%E6%96%87%E7%A7%91%E6%95%99%E5%B8%AB-jobs",
  "https://hk.jobsdb.com/chinese-teacher-jobs",
  "https://hk.jobsdb.com/chinese-language-teacher-jobs",
  "https://hk.jobsdb.com/mandarin-teacher-jobs",
  "https://hk.jobsdb.com/chinese-teaching-assistant-jobs",
 ],
 "明報JUMP": [
  "https://jump.mingpao.com/m/job",
  "https://jump.mingpao.com/m/job/preferred/education/teacher",
  "https://jump.mingpao.com/job/search/Jobs?JobAreaID%5B0%5D=10-2&OrderIn=D&SortBy=1",
  "https://jump.mingpao.com/job/search/Jobs?JobAreaID%5B0%5D=10-0&OrderIn=D&SortBy=1",
  "https://jump.mingpao.com/m/job?keyword=Chinese%20Teacher",
  "https://jump.mingpao.com/m/job?keyword=Mandarin%20Teacher",
 ],
 "CTgoodjobs": [
  "https://jobs.ctgoodjobs.hk/zh/jobs/chinese-teacher-jobs",
  "https://www.ctgoodjobs.hk/Jobs?keyword=%E4%B8%AD%E6%96%87%E6%95%99%E5%B8%AB",
  "https://jobs.ctgoodjobs.hk/zh/jobs/mandarin-teacher-jobs",
  "https://jobs.ctgoodjobs.hk/zh/jobs/chinese-language-teacher-jobs",
  "https://jobs.ctgoodjobs.hk/zh/jobs/chinese-teaching-assistant-jobs",
 ],
}
RELEVANT = re.compile(r"中文|中國語文|中国语文|漢語|汉语|普通話|普通话|Chinese(?:\\s+language|\\s+literature|\\s+studies|\\s+as\\s+a\\s+(?:second|foreign)\\s+language)?|Mandarin|Putonghua|PTH",re.I)
TEACHING = re.compile(r"教師|老师|老師|教學助理|教学助理|學位教師|代課|代课|teacher|instructor|educator|teaching assistant|supply teacher|substitute teacher|tutor",re.I)
BILINGUAL_TITLES = re.compile(r"(?:Chinese|Mandarin|Putonghua|PTH).{0,65}(?:teacher|instructor|educator|teaching\\s+assistant|supply|substitute)|(?:teacher|instructor|educator|teaching\\s+assistant|supply|substitute).{0,65}(?:Chinese|Mandarin|Putonghua|PTH)",re.I)
EXCLUDE = re.compile(r"幼稚園|幼兒園|幼教|playgroup|補習|補習社|教育中心|教學中心|課程中心|導師|tutor|tutorial|kindergarten|preschool|nursery",re.I)
SCHOOL = re.compile(r"小學|中學|書院|學校|國際學校|college|school|academy",re.I)
def individual_link(source,url):
    parsed=urllib.parse.urlparse(url)
    host=parsed.netloc.lower()
    path=parsed.path
    if source=="JobsDB":
        return host.endswith("jobsdb.com") and bool(re.search(r"/(?:job|zh/job)/\d{5,}",path))
    if source=="明報JUMP":
        return host.endswith("mingpao.com") and bool(re.search(r"/(?:m/job/detail/Jobs|job/detail/Jobs)/",path))
    if source=="CTgoodjobs":
        return ("ctgoodjobs.hk" in host and bool(re.search(r"/(?:job|jobs)/[^/?]+",path,re.I))
                and not re.search(r"/(?:zh/)?jobs/[^/]+-jobs/?$",path,re.I))
    return False

def platform_jobs(stats):
    results={}
    stats["platforms"]={}
    for name,urls in PLATFORM_SEARCHES.items():
        health={"pages_ok":0,"links_found":0,"kept":0,"errors":[]}
        for listing in urls:
            try:
                soup=BeautifulSoup(fetch(listing,timeout=22),"html.parser")
                health["pages_ok"]+=1
                if any(x in soup.get_text(" ",strip=True).lower() for x in ["enable javascript to continue","access denied","captcha"]):
                    health["errors"].append("Possible access restriction: "+listing)
                    continue
                for a in soup.select("a[href]"):
                    target=urllib.parse.urljoin(listing,a.get("href","")).split("#")[0]
                    if not individual_link(name,target):continue
                    health["links_found"]+=1
                    title=a.get_text(" ",strip=True)
                    parent=a
                    for _ in range(3):
                        if parent.parent:parent=parent.parent
                    card=parent.get_text(" ",strip=True)[:850]
                    if not ((RELEVANT.search(title) and TEACHING.search(title)) or BILINGUAL_TITLES.search(title)):continue
                    if EXCLUDE.search(title):continue
                    # Screening: only titles indicating school education or nearby school context.
                    if not (SCHOOL.search(title) or SCHOOL.search(card) or BILINGUAL_TITLES.search(title)):continue
                    if EXCLUDE.search(card) and not (SCHOOL.search(title) or BILINGUAL_TITLES.search(title)):continue
                    age=re.search(r"(?:Listed\s+)?(\d{1,2})\s*(?:d|days?)\s*ago|(?:刊登|發佈|發布)[^\d]{0,10}(\d{1,2})\s*天前",card,re.I)
                    hours=re.search(r"\b\d{1,2}\s*(?:hours?|hrs?|h)\s*ago|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen)\s+days?\s+ago|\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\s+hours?\s+ago|(?:今天|今日|剛剛)",card,re.I)
                    # No explicit deadline -> require evidence that the live listing was posted <=14 days ago.
                    if not hours and not age:continue
                    if age and int(next(x for x in age.groups() if x))>14:continue
                    # No invented school, deadline, qualifications or opening status.
                    key=hashlib.sha256((name+"|"+target).encode()).hexdigest()[:14]
                    if key in results:continue
                    school="學校待核實"
                    # JobsDB cards often have employer in a semantic 'at ...' string.
                    match=re.search(r"\bat\s+([^·|]{4,110})",card,re.I)
                    if match and SCHOOL.search(match.group(1)):
                        school=match.group(1).strip()[:90]
                    results[key]={
                      "id":"platform-"+key,"school":school,"title":title[:170],
                      "level":"小学" if re.search(r"小學|primary",title+" "+card,re.I) else "中学" if re.search(r"中學|secondary",title+" "+card,re.I) else "其他",
                      "source":name+" · 列表線索（未核實開放）",
                      "platform":name,"posted_at":"","first_seen":TODAY.isoformat(),
                      "deadline":"","status":"未核實","employment":("全職/兼職" if re.search(r"全職.{0,12}兼職|full.time.{0,10}part.time",title,re.I) else "兼職" if re.search(r"兼職|part.time",title+" "+card,re.I) else "代課" if re.search(r"代課|supply|substitute",title+" "+card,re.I) else "全職" if re.search(r"全職|full.time",title+" "+card,re.I) else "合約" if re.search(r"合約|contract",title+" "+card,re.I) else "待核實"),
                      "description":"招聘網站近期列表中發現的個別職位，截止日期未公布，無法保證仍可申請。請到原始職位核實。"
                      +" 檢索片段："+card[:340],"url":target
                    }
            except Exception as exc:
                health["errors"].append(str(exc)[:160]+" "+listing)
        health["kept"]=sum(j["platform"]==name for j in results.values())
        stats["platforms"][name]=health
        if health["pages_ok"]==0:
            stats["errors"].append(name+" all list pages unavailable")
    return list(results.values())[:120]


EDB_LISTINGS=[
 "https://www.edb.gov.hk/tc/about-edb/info/recruitment/index.html",
 "https://www.edb.gov.hk/tc/about-edb/info/recruitment/government-schools/gps.html",
 "https://www.edb.gov.hk/tc/about-edb/info/recruitment/government-schools/gss.html",
]
def edb_jobs(stats):
    result={}
    stats["edb"]={"pages_ok":0,"candidates":0,"kept":0,"errors":[]}
    for page in EDB_LISTINGS:
        try:
            soup=BeautifulSoup(fetch(page),"html.parser")
            stats["edb"]["pages_ok"]+=1
            for a in soup.select("main a[href], table a[href], .content a[href]"):
                href=urllib.parse.urljoin(page,a.get("href",""))
                title=a.get_text(" ",strip=True)
                row=a.find_parent("tr") or a.find_parent("li") or a.parent
                context=row.get_text(" ",strip=True)[:1100]
                if not (RELEVANT.search(title) or RELEVANT.search(context)):continue
                if not TEACHING.search(title+" "+context):continue
                if EXCLUDE.search(title+" "+context):continue
                stats["edb"]["candidates"]+=1
                match=re.search(r"(?:截止(?:申請|日期|時間)?|報名截止)[^\d]{0,32}(20\d{2})[年/-](\d{1,2})[月/-](\d{1,2})",context)
                if not match:continue
                try:deadline=dt.date(*map(int,match.groups()))
                except ValueError:continue
                if deadline<TODAY or deadline>TODAY+dt.timedelta(days=150):continue
                if not href.startswith("https://www.edb.gov.hk/"):continue
                key=hashlib.sha256(href.encode()).hexdigest()[:14]
                result[key]={"id":"edb-"+key,"school":"官立學校（請查看公告）","title":title[:160] or context[:160],
                  "level":"小学" if "小學" in context else "中学" if "中學" in context else "其他",
                  "source":"教育局官方招聘索引 · 截止日期待複核","posted_at":"",
                  "deadline":deadline.isoformat(),"status":"索引列出","employment":"待核實",
                  "description":"教育局招聘索引連結；請核實日期究竟是否申請截止日期，以及公告正文。摘錄："+context[:400],
                  "url":href}
        except Exception as exc:
            stats["edb"]["errors"].append(str(exc)[:160]+" "+page)
    stats["edb"]["kept"]=len(result)
    return list(result.values())

existing={"jobs":[]}
if DEST.exists():
    try: existing=json.loads(DEST.read_text(encoding="utf-8"))
    except Exception: pass
stats={"hktpost_search_pages_ok":0,"hktpost_listing_links":0,"hktpost_details_ok":0,
"errors":[]}
confirmed=discover_hktpost(stats)
official=edb_jobs(stats)
platforms=platform_jobs(stats)
# Keep confirmed third-party-platform listings only if re-checked this run.
# Do not silently re-label failed-source cache as live vacancies.
if not (stats["hktpost_search_pages_ok"] or stats["edb"]["pages_ok"] or any(v["pages_ok"] for v in stats["platforms"].values())):
    raise RuntimeError("All source requests failed; refusing to overwrite dataset.")
if not confirmed and not official and not platforms:
    stats["errors"].append("No qualifying current records; check source responses and filters.")
all_jobs=confirmed+official+platforms
all_jobs.sort(key=lambda j:(0 if j.get("deadline") else 1,j.get("deadline") or "9999",j.get("school") or ""))
output={"updated_at":dt.datetime.now(HK).strftime("%Y-%m-%d %H:%M HKT"),
        "collection_note":"僅使用教育局、香港教席網、JobsDB、明報JUMP及CTgoodjobs。過期職位剔除；未公開截止日的第三方職位僅於可辨識近期刊登且來源列表仍可見時列示，並標為未核實。403/405代表未成功採集，不能宣稱全面。",
        "stats":stats, "jobs":all_jobs}
DEST.parent.mkdir(parents=True,exist_ok=True)
DEST.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
print("Collected",len(confirmed),"HKTPost platform listings and",len(platforms),"other platform leads")
print("Source checks:",json.dumps(stats,ensure_ascii=False)[:1500])
