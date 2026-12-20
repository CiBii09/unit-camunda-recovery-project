import csv, unittest
from pathlib import Path
from datetime import datetime
from collections import Counter
P=Path(__file__).parent
DATA=list(csv.DictReader((P/'02_Test_Data_1000_Audit_Simulation_No_Lunch.csv').open(encoding='utf-8-sig')))
def flag(v): return v.strip().lower() in ('true','1','1.0')
def classify(r):
    if not r['Contact_Authorized'] or not flag(r['Preference_Read_OK']) or flag(r['Outage']) or int(r['Status_Age_Seconds'])>60: return 'Unknown'
    if r['Application_Status']!='AWAITING_APPLICANT' or not flag(r['Contact_Verified']) or not flag(r['Contact_Authorized']) or any(flag(r[k]) for k in ['Suppressed','Shared_Contact','Identity_Hold','Episode_In_Last_30d']): return 'Excluded'
    if int(r['Hours_Since_Progress'])<24 or int(r['Application_Age_Hours'])>168 or int(r['Prior_Reminders_7d'])>=2 or (int(r['Prior_Reminders_7d'])>0 and int(r['Hours_Since_Last_Reminder'])<48): return 'NotYetEligible'
    return 'Eligible'
def allowed(t):
    m=t.hour*60+t.minute
    return 540<=m<720 or 780<=m<1080
class Audit(unittest.TestCase):
    def test_distribution(self): self.assertEqual(Counter(r['Expected_Label'] for r in DATA),{'Eligible':300,'Excluded':300,'NotYetEligible':200,'Unknown':200})
    def test_unique(self):
        for k in ['Record_ID','Application_ID','Applicant_ID','Event_ID']: self.assertEqual(len({r[k] for r in DATA}),1000,k)
    def test_events(self): self.assertEqual(len({r['Event_Type'] for r in DATA}),12)
    def test_boundaries(self):
        for t,e in [('08:59',False),('09:00',True),('11:59',True),('12:00',False),('12:59',False),('13:00',True),('17:59',True),('18:00',False)]: self.assertEqual(allowed(datetime.strptime(t,'%H:%M')),e,t)
def checks(r):
    pred=classify(r); expected=r['Expected_Label']; sms=r['Nội dung SMS'].strip(); template=r['Mã mẫu']; time=r['Thời gian gửi giả lập'];
    return [('AT02',pred==expected,pred,expected),('AT03',bool(sms)==(pred=='Eligible') and bool(time)==(pred=='Eligible') and (not time or allowed(datetime.fromisoformat(time))) and (not flag(r['Suppressed']) or not sms),'SMS/time policy checked','Only eligible, allowed window'),('AT05', (bool(template)==bool(sms)) and (not sms or (sms.startswith('[GIẢ LẬP]') and template in {'SMS-VN-01','SMS-VN-02','SMS-VN-03','SMS-VN-04'})),'Template and simulation marker checked','Known fixture template; no SMS for blocked records')]
def make(r):
    def test(self):
        for at,ok,actual,expected in checks(r):
            with self.subTest(at=at): self.assertTrue(ok,(r['Record_ID'],actual,expected))
    return test
for r in DATA: setattr(Audit,'test_record_'+r['Record_ID'],make(r))
if __name__=='__main__': unittest.main(verbosity=2)
