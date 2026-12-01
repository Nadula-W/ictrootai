from datetime import datetime,timezone
from uuid import uuid4
import pytest
from sqlalchemy import select,func
from app import models as m
from app.learning_support import Origin,ancestors,teaching_summary
from test_assessment_tools import add_question,add_outcome


def setup_questions(env):
    with env() as db:
        add_question(db,2);add_question(db,3)
        db.get(m.Question,2).prompt=db.get(m.Question,1).prompt.upper()+'   '
        db.add(m.QuestionSupport(question_id=1,follow_up_id=3,skill='Binary place values',teaching_note='Start from the right at two to the power zero, then add the place values with a one.',teacher_id=2))
        db.commit()

def wrong(client):
    r=client.post('/api/practice/1/submit',json={'value':'A','request_id':str(uuid4())})
    assert r.status_code==200,r.text
    return r.json()['id']

def test_recheck_teaches_then_tests_distinct_question_without_key(signed,env):
    setup_questions(env);client=signed();pid=wrong(client)
    origin={'source_question_id':1,'source_practice_id':pid}
    response=client.get('/api/practice/recheck',params=origin)
    assert response.status_code==200,response.text
    lesson=response.json();assert lesson['targeted'] and lesson['question']['id']==3
    assert lesson['teaching_note'].startswith('Start from the right')
    assert set(lesson['question']['options'][0])=={'id','text'}
    assert not any(key in lesson['question'] for key in ('key','rubric','explanation','sources'))
    request={**origin,'value':'B','request_id':str(uuid4())}
    result=client.post('/api/practice/3/submit',json=request)
    assert result.status_code==200,result.text
    assert result.json()['score']==1
    assert client.post('/api/practice/3/submit',json=request).json()==result.json()
    assert client.post('/api/practice/3/submit',json={k:v for k,v in request.items() if not k.startswith('source_')}).status_code==409
    with env() as db:
        row=db.get(m.RemediationCheck,result.json()['id'])
        assert row.source_practice_id==pid and row.source_question_id==1
        assert db.scalar(select(func.count()).select_from(m.RemediationCheck))==1
    # The duplicate prompt and already submitted follow-up cannot be re-used.
    assert client.get('/api/practice/recheck',params=origin).json()['question'] is None

def test_recheck_rejects_other_learners_pending_and_unsubmitted_origins(signed,env):
    setup_questions(env);client=signed();pid=wrong(client)
    signed(5,'student')
    assert client.get('/api/practice/recheck',params={'source_question_id':1,'source_practice_id':pid}).status_code==404
    signed()
    with env() as db:
        db.add(m.Attempt(id=91,assessment_id=1,student_id=1,submitted=False));db.flush()
        db.add(m.Answer(attempt_id=91,question_id=1,value='A',score=0));db.commit()
    params={'source_question_id':1,'source_attempt_id':91}
    assert client.get('/api/practice/recheck',params=params).status_code==404
    with env() as db:
        db.get(m.Attempt,91).submitted=True;db.get(m.Answer,(91,1)).score=None;db.commit()
    assert client.get('/api/practice/recheck',params=params).status_code==409
    with env() as db:db.get(m.Answer,(91,1)).score=0;db.commit()
    assert client.get('/api/practice/recheck',params=params).status_code==200

def test_logical_number_recheck_uses_new_values_and_deterministic_marking(signed,env):
    with env() as db:
        for qid,value in [(6,13),(7,5)]:
            db.add(m.Question(id=qid,outcome_id='3.1-test',kind='number',difficulty='easy',prompt=f'Convert decimal {value} to binary.',options=[],key={'answer':bin(value)[2:],'base':2},explanation='Sum the place values from right to left.',status='approved',author_id=2,sources=[],rubric=[]))
        db.commit()
    client=signed(2,'teacher')
    assert client.put('/api/questions/6/support',json={'follow_up_id':7,'skill':'Binary place values','teaching_note':'Work from powers of two, subtract each chosen value and check the sum.'}).status_code==200
    signed();response=client.post('/api/practice/6/submit',json={'value':'1110','request_id':str(uuid4())})
    assert response.json()['score']==0
    origin={'source_question_id':6,'source_practice_id':response.json()['id']}
    lesson=client.get('/api/practice/recheck',params=origin).json()
    assert lesson['question']['id']==7 and lesson['targeted']
    assert 'key' not in lesson['question']
    result=client.post('/api/practice/7/submit',json={**origin,'value':'101','request_id':str(uuid4())})
    assert result.status_code==200,result.text
    assert result.json()['score']==1

