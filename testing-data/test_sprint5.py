import unittest, threading, math, csv
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

class Sandbox:
    def __init__(self):
        self.lock=threading.RLock(); self.events=set(); self.seq={}; self.episodes={}; self.stopped=set(); self.sent={}; self.paused=False
    def event(self, applicant, event_id, seq, kind):
        with self.lock:
            if event_id in self.events: return 'duplicate'
            self.events.add(event_id)
            if kind=='completed': self.stopped.add(applicant)
            if seq<=self.seq.get(applicant,0): return 'late'
            if seq!=self.seq.get(applicant,0)+1: return 'gap'
            self.seq[applicant]=seq; self.episodes.setdefault(applicant,1); return 'accepted'
    def send(self, applicant='A', recipient='R', key='K', hour=10, minute=0, age=0, consent=True, purpose=True, verified=True, template=True, approver='B', author='A', role='worker', count=0, spacing=48, gateway='ok', auth_age=0):
        with self.lock:
            if self.paused or applicant in self.stopped or not all((consent,purpose,verified,template)) or author==approver or role!='worker' or age>60 or auth_age>5 or not 540<=hour*60+minute<1080 or count>=2 or spacing<48: return 'blocked'
            if key in self.sent: return 'hold' if self.sent[key]=='unknown' else 'duplicate'
            self.sent[key]='unknown' if gateway!='ok' else 'accepted'
            return 'hold' if gateway!='ok' else 'sent'

def segments(s):
    # UCS-2/UTF-16 code-unit approximation for Unicode SMS; provider UDH must be verified.
    n=len(s.encode('utf-16-le'))//2
    return 0 if not n else 1 if n<=70 else math.ceil(n/67)

CASES=[]
def case(group, title, expected, fn, trace=''):
    CASES.append((f'{group}-{sum(c[0].startswith(group+"-") for c in CASES)+1:03}',group,title,expected,fn,trace or group))
def send(**kw): return Sandbox().send(**kw)
def duplicate():
    s=Sandbox(); s.event('A','1',1,'progress'); return s.event('A','1',1,'progress'),len(s.episodes)
def late():
    s=Sandbox(); s.event('A','1',1,'progress'); return s.event('A','2',1,'completed'),s.send()
def retry(mode):
    s=Sandbox(); return s.send(gateway=mode),s.send(),len(s.sent)
def race():
    s=Sandbox(); barrier=threading.Barrier(2); out=[]
    def worker(): barrier.wait(); out.append(s.send())
    a=threading.Thread(target=worker); b=threading.Thread(target=worker); a.start(); b.start(); a.join(); b.join(); return sorted(out),len(s.sent)
def kill():
    s=Sandbox(); first=s.send(); s.paused=True; return first,s.send(key='2'),len(s.sent)
for i in range(100):
    k=i%5
    if k==0: case('AT01',f'Duplicate event replay {i}',('duplicate',1),duplicate)
    elif k==1: case('AT01',f'Late completion {i}',('late','blocked'),late)
    elif k==2: case('AT01',f'Missing sequence {i}','gap',lambda i=i:Sandbox().event('A',str(i),2+i,'progress'))
    elif k==3: case('AT01',f'First event {i}','accepted',lambda i=i:Sandbox().event(str(i),str(i),1,'progress'))
    else: case('AT01',f'Old sequence {i}','late',lambda i=i:Sandbox().event('A',str(i),0,'progress'))
checks=[('consent',False),('purpose',False),('verified',False),('age',61),('auth_age',6),('hour',8),('hour',18),('count',2),('spacing',47)]
for i in range(150):
    if i%10==9: case('AT03',f'Kill switch {i}',('sent','blocked',1),kill)
    else:
        k,v=checks[i%10]; case('AT03',f'{k}={v} variant {i}','blocked',lambda k=k,v=v:send(**{k:v}))
for i in range(100):
    if i%3==0: case('AT04',f'Unknown acceptance {i}',('hold','hold',1),lambda:retry('timeout'))
    elif i%3==1: case('AT04',f'Accepted retry {i}',('sent','duplicate',1),lambda:retry('ok'))
    else: case('AT04',f'Concurrent worker {i}',(['duplicate','sent'],1),race)
for i in range(60):
    k,v=[('template',False),('approver','A'),('role','viewer')][i%3]; case('AT05',f'{k}={v} variant {i}','blocked',lambda k=k,v=v:send(**{k:v}))
for n,exp in [(0,0),(1,1),(69,1),(70,1),(71,2),(133,2),(134,2),(135,3),(201,3),(202,4)]: case('VN05',f'Unicode ế × {n}',exp,lambda n=n:segments('ế'*n),'AT05/AT04')
for h,m,exp in [(8,59,'blocked'),(9,0,'sent'),(9,1,'sent'),(17,59,'sent'),(18,0,'blocked'),(18,1,'blocked')]:
    def local(h=h,m=m):
        t=datetime(2026,12,5,h-7,m,tzinfo=timezone.utc).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')); return send(hour=t.hour,minute=t.minute)
    case('VN05',f'Vietnam time {h:02}:{m:02}',exp,local,'AT03')
for k,v,e in [('count',1,'sent'),('count',2,'blocked'),('spacing',47,'blocked'),('spacing',48,'sent')]:case('VN05',f'Cap {k}={v}',e,lambda k=k,v=v:send(**{k:v}),'AT03')
for i in range(10):
    k=['consent','purpose'][i%2]; case('VN05',f'Refusal/purpose {i+1}','blocked',lambda k=k:send(**{k:False}),'AT03')
for i in range(10):
    if i%2:case('VN05',f'Late completion {i+1}',('late','blocked'),late,'AT01/AT03')
    else:case('VN05',f'Stale source {61+i}s','blocked',lambda i=i:send(age=61+i),'AT03')
for i in range(10):
    case('VN05',f'Unverified recipient {i+1}','blocked',lambda:send(verified=False),'AT03')
for i in range(10):
    if i%2:case('VN05',f'Worker race {i+1}',(['duplicate','sent'],1),race,'AT04')
    else:case('VN05',f'Self approval {i+1}','blocked',lambda:send(approver='A'),'AT05')
class Tests(unittest.TestCase): pass
RESULTS=[]
def make(c):
    def test(self):
        actual=None
        try:
            actual=c[4](); self.assertEqual(actual,c[3]); status='PASS'
        except Exception:
            status='FAIL'; raise
        finally: RESULTS.append([c[0],c[1],c[2],repr(c[3]),repr(actual),status,c[5],'NOT RUN'])
    return test
for c in CASES: setattr(Tests,'test_'+c[0].replace('-','_'),make(c))
if __name__=='__main__':
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    with open(Path(__file__).with_name('execution_results.csv'),'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['ID','Group','Scenario','Expected','Actual','Mock status','Trace','E2E status']); w.writerows(RESULTS)
    raise SystemExit(not r.wasSuccessful())
