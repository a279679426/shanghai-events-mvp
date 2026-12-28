"""Research MVP. No network or publication is enabled by default."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import re
import sqlite3
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup

TZ = ZoneInfo('Asia/Shanghai')
VERSION = '0.1.0'
UA = 'ShanghaiEventsResearch/0.1'
CATEGORIES = {'culture', 'social', 'entertainment', 'unclassified'}
SOURCES = {
 'library': 'https://www.library.sh.cn/activity?libraryId=1&type=all',
 'huodongxing': 'https://www.huodongxing.com/eventlist?city=%E4%B8%8A%E6%B5%B7',
 'douban': 'https://shanghai.douban.com/events/week-all',
}

def now(): return dt.datetime.now(TZ).isoformat(timespec='seconds')
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def norm(s): return re.sub(r'[\W_]+', '', unicodedata.normalize('NFKC', s).casefold())
def text(node): return node.get_text(' ', strip=True) if node else ''
def clean_url(url):
 p = urllib.parse.urlsplit(url)
 if p.scheme != 'https' or not p.hostname or p.username or p.password:
  raise ValueError('Only public HTTPS links are accepted')
 q = [(k,v) for k,v in urllib.parse.parse_qsl(p.query) if not k.lower().startswith('utm_') and k.lower() not in {'spm','from','ref'}]
 return urllib.parse.urlunsplit((p.scheme,p.netloc.lower(),p.path,urllib.parse.urlencode(sorted(q)),''))

def category(title):
 # A triage rule, never a claim that every listed item is in scope.
 for cat, words in [('entertainment', ['音乐会','演唱会','话剧','脱口秀','公演','舞剧','戏剧','音乐剧']),
                    ('social', ['读书会','交友','徒步','桌游','手作','手工','跑步','骑行','语言交换']),
                    ('culture', ['讲座','展览','文物','读书','阅读','分享会','艺术','文化'])]:
  if any(w in title for w in words): return cat
 return 'unclassified'

def timestamp(value):
 d = dt.datetime.fromisoformat(value)
 return (d.replace(tzinfo=TZ) if d.tzinfo is None else d.astimezone(TZ)).isoformat(timespec='seconds')

def normalize_submission(row):
 for field in ['start_at', 'end_at']:
  value = row.get(field)
  if value:
   row[field] = dt.date.fromisoformat(value).isoformat() if len(value) == 10 else timestamp(value)
 return row

def record(source, title, location, start, end, precision, url, raw_date, local_id=None):
 url = clean_url(url)
 return {'source':source, 'source_record_id':local_id or digest(url+'|'+norm(title)+'|'+(start or raw_date))[:24],
         'source_url':url, 'title':title, 'city':('上海' if (source == 'library' or '上海' in location) and not re.search(r'线上|在线|[Oo]nline',location) else 'unknown'), 'location_raw':location,
         'category':category(title), 'start_at':start, 'end_at':end, 'time_precision':precision,
         'raw_date':raw_date, 'price_min':None, 'currency':'CNY', 'booking_status':'unknown',
         'event_status':'unknown', 'verification_status':'pending', 'observed_at':now(),
         'parser_version':VERSION}

def parse_html(source, html):
 soup = BeautifulSoup(html, 'html.parser'); records=[]
 if source == 'library':
  for card in soup.select('.activity-list-item'):
   title=text(card.select_one('.activity-list-item-title')); location=text(card.select_one('.activity-list-item-address'))
   raw=text(card.select_one('.activity-list-item-date'))
   m=re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})',raw)
   start=end=None
   if m:
    y,mo,day,a,b=m.groups(); prefix=f'{y}-{int(mo):02}-{int(day):02}T'
    start=timestamp(prefix+a);end=timestamp(prefix+b)
    if end<start: end=None # No inferred next-day end without evidence.
   records.append(record(source,title,location,start,end,'minute' if m else 'unknown',SOURCES[source],raw))
 elif source == 'huodongxing':
  for card in soup.select('.search-tab-content-item'):
   a=card.select_one('a.item-title');title=text(a)
   if not a or not a.get('href'):continue
   raw=text(card.select_one('.item-data'));location=text(card.select_one('.item-dress'))
   m=re.fullmatch(r'(\d{4}\.\d{2}\.\d{2})\s*-\s*(\d{4}\.\d{2}\.\d{2})',raw)
   # Store DATE strings; midnight would invent a start time.
   start=m[1].replace('.','-') if m else None;end=m[2].replace('.','-') if m else None
   url=urllib.parse.urljoin(SOURCES[source],a['href']);idmatch=re.search(r'/event/(\d+)',url)
   records.append(record(source,title,location,start,end,'date' if m else 'unknown',url,raw,idmatch[1] if idmatch else None))
 elif source == 'douban':
  for card in soup.select('li.list-entry'):
   a=card.select_one('[itemprop="url"]'); start=card.select_one('[itemprop="startDate"]');end=card.select_one('[itemprop="endDate"]')
   location=card.select_one('[itemprop="location"]');raw=text(card.select_one('.event-time'))
   if not a or not a.get('href'):continue
   url=a['href'];idmatch=re.search(r'/event/(\d+)',url)
   records.append(record(source,text(card.select_one('[itemprop="summary"]')),location.get('content','') if location else '',
                         timestamp(start['datetime']) if start and start.get('datetime') else None,
                         timestamp(end['datetime']) if end and end.get('datetime') else None,
                         'range' if start else 'unknown',url,raw,idmatch[1] if idmatch else None))
 else: raise ValueError('Unsupported source')
 if not records: raise ValueError('EMPTY_RESULT: layout changed, challenge, or empty list; do not mark existing events cancelled')
 return records

def issues(r):
 errors=[]
 for field in ['title','source_record_id','source_url','location_raw']:
  if not isinstance(r.get(field),str) or not r[field].strip():errors.append('missing:'+field)
 if r.get('city')!='上海':errors.append('city_not_shanghai')
 if not r.get('start_at'):errors.append('missing:start_at')
 if r.get('category') not in CATEGORIES:errors.append('invalid_category')
 elif r['category']=='unclassified':errors.append('category_review')
 if r.get('time_precision') in {'unknown','range'}:errors.append('time_or_sessions_review')
 for field in ['start_at','end_at']:
  if r.get(field):
   try:dt.datetime.fromisoformat(r[field])
   except (ValueError,TypeError):errors.append('invalid:'+field)
 if r.get('start_at') and r.get('end_at'):
  try:
   start = dt.datetime.fromisoformat(timestamp(r['start_at']))
   end = dt.datetime.fromisoformat(timestamp(r['end_at']))
   if end < start: errors.append('end_before_start')
  except (ValueError, TypeError): pass
 try:clean_url(r.get('source_url',''))
 except ValueError:errors.append('invalid:source_url')
 return errors

SCHEMA = '''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS source_records(
 source TEXT NOT NULL, source_record_id TEXT NOT NULL, payload TEXT NOT NULL,
 content_hash TEXT NOT NULL, first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
 PRIMARY KEY(source,source_record_id));
CREATE TABLE IF NOT EXISTS revisions(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, source_record_id TEXT NOT NULL,
 observed_at TEXT NOT NULL, content_hash TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_queue(
 source TEXT NOT NULL, source_record_id TEXT NOT NULL, reasons TEXT NOT NULL,
 PRIMARY KEY(source,source_record_id));
CREATE TABLE IF NOT EXISTS runs(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, at TEXT NOT NULL, status TEXT NOT NULL,
 parsed_count INTEGER NOT NULL, detail TEXT);
'''
def connect(path):
 db=sqlite3.connect(path);db.executescript(SCHEMA);return db

def persist(db, rows):
 for r in rows:
  payload=json.dumps(r,ensure_ascii=False,sort_keys=True)
  stable={k:v for k,v in r.items() if k!='observed_at'};h=digest(json.dumps(stable,ensure_ascii=False,sort_keys=True))
  key=(r['source'],r['source_record_id']);old=db.execute('SELECT content_hash FROM source_records WHERE source=? AND source_record_id=?',key).fetchone()
  if not old or old[0]!=h:
   db.execute('INSERT INTO revisions(source,source_record_id,observed_at,content_hash,payload) VALUES(?,?,?,?,?)',(*key,r['observed_at'],h,payload))
  db.execute('INSERT INTO source_records VALUES(?,?,?,?,?,?) ON CONFLICT(source,source_record_id) DO UPDATE SET payload=excluded.payload,content_hash=excluded.content_hash,last_seen_at=excluded.last_seen_at',(*key,payload,h,r['observed_at'],r['observed_at']))
  reasons=issues(r)+['publication_rights_unreviewed','human_verification_pending']
  db.execute('INSERT OR REPLACE INTO review_queue VALUES(?,?,?)',(*key,json.dumps(reasons,ensure_ascii=False)))
 db.commit()

def candidates(rows):
 # Suggestions only: identical titles at different venues/dates remain separate.
 pairs=[]
 for i,a in enumerate(rows):
  for b in rows[i+1:]:
   if a['source']==b['source']:continue
   if not a.get('start_at') or not b.get('start_at'):continue
   if a['start_at'][:10]!=b['start_at'][:10]:continue
   venue=norm(a.get('location_raw',''));other=norm(b.get('location_raw',''))
   if not venue or venue!=other:continue
   score=SequenceMatcher(None,norm(a['title']),norm(b['title'])).ratio()
   if score>=0.88:
    pairs.append({'a':[a['source'],a['source_record_id']],'b':[b['source'],b['source_record_id']], 'title_similarity':round(score,3),'decision':'manual_review'})
 return pairs

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  raise ValueError('Redirect requires an explicit source URL review')

def request(url):
 req=urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'text/html,text/plain;q=0.9'})
 with urllib.request.build_opener(NoRedirect).open(req,timeout=20) as response:
  raw=response.read(2_000_001)
  if len(raw)>2_000_000:raise ValueError('Response exceeds 2 MB')
  return raw.decode('utf-8-sig'), response.headers.get('Content-Type','')

def robots_allows(url,body,content_type):
 if '<html' in body.lower() or '<!doctype' in body.lower() or 'text/html' in content_type.lower():
  raise ValueError('robots endpoint returned HTML; manual source review required')
 if not body.strip():raise ValueError('Empty robots policy; manual source review required')
 if not re.search(r'^\s*user-agent\s*:\s*\S+',body.lstrip('\ufeff'),re.I|re.M):
  raise ValueError('Unrecognized robots response; manual source review required')
 parser=urllib.robotparser.RobotFileParser();parser.parse(body.lstrip('\ufeff').splitlines())
 return parser.can_fetch(UA,url), max(3,parser.crawl_delay(UA) or 0)

def fetch(source,config):
 policy=config.get(source,{})
 if not policy.get('enabled') or not policy.get('terms_reviewed') or not policy.get('basis_reference'):
  raise ValueError('Source disabled or documented collection basis missing; edit sources.json after review')
 url=SOURCES[source]
 try:
  body,typ=request(urllib.parse.urljoin(url,'/robots.txt'));allowed,delay=robots_allows(url,body,typ)
 except urllib.error.HTTPError as e:
  if e.code!=404 or not policy.get('robots_missing_reviewed'):raise
  allowed,delay=True,3
 if not allowed:raise ValueError('robots disallows this path')
 import time
 time.sleep(delay)
 body,_=request(url)
 if re.search(r'<title[^>]*>[^<]*(验证码|访问验证|Access Denied|Just a moment)',body,re.I):
  raise ValueError('Challenge detected; stop source')
 return body

def main():
 p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
 c=sub.add_parser('ingest');c.add_argument('--source',choices=SOURCES,required=True)
 mode=c.add_mutually_exclusive_group(required=True);mode.add_argument('--html',type=Path);mode.add_argument('--fetch',action='store_true')
 c.add_argument('--config',type=Path,default=Path('sources.json'));c.add_argument('--db',default='events.sqlite')
 e=sub.add_parser('export');e.add_argument('--db',default='events.sqlite');e.add_argument('--out',type=Path,default=Path('events.json'))
 m=sub.add_parser('import-json');m.add_argument('path',type=Path);m.add_argument('--db',default='events.sqlite')
 args=p.parse_args();db=connect(args.db)
 if args.cmd=='export':
  rows=[json.loads(x[0]) for x in db.execute('SELECT payload FROM source_records ORDER BY source,source_record_id')]
  args.out.write_text(json.dumps({'research_only':True,'records':rows,'duplicate_candidates':candidates(rows)},ensure_ascii=False,indent=2),encoding='utf-8')
  print(json.dumps({'exported':len(rows),'out':str(args.out),'publicly_published':0}));return
 if args.cmd=='import-json':
  rows=json.loads(args.path.read_text(encoding='utf-8'))
  if not isinstance(rows,list):raise ValueError('Expected a JSON array')
  # Match the same provenance schema, retain submission source and explicit original URL.
  for row in rows:
   if row.get('source')!='organizer_submission':raise ValueError('Manual import requires organizer_submission source')
   normalize_submission(row)
   if issues(row):raise ValueError(str(issues(row)))
   row.update(observed_at=now(),verification_status='pending',parser_version=VERSION)
  persist(db,rows);print(json.dumps({'imported':len(rows),'publicly_published':0}));return
 try:
  html=fetch(args.source,json.loads(args.config.read_text())) if args.fetch else args.html.read_text(encoding='utf-8')
  rows=parse_html(args.source,html);persist(db,rows)
  db.execute('INSERT INTO runs(source,at,status,parsed_count,detail) VALUES(?,?,?,?,?)',(args.source,now(),'ok',len(rows),'list page only'))
  db.commit();print(json.dumps({'source':args.source,'parsed':len(rows),'queued_for_review':len(rows),'publicly_published':0}))
 except Exception as exc:
  db.execute('INSERT INTO runs(source,at,status,parsed_count,detail) VALUES(?,?,?,?,?)',(args.source,now(),'failed',0,str(exc)))
  db.commit();raise

if __name__=='__main__':main()
