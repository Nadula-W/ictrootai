"""Reviewed display translations; identifiers and marking keys stay canonical."""
from sqlalchemy import select
from . import models as m

NOTICE='Reviewed Sinhala translation unavailable or invalid. Showing original English.'

def valid_display(q,content):
    prompt=content.get('prompt');options=content.get('options',[])
    return isinstance(prompt,str) and 5<=len(prompt)<=10000 and bool(prompt.strip()) and isinstance(options,list) and len(options)==len(q.options) and all(isinstance(o,dict) and o.get('id')==original['id'] and isinstance(o.get('text'),str) and 1<=len(o['text'])<=1000 and bool(o['text'].strip()) for o,original in zip(options,q.options))

def reviewed_content(db,q,language):
    if language==getattr(q,'original_language','en'):return {}
    tr=db.scalar(select(m.Translation).where(m.Translation.question_id==q.id,m.Translation.language==language,m.Translation.reviewed==True))
    content=tr.content if tr and isinstance(tr.content,dict) else {}
    return content if valid_display(q,content) else {}

def display(q,language,content):
    original=getattr(q,'original_language','en')
    notice=NOTICE if original=='en' else 'Reviewed English translation unavailable or invalid. Showing original Sinhala.'
    result={'prompt':q.prompt,'options':[{'id':o['id'],'text':o['text']} for o in q.options],'language':original,'language_notice':notice if language!=original else None}
    if language!=original and valid_display(q,content):
        result.update(prompt=content['prompt'],options=[{'id':o['id'],'text':o['text']} for o in content['options']],language=language,language_notice=None)
    return result

def explanation(q,language,content):
    text=content.get('feedback_explanation') if language!=getattr(q,'original_language','en') else None
    return text if isinstance(text,str) and 5<=len(text)<=10000 and text.strip() else q.explanation
