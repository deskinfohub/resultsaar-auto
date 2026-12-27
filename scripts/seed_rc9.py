"""Manually checked public official records, 27 Dec 2026."""
from engine import *
rows=[]
def add(t,u,b,d='',cat=None,**kw):
 r=record(t,u,b,d,'reviewed',checkedDate='2026-12-27',**kw)
 if cat:r['category']=cat
 rows.append(r)
ib='https://www.ibps.in/recruitment/'
for org,t,a,b in [
 ('Banking','Canara Bank – Engagement to the posts of Internal Ombudsman and Chief Digital Officer on Contract Basis','2026-12-24','2027-01-14'),
 ('Science & PSU','RCF – Recruitment for the post of Officer (Finance) E1 Grade','2026-12-24','2027-01-09'),
 ('Science & PSU','RCF – Recruitment of Operator (Chemical) Trainee','2026-12-23','2027-01-06'),
 ('Banking','NABARD – Recruitment to the post of Assistant Manager','2026-12-23','2027-01-11'),
 ('Banking','IPPBL – Recruitment of Junior Associate (No Scale) and Assistant Manager (Scale-I)','2026-12-21','2027-01-10'),
 ('Science & PSU','RCF – Recruitment of Various Posts','2026-12-19','2027-01-02'),
 ('Banking','BOM – Recruitment of Generalist Officers in Scale II','2026-12-16','2026-12-31'),
 ('Banking','CRNSSBL – Recruitment of Junior Officers (Clerical Grade)','2026-12-12','2026-12-31'),
 ('Other','NSEL – Direct Recruitment of Various Posts','2026-12-09','2027-01-08')]:
 add(t,ib,org,'','latest_jobs',startDate=a,lastDate=b,summary='Registration dates listed on IBPS’s official ongoing-recruitments table. Use the corresponding organization’s application entry and check the latest notice.',source=ib,linkLabel='IBPS recruitment listing')
