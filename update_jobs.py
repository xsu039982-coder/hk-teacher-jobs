"""Collect job discovery leads from Google News RSS. Each lead MUST be verified at source."""
import json, datetime, pathlib, hashlib, urllib.parse, urllib.request, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parent
DEST=ROOT/'data'/'jobs.json'
KEYWORDS=['香港 中文科 教師 招聘 中學','香港 小學 中文 教師 招聘','香港 中國語文 科 教師 招聘']
existing=json.loads(DEST.read_text(encoding='utf-8')) if DEST.exists() else {'jobs':[]}
# Keep manually curated verified entries; retain discovery entries for 21 days.
verified=[j for j in existing.get('jobs',[]) if j.get('source')=='教育局官方公告' and (not j.get('deadline') or j['deadline']>=datetime.date.today().isoformat())]
leads={}
for q in KEYWORDS:
    url='https://news.google.com/rss/search?'+urllib.parse.urlencode({'q':q+' when:7d','hl':'zh-HK','gl':'HK','ceid':'HK:zh-Hant'})
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; JobResearchBot/1.0)'})
        with urllib.request.urlopen(req,timeout=20) as res: xml=res.read()
        root=ET.fromstring(xml)
        for item in root.findall('.//item')[:25]:
            title=(item.findtext('title') or '').strip();link=(item.findtext('link') or '').strip()
            if not title or not link:continue
            if not any(t in title for t in ('中文','中國語文','普通話','Chinese')):continue
            if not any(t in title for t in ('教','教師','teacher','Teacher','招聘','職位')):continue
            key=hashlib.sha256(link.encode()).hexdigest()[:14]
            leads[key]={'id':'lead-'+key,'school':'学校待核实','title':title[:150], 'level':'小学' if '小學' in title else '中学' if '中學' in title else '其他','source':'新闻搜索线索 · 未核实','deadline':'','description':'搜索发现的线索，非正式招聘公告。须点击来源，核实学校、岗位、截止日期和申请办法。','url':link}
    except Exception as exc: print('RSS unavailable:',str(exc)[:200])
# Retain previous leads if temporary RSS failure; no fake current-status guarantee.
if not leads:leads={j['id'].removeprefix('lead-'):j for j in existing.get('jobs',[]) if j.get('id','').startswith('lead-')}
output={'updated_at':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 'jobs':verified+list(leads.values())[:60]}
DEST.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
print('Saved',len(output['jobs']),'items')
