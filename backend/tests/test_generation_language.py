import json
from types import SimpleNamespace as NS
import httpx
import pytest
from app import ai,localization,models as m
from app.schemas import GenerateInput,QuestionDraft

PROMPT='දශම 10 ද්විමය සංඛ්‍යාවක් ලෙස ලියන්නේ කෙසේද?'
EXPLANATION='ස්ථානීය අගයන් 8 සහ 2 එකතු කළ විට දශම 10 ලැබේ.'


@pytest.mark.parametrize('provider',['groq','ollama'])
def test_sinhala_pair_generation_uses_selected_language_and_preserves_keys(monkeypatch,provider):
    monkeypatch.setattr(ai.settings,'ai_provider',provider)
    monkeypatch.setattr(ai,'local_models',lambda:[{'name':'local-model'}])
    monkeypatch.setattr(ai,'retrieve',lambda *args:[NS(id=7,text='Binary place values are powers of two.')])
    pair={'question':{'prompt':PROMPT,'options':['1010','1001','1100','1110'],'answer':'A','explanation':EXPLANATION},'follow_up':{'prompt':'දශම 12 ද්විමය සංඛ්‍යාවක් ලෙස ලියන්නේ කෙසේද?','options':['1100','1010','1001','1110'],'answer':'A','explanation':'දශම 12 ලබාගැනීමට ස්ථානීය අගයන් 8 සහ 4 එකතු කරන්න.'}}
    def complete(model,messages,schema,*args):
        assert 'only in Sinhala' in messages[0]['content'] and 'English copy' in messages[0]['content']
        return pair
    monkeypatch.setattr(ai.groq_provider,'complete',complete)
    class Client:
        def __init__(self,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,json):
            complete('local-model',json['messages'],json['format'])
            return httpx.Response(200,json={'message':{'content':__import__('json').dumps(pair)}},request=httpx.Request('POST',url))
    monkeypatch.setattr(ai.httpx,'Client',Client)
    first,follow=ai.generate(None,GenerateInput(outcome_id='binary',language='si'),NS(id='binary',text='Binary conversion'),[],'local-model',with_follow_up=True)
    assert first.original_language==follow.original_language=='si'
    assert first.prompt==PROMPT and first.key=={'answer':'A'} and first.sources==[7]
    stored=NS(**first.model_dump())
    shown=localization.display(stored,'si',{})
    assert shown['language']=='si' and shown['language_notice'] is None and shown['options'][0]['text']=='1010'
    english=localization.display(stored,'en',{})
    assert english['language']=='si' and 'original Sinhala' in english['language_notice']


def test_sinhala_generation_rejects_english_fallback():
    draft=QuestionDraft(outcome_id='x',original_language='si',kind='mcq',difficulty='medium',prompt='Which number is binary ten?',options=[{'id':c,'text':str(i)} for i,c in enumerate('ABCD')],key={'answer':'A'},explanation='Use binary place values.')
    with pytest.raises(ai.AISetupError,match='Neither draft was saved'):ai.validate_sinhala_draft(draft)


def test_sinhala_written_numeric_answers_and_technical_elements_are_allowed():
    draft=QuestionDraft(outcome_id='x',original_language='si',kind='short',difficulty='medium',prompt=PROMPT,key={'answer':'1010'},explanation=EXPLANATION,rubric=[{'criterion':'නිවැරදි ද්විමය අගය ලියයි','marks':1,'expected_elements':['1010']}])
    ai.validate_sinhala_draft(draft)


def test_native_sinhala_students_need_question_approval_not_translation(signed,env):
    with env() as db:
        question=db.get(m.Question,1);question.original_language='si';question.prompt=PROMPT;question.explanation=EXPLANATION
        db.get(m.User,1).language='si';db.commit()
    client=signed();shown=client.get('/api/practice/1').json()
    assert shown['language']=='si' and shown['prompt']==PROMPT and shown['language_notice'] is None
    assert not any(key in shown for key in ('key','explanation','rubric'))
    assert client.get('/api/coverage').json()['outcomes'][0]['sinhala'] is True


def test_endpoint_stores_sinhala_pair_atomically_as_drafts(signed,env,monkeypatch):
    monkeypatch.setattr(ai,'require_generation_setup',lambda *args:None)
    def generate(db,request,outcome,*args):
        assert request.language=='si'
        def draft(prompt):return QuestionDraft(outcome_id=outcome.id,original_language='si',kind='mcq',difficulty='medium',prompt=prompt,options=[{'id':c,'text':str(i)} for i,c in enumerate('ABCD')],key={'answer':'A'},explanation=EXPLANATION)
        return draft(PROMPT),draft('දශම 12 ද්විමය සංඛ්‍යාවක් ලෙස ලියන්නේ කෙසේද?')
    monkeypatch.setattr(ai,'generate',generate)
    client=signed(2,'teacher');result=client.post('/api/ai/generate',json={'outcome_id':'3.1-test','language':'si'})
    assert result.status_code==200,result.text
    with env() as db:
        question=db.get(m.Question,result.json()['id']);pair=db.get(m.QuestionSupport,question.id)
        follow=db.get(m.Question,pair.follow_up_id)
        assert question.original_language==follow.original_language=='si' and question.status==follow.status=='draft'
