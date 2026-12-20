"""Local HTTP integration of repository mock gateway only; no real SMS."""
import json, os, socket, subprocess, time, unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
ROOT=Path(os.environ.get('QA_REPO_ROOT',Path(__file__).resolve().parents[3]))
DATA=json.loads(Path(__file__).with_name('test_data.json').read_text())
class MockIntegration(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  with socket.socket() as s:
   s.bind(('127.0.0.1',0)); cls.port=s.getsockname()[1]
  cls.proc=subprocess.Popen(['node',str(ROOT/'mock-gateway/server.js')],env={**os.environ,'PORT':str(cls.port)},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  cls.addClassCleanup(cls.proc.wait,5); cls.addClassCleanup(cls.proc.terminate)
  for _ in range(100):
   try: cls.call('/api/v1/safety/status'); return
   except OSError: time.sleep(.05)
  raise RuntimeError('Mock gateway did not start')
 @classmethod
 def call(cls,path,body=None):
  req=Request(f'http://127.0.0.1:{cls.port}'+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
  try: r=urlopen(req,timeout=3)
  except HTTPError as e: r=e
  with r: return r.code,json.load(r)
 def setUp(self): self.call('/api/v1/test/reset',{})
 def send(self,**kw): return self.call('/api/v1/sms/adapter/send',{**DATA,**kw})
 def test_MOCK01_normal(self):
  code,b=self.send(); self.assertEqual((code,b['status']),(200,'ADAPTER_SUCCESS'))
 def test_MOCK02_duplicate(self):
  _,a=self.send(); code,b=self.send(); self.assertEqual((code,b['status'],b['gatewayMessageId']),(200,'DUPLICATE_REQUEST_IGNORED',a['gatewayMessageId']))
 def test_MOCK03_kill(self):
  self.call('/api/v1/safety/kill-switch',{'enabled':True,'reason':'QA','operatorId':'QA'}); code,b=self.send(); self.assertEqual((code,b['errorCode']),(503,'KILL_SWITCH_ACTIVE'))
 def test_MOCK04_pause(self):
  self.call('/api/v1/safety/queue-pause',{'paused':True,'reason':'QA','operatorId':'QA'}); code,b=self.send(); self.assertEqual((code,b['errorCode']),(423,'QUEUE_PAUSED'))
 def test_MOCK05_timeout(self):
  code,b=self.send(simulateTimeout=True); self.assertEqual((code,b['action']),(504,'TRIGGER_RECONCILIATION_JOB')); self.assertGreaterEqual(b['recommendedBackoffMs'],500)
 def test_MOCK06_retry_limit(self):
  code,b=self.send(retryCount=4); self.assertEqual((code,b['action']),(422,'MOVE_TO_DEAD_LETTER_QUEUE_AND_RECONCILE'))
 def test_MOCK07_resume_while_kill(self):
  self.call('/api/v1/safety/kill-switch',{'enabled':True,'reason':'QA','operatorId':'QA'}); self.call('/api/v1/safety/queue-pause',{'paused':False,'reason':'QA','operatorId':'QA'}); _,b=self.call('/api/v1/safety/status'); self.assertTrue(b['queuePaused'],str(b))
if __name__=='__main__': unittest.main(verbosity=2)