def test_support_requires_approved_distinct_same_skill_questions_and_teacher(signed,env):
    setup_questions(env);client=signed(2,'teacher')
    data={'follow_up_id':2,'skill':'Binary place values','teaching_note':'Teach place values with a worked contrasting example.'}
    assert client.put('/api/questions/1/support',json=data).status_code==422
    assert client.put('/api/questions/1/support',json={**data,'follow_up_id':1}).status_code==422
    assert client.put('/api/questions/1/support',json={**data,'follow_up_id':3}).status_code==200
    signed(4,'teacher')
    assert client.put('/api/questions/1/support',json={**data,'follow_up_id':3}).status_code==403
    signed()
    assert client.get('/api/questions/1/support').status_code==403

def test_teacher_prerequisites_are_scoped_acyclic_and_removable(signed,env):
    with env() as db:
        add_outcome(db,'second');add_outcome(db,'third');db.commit()
    client=signed(2,'teacher')
    a={'outcome_id':'second','prerequisite_id':'3.1-test','reason':'Place values are needed before conversion.'}
    b={'outcome_id':'third','prerequisite_id':'second','reason':'Practise the first conversion method.'}
    assert client.put('/api/teaching/prerequisites',json=a).status_code==200
    assert client.put('/api/teaching/prerequisites',json=b).status_code==200
    assert client.put('/api/teaching/prerequisites',json={**a,'outcome_id':'3.1-test','prerequisite_id':'third'}).status_code==422
    signed(4,'teacher');assert client.get('/api/teaching/prerequisites').json()==[]
    assert client.request('DELETE','/api/teaching/prerequisites',json=a).status_code==404
    signed(2,'teacher');assert client.request('DELETE','/api/teaching/prerequisites',json=a).status_code==200

def test_teaching_plan_is_class_owned_and_excludes_pending_from_accuracy(signed,env):
    setup_questions(env);client=signed();pid=wrong(client)
    origin={'source_question_id':1,'source_practice_id':pid}
    r=client.post('/api/practice/3/submit',json={**origin,'value':'B','request_id':str(uuid4())})
    assert r.status_code==200
    signed(2,'teacher')
    report=client.get('/api/classes/1/teaching-plan').json()
    topic=report['outcomes'][0]
    assert topic['accuracy']==50 and topic['correct_rechecks']==1 and topic['rechecks']==1
    assert topic['needs_support']==1 and topic['insufficient_evidence']==1
    assert client.get('/api/classes/1/teaching-plan?student_id=5').status_code==404
    signed(4,'teacher');assert client.get('/api/classes/1/teaching-plan').status_code==404
    signed();assert client.get('/api/classes/1/teaching-plan').status_code==403

@pytest.mark.parametrize('data',[{'source_question_id':1},{'source_attempt_id':1},{'source_question_id':1,'source_attempt_id':1,'source_practice_id':1}])
def test_recheck_origin_is_complete(data):
    with pytest.raises(ValueError):Origin(**data)

def test_prerequisite_summary_keeps_unknown_evidence_and_rechecks_tentative():
    edges={'next':['second'],'second':['first']}
    assert ancestors(edges,'next')=={'second','first'}
    row={'outcome_id':'first','student_id':1,'score':None,'created':datetime.now(timezone.utc),'question_id':1,'kind':'short','options':[],'value':'private'}
    report=teaching_summary([row],[1],{'first':'First skill'},[],edges,'next')
    assert report['readiness']=='Collect prerequisite evidence first'
    assert all(t['accuracy'] is None and t['needs_support']==0 and t['insufficient_evidence']==1 for t in report['outcomes'])
    assert report['outcomes'][0]['pending']+report['outcomes'][1]['pending']==1
    assert teaching_summary([],[],{},[],edges,'next')['readiness']=='No learners in this report yet'
