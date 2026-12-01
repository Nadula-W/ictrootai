from uuid import uuid4
from sqlalchemy import select,func
from app import ai,models as m
from app.schemas import QuestionDraft
from test_generation_readiness import resource,OUTCOME

def generate_pair(client,env,monkeypatch):
    rid=resource(env)
    first=QuestionDraft(outcome_id=OUTCOME,kind='mcq',difficulty='medium',prompt='Which binary number is decimal three?',options=[{'id':k,'text':v} for k,v in zip('ABCD',['11','10','01','00'])],key={'answer':'A'},explanation='Three is two plus one. Start place values at one on the right.',sources=[rid])
    second=QuestionDraft.model_validate({**first.model_dump(),'prompt':'Which binary number is decimal five?','options':[{'id':k,'text':v} for k,v in zip('ABCD',['101','100','110','111'])]})
    monkeypatch.setattr(ai,'require_generation_setup',lambda *_:None)
    monkeypatch.setattr(ai,'generate',lambda *args:(first,second))
    result=client.post('/api/ai/generate',json={'outcome_id':OUTCOME})
    assert result.status_code==200,result.text
    return result.json(),rid

def test_automatic_pair_is_draft_reserved_and_approved_atomically(signed,env,monkeypatch):
    client=signed(2,'teacher');pair,rid=generate_pair(client,env,monkeypatch)
    qid,fid=pair['id'],pair['follow_up_id']
    with env() as db:
        assert db.get(m.Question,qid).status==db.get(m.Question,fid).status=='draft'
        assert db.get(m.QuestionSupport,qid).auto_generated
    bank=client.get('/api/questions').json();q=next(q for q in bank if q['id']==qid)
    assert q['follow_up']['id']==fid and next(q for q in bank if q['id']==fid)['is_follow_up']
    # A bad second source cannot leave the first question approved.
    with env() as db:db.get(m.Question,fid).sources=[999999];db.commit()
    request={'decision':'approved','reason':'Both questions and their sources checked'}
    assert client.post(f'/api/questions/{qid}/review-pair',json=request).status_code==422
    with env() as db:
        assert db.get(m.Question,qid).status=='draft'
        db.get(m.Question,fid).sources=[rid];db.commit()
    assert client.post(f'/api/questions/{qid}/review-pair',json=request).status_code==200
    preview=client.post('/api/assessments/preview',json={'count':1,'outcome_ids':[OUTCOME]}).json()
    assert fid not in preview['question_ids']
    assert client.post('/api/assessments',json={'title':'Reserved follow-up','class_id':1,'duration':10,'question_ids':[fid]}).status_code==422
    signed()
    assert fid not in [q['id'] for q in client.get('/api/practice').json()['questions']]
    assert client.post(f'/api/practice/{fid}/submit',json={'value':'A','request_id':str(uuid4())}).status_code==422
    response=client.post(f'/api/practice/{qid}/submit',json={'value':'B','request_id':str(uuid4())}).json()
    lesson=client.get('/api/practice/recheck',params={'source_question_id':qid,'source_practice_id':response['id']}).json()
    assert lesson['question']['id']==fid and lesson['targeted']
    assert 'key' not in lesson['question']

def test_generated_pair_cannot_be_reviewed_by_another_teacher(signed,env,monkeypatch):
    client=signed(2,'teacher');pair,_=generate_pair(client,env,monkeypatch)
    signed(4,'teacher')
    assert client.post(f"/api/questions/{pair['id']}/review-pair",json={'decision':'approved','reason':'Not my private drafts'}).status_code==404
    assert all(q['id']!=pair['id'] for q in client.get('/api/questions').json())

def test_invalid_follow_up_does_not_leave_a_partial_main_draft(signed,env,monkeypatch):
    client=signed(2,'teacher');pair,_=generate_pair(client,env,monkeypatch)
    with env() as db:
        before=db.scalar(select(func.count()).select_from(m.Question))
        row=db.get(m.Question,pair['id'])
        draft=QuestionDraft.model_validate({key:getattr(row,key) for key in QuestionDraft.model_fields})
    monkeypatch.setattr(ai,'generate',lambda *_:(draft,draft))
    response=client.post('/api/ai/generate',json={'outcome_id':OUTCOME})
    assert response.status_code==503
    with env() as db:assert db.scalar(select(func.count()).select_from(m.Question))==before
