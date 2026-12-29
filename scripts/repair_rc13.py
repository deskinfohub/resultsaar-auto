"""Conservative title-based classification and future publication-date quarantine."""
import re

def repair(row, now):
 r=dict(row); t=r.get('title',''); d=r.get('publishedDate','')
 if d and d>now:
  r['dateReviewOriginal']=d; r['publishedDate']=''
 if r.get('category')=='updates' and r.get('evidence') in ('official_index','accessed'):
  if re.match(r'^advt\.?\s*(?:no\.?\s*)?\d+[^:]*:\s*for selection (?:to|of)\b',t,re.I):
   r['category']='latest_jobs';r['classificationReview']='Explicit advertisement for selection in title'
  elif re.search(r'\b(?:e[- ]?admit[- ]?card|hall ticket|city intimation)\b',t,re.I) and not re.search(r'cancel|correction|invalid|rejection',t,re.I):
   r['category']='admit_card';r['classificationReview']='Explicit admit card in title'
 # Avoid mislabeling rejection, verification, revised-vacancy and skill-test notices as new recruitment.
 if r.get('category')=='latest_jobs' and r.get('evidence')!='reviewed':
  if re.search(r'\b(?:rejection lists?|rejected candidates?|invalid applications|fake news|modification window|reserve list|proforma for submitting requisitions|declaration of final recruitment|tentative vacancy|final vacancies|extension in receiving date|change of recruitment cent(?:er|re)|selection panel|one time registration|document(?:s)? verification|tentative EQ accept list|updated final vacancies|physical measurement|typing test|skill test|shorthand test|requisition proforma)\b',t,re.I):
   r['category']='updates';r['classificationReview']='Lifecycle/update notice, not a fresh vacancy'
 return r
