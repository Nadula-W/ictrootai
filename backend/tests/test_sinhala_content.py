from uuid import uuid4
from app import models as m

PROMPT='දශම දහතුන නිරූපණය කරන ද්විමය සංඛ්‍යාව කුමක්ද?'
EXPLANATION='දහතුන යනු අට, හතර සහ එක යන ස්ථානීය අගයන්ගේ එකතුවයි.'

def translated(env,reviewed=True):
    with env() as db:
        db.get(m.User,1).language='si';db.get(m.User,2).language='si'
        db.add(m.Translation(question_id=1,language='si',reviewed=reviewed,content={'prompt':PROMPT,'options':[{'id':k,'text':v} for k,v in zip('ABCD',['1110','1101','1100','1111'])],'feedback_explanation':EXPLANATION}));db.commit()

def test_preference_defaults_apply_to_attempt_and_submitted_feedback(signed,env):
    translated(env);client=signed();tid=client.post('/api/assessments/1/start').json()['id']
    q=client.get(f'/api/attempts/{tid}').json()['questions'][0]
    assert q['language']=='si' and q['prompt']==PROMPT and 'explanation' not in q
    assert EXPLANATION not in str(q)
    client.put(f'/api/attempts/{tid}/answers/1',json={'value':'A'})
    assert client.post(f'/api/attempts/{tid}/submit').status_code==200
    item=client.get(f'/api/attempts/{tid}/results').json()['items'][0]
    assert item['prompt']==PROMPT and item['explanation']==EXPLANATION and item['correct_answer']=='1101'
    assert item['answer_text']=='1110'
    assert item['key']=={'answer':'B'}

def test_staff_keeps_english_for_authoring_with_sinhala_display(signed,env):
    translated(env);q=signed(2,'teacher').get('/api/questions').json()[0]
    assert q['prompt']=='Which number is binary thirteen?'
    assert q['display']['prompt']==PROMPT and q['display']['language']=='si'
    assert q['display']['explanation']==EXPLANATION
    assert q['display']['answer_text']=='1101'
    assert q['explanation']=='8 plus 4 plus 1 equals 13.'

def test_unreviewed_sinhala_is_not_shown_to_students(signed,env):
    translated(env,False);client=signed()
    q=client.get('/api/practice/1').json()
    assert q['language']=='en' and PROMPT not in str(q) and q['language_notice']
    assert EXPLANATION not in str(q)
    teacher=signed(2,'teacher').get('/api/questions').json()[0]
    assert teacher['display']['prompt']==PROMPT and teacher['display']['needs_review'] is True
    assert teacher['display']['language_notice']
    assert teacher['display']['explanation']==EXPLANATION
    assert 'review required' in teacher['display']['language_notice']

def test_practice_feedback_uses_reviewed_sinhala_and_remains_private(signed,env):
    translated(env);client=signed()
    result=client.post('/api/practice/1/submit',json={'request_id':str(uuid4()),'value':'A'})
    assert result.status_code==200,result.text
    assert result.json()['explanation']==EXPLANATION and result.json()['correct_answer_text']=='1101'
    pid=result.json()['id'];assert client.get(f'/api/practice/answers/{pid}').json()['explanation']==EXPLANATION
    signed(5,'student');assert client.get(f'/api/practice/answers/{pid}').status_code==404

def test_translation_edits_reset_review_and_keep_technical_values(signed,env):
    translated(env);client=signed(2,'teacher')
    data={'prompt':PROMPT,'options':[{'id':k,'text':v} for k,v in zip('ABCD',['1110','1101','1100','1111'])],'explanation':EXPLANATION}
    assert client.put('/api/questions/1/translation',json=data).status_code==200
    assert client.get('/api/questions/1/translation').json()['reviewed'] is False
    assert client.post('/api/questions/1/translation/review',json={'decision':'approved','reason':'Sinhala wording and numerical options checked'}).status_code==200
    assert client.get('/api/questions/1/translation').json()['reviewed'] is True
    data['options'][0]['text']='1111'
    assert client.put('/api/questions/1/translation',json=data).status_code==422

def test_shared_approved_questions_can_be_translated_without_modifying_originals(signed,env):
    with env() as db:db.get(m.Question,1).author_id=None;db.commit()
    client=signed(4,'teacher')
    assert client.get('/api/questions/1/translation').status_code==200
    assert client.put('/api/questions/1/translation',json={'prompt':PROMPT,'options':[{'id':k,'text':v} for k,v in zip('ABCD',['1110','1101','1100','1111'])]}).status_code==200
    with env() as db:assert db.get(m.Question,1).prompt=='Which number is binary thirteen?'