add('SBI – Recruitment of SCO (Rajbhasha Adhikari (JMGS-I))',ib,'Banking','2026-11-30','latest_jobs',startDate='2026-11-30',dateConflict=True,summary='IBPS lists 30 December, while the original SBI advertisement lists 20 December. Confirm any extension on the SBI careers portal before applying.',applyUrl='https://sbi.bank.in/web/careers/current-openings',linkLabel='IBPS recruitment listing')
add('BPSC – Assistant Education Development Officer (AEDO), 935 vacancies','https://bpsc.bihar.gov.in/wp-content/uploads/BPSC_content/Notices/Important-Notice_BPSC-20261126-zjoft8.pdf','Bihar','','latest_jobs',startDate='2026-12-01',lastDate='2026-12-31',vacancies='935',summary='Advertisement 16/2026; fee payment ends 30 December 2026. Read the full advertisement for eligibility, age and fee.',applyUrl='https://bpsc.bihar.gov.in/',linkLabel='Official PDF notice')
u='https://www.upsc.gov.in/uploads/2026/12/AdvtNo-16-2026-Engl-241226.pdf'
add('UPSC Advertisement 16/2026 – Junior Scientific Officer & Veterinary Officer',u,'UPSC','2026-12-24','latest_jobs',startDate='2027-01-14',lastDate='2027-02-03',vacancies='17 (3 JSO, 14 Veterinary Officer)',fee='₹25; women, SC, ST and PwBD exempt',qualification='JSO: master’s in Psychology and relevant experience; Veterinary Officer: recognized veterinary qualification and council registration.',age='JSO UR: 30 years; Veterinary Officer UR/EWS: 35 years, SC: 40 years. See relaxation rules.',summary='Document uploaded 24 December; application window opens 14 January and closes at 18:00 on 3 February.',applyUrl='https://upsconline.nic.in/',source='https://www.upsc.gov.in/advertisements/')
add('UPSC – Recruitment Advertisement 15/2026','https://www.upsc.gov.in/advertisements/','UPSC','2026-12-11','latest_jobs',summary='Listed under active advertisements on the official UPSC recruitment page; confirm the post-specific application window.')
add('ISRO NESAC – Temporary project and research positions','https://www.isro.gov.in/NESACRecruitment25.html','Science & PSU','2026-12-15','latest_jobs',summary='Advertisement NESAC/RMT-TEMP/WI-03/2026. Check interview and eligibility details in the advertisement.')
add('Department of Space – Group A/B deputation deadline extended','https://www.isro.gov.in/media_isro/pdf/recruitmentNotice/2026/Dec/Extension_Vacancy_DOS_16122026.pdf','Science & PSU','2026-12-16','latest_jobs',startDate='2026-10-09',lastDate='2027-01-31',summary='Deputation vacancy circular: extension up to 31 January 2027. Not direct recruitment.')
add('ISRO URSC – Technician B and driver recruitment exam schedule','https://www.isro.gov.in/media_isro/pdf/recruitmentNotice/2026/Dec/NoticeforCBT_17122026.pdf','Science & PSU','2026-12-17','updates',summary='CBT scheduled for 31 December 2026; admit card will be issued through the recruitment process.')
for t,u,d,c in [
 ('IBPS PO/MT XVI – Corrigendum','https://www.ibps.in/index.php/management-trainees-xvi/','2026-12-24','updates'),
 ('IBPS Specialist Officers XVI – Corrigendum','https://www.ibps.in/index.php/specialist-officers-xvi/','2026-12-24','updates'),
 ('IBPS CSA XVI – Corrigendum','https://www.ibps.in/wp-content/uploads/Corrigendum-CRP-CSA_XVI_23.12.2026.pdf','2026-12-23','updates'),
 ('IBPS CSA XVI – Revised vacancies','https://www.ibps.in/wp-content/uploads/Annexure_Corrigendum_23.12.2026.pdf','2026-12-23','updates'),
 ('IBPS CSA XVI – Preliminary exam scores','https://www.ibps.in/index.php/clerical-cadre-xvi/','2026-12-23','results'),
 ('IBPS CSA XVI – Main exam call letter','https://www.ibps.in/index.php/clerical-cadre-xvi/','2026-12-19','admit_card'),
 ('IBPS – Server Administrator, Assistant and Programming Assistant call letter','https://www.ibps.in/index.php/online-exam-call-letter-for-direct-recruitment-of-server-administrator-assistant-programming-assistant-on-regular-basis/','2026-12-21','admit_card'),
 ('IBPS CSA XV – Reserve list provisional allotment','https://www.ibps.in/crp-updates/','2026-12-15','results'),
 ('IBPS RRB XIV – Officer Scale I–III reserve list allotment','https://www.ibps.in/crp-updates/','2026-11-30','results')]:
 add(t,u,'Banking',d,c,source='https://www.ibps.in/crp-updates/')
add('NTA UGC NET December 2026 – Admit card release','https://nta.ac.in/Download/Notice/Notice_20261208114953.pdf','Admission','2026-12-08','admit_card',summary='Notice relates to exams held 14–21 December 2026. It is not a new upcoming exam.',applyUrl='https://ugcnet.nta.nic.in/')
add('BPSC Research Officer Main Examination – Advt 08/2026','https://bpsc.bihar.gov.in/advertisement/','Bihar','2026-12-24','updates')
add('BPSC Integrated 72nd CCE preliminary exam – Important notice','https://bpsc.bihar.gov.in/hi/','Bihar','2026-12-22','updates')
add('BPSC District Art and Culture Officer – Advt 26/2026','https://bpsc.bihar.gov.in/advertisement/','Bihar','2026-12-07','latest_jobs')
add('BPSC Exploration & Excavation Officer – Advt 27/2026','https://bpsc.bihar.gov.in/advertisement/','Bihar','2026-12-07','latest_jobs')
write(DATA/'reviewed.json',rows)
print('Official source checked:',len(rows))
