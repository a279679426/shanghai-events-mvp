import copy
import json
import sqlite3
import unittest
from pathlib import Path
import collector as c

class PipelineTests(unittest.TestCase):
 def sample(self):
  return c.record('douban','周末读书会','上海市黄浦区测试书店','2026-11-07T14:00:00+08:00','2026-11-07T16:00:00+08:00','minute','https://example.org/event/1','test','1')
 def test_tracking_removed_identity_kept(self):
  self.assertEqual(c.clean_url('https://example.org/event?id=2&utm_source=a#top'),'https://example.org/event?id=2')
 def test_unsafe_url_rejected(self):
  for url in ['javascript:alert(1)','http://example.org','https://user:pass@example.org']:
   with self.assertRaises(ValueError):c.clean_url(url)
 def test_library_parser(self):
  r=c.parse_html('library',Path('fixtures/library.html').read_text())[0]
  self.assertEqual(r['start_at'],'2026-11-07T14:00:00+08:00')
  self.assertEqual(r['price_min'],None)
 def test_date_only_not_midnight(self):
  r=c.parse_html('huodongxing',Path('fixtures/huodongxing.html').read_text())[0]
  self.assertEqual(r['start_at'],'2026-11-07');self.assertEqual(r['time_precision'],'date')
 def test_douban_range_needs_sessions(self):
  r=c.parse_html('douban',Path('fixtures/douban.html').read_text())[0]
  self.assertIn('time_or_sessions_review',c.issues(r))
 def test_empty_is_error(self):
  with self.assertRaisesRegex(ValueError,'EMPTY_RESULT'):c.parse_html('library','<html>登录</html>')
 def test_idempotency_and_revision(self):
  db=sqlite3.connect(':memory:');db.executescript(c.SCHEMA);r=self.sample()
  c.persist(db,[r]);r['observed_at']='2026-11-02T10:00:00+08:00';c.persist(db,[r])
  self.assertEqual(db.execute('SELECT count(*) FROM revisions').fetchone()[0],1)
  r['start_at']='2026-11-08T14:00:00+08:00';r['end_at']='2026-11-08T16:00:00+08:00';c.persist(db,[r])
  self.assertEqual(db.execute('SELECT count(*) FROM source_records').fetchone()[0],1)
  self.assertEqual(db.execute('SELECT count(*) FROM revisions').fetchone()[0],2)
 def test_candidates_no_auto_merge(self):
  a=self.sample();b=copy.deepcopy(a);b['source']='huodongxing';b['source_record_id']='2'
  self.assertEqual(len(c.candidates([a,b])),1)
  b['location_raw']='上海市另一家书店';self.assertEqual(c.candidates([a,b]),[])
  b['location_raw']=a['location_raw'];b['start_at']='2026-11-08';self.assertEqual(c.candidates([a,b]),[])
 def test_unknown_dates_do_not_crash(self):
  a=self.sample();b=copy.deepcopy(a);a['start_at']=None;b['start_at']=None;b['source']='library'
  self.assertEqual(c.candidates([a,b]),[])
 def test_robots_honored_and_bom(self):
  self.assertFalse(c.robots_allows('https://example.org/private','\ufeffUser-agent: *\nDisallow: /private','text/plain')[0])
 def test_html_robots_not_allow_all(self):
  with self.assertRaises(ValueError):c.robots_allows('https://example.org','<!doctype html><html>404</html>','text/html')
 def test_external_or_online_location_pending(self):
  for location in ['苏州市测试书店', '上海线上活动']:
   r=c.record('huodongxing','测试读书会',location,'2026-11-07',None,'date','https://example.org/event/2','test')
   self.assertIn('city_not_shanghai',c.issues(r))
 def test_nonsemantic_query_preserved(self):
  self.assertEqual(c.clean_url('https://example.org/event?id=4&date=2026-11-07&spm=x'),'https://example.org/event?date=2026-11-07&id=4')
 def test_plain_error_robots_not_allow_all(self):
  with self.assertRaisesRegex(ValueError,'Unrecognized'):c.robots_allows('https://example.org','upstream temporarily unavailable','text/plain')
 def test_submission_timezone_normalized(self):
  r=self.sample();r['end_at']='2026-11-07T07:00:00+00:00';c.normalize_submission(r)
  self.assertEqual(r['end_at'],'2026-11-07T15:00:00+08:00');self.assertNotIn('end_before_start',c.issues(r))
 def test_submission_naive_time_and_date(self):
  r=self.sample();r['start_at']='2026-11-07T14:00:00';c.normalize_submission(r)
  self.assertEqual(r['start_at'],'2026-11-07T14:00:00+08:00')
  r['start_at']='2026-11-07';c.normalize_submission(r);self.assertEqual(r['start_at'],'2026-11-07')
 def test_mixed_timezone_comparison(self):
  r=self.sample();r['end_at']='2026-11-07T07:00:00+00:00';self.assertNotIn('end_before_start',c.issues(r))
 def test_disabled_source_no_network(self):
  with self.assertRaisesRegex(ValueError,'disabled'):c.fetch('library',{})
 def test_reversed_date_and_city_rejected(self):
  r=self.sample();r['city']='苏州';r['end_at']='2026-11-06'
  self.assertIn('city_not_shanghai',c.issues(r));self.assertIn('end_before_start',c.issues(r))
 def test_review_is_always_pending(self):
  db=sqlite3.connect(':memory:');db.executescript(c.SCHEMA);c.persist(db,[self.sample()])
  reasons=json.loads(db.execute('SELECT reasons FROM review_queue').fetchone()[0]);self.assertIn('publication_rights_unreviewed',reasons)

if __name__=='__main__':unittest.main()
