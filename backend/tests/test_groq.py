import json
from types import SimpleNamespace as NS
import httpx
import pytest
from pydantic import SecretStr
from app import ai, groq_provider as groq
from app.schemas import GenerateInput


@pytest.fixture(autouse=True)
def provider(monkeypatch):
    monkeypatch.setattr(ai.settings,'ai_provider','groq')
    monkeypatch.setattr(ai.settings,'groq_api_key',SecretStr('test-private-key'))
    monkeypatch.setattr(ai,'local_models',lambda:pytest.fail('Groq must not contact Ollama'))
    monkeypatch.setattr(ai,'embed',lambda text:pytest.fail('Groq must not create local embeddings'))


def transport(monkeypatch,status=200,body=None,headers=None):
    calls=[]
    class Client:
        def __init__(self,**options):
            assert options['trust_env'] is False and options['follow_redirects'] is False
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,**kwargs):
            assert url==groq.ENDPOINT and url.startswith('https://api.groq.com/')
            calls.append(kwargs)
            return httpx.Response(status,json=body,headers=headers or {})
    monkeypatch.setattr(groq.httpx,'Client',Client)
    return calls


def mcq(prompt='Convert decimal 10 to binary.'):
    return {'prompt':prompt,'options':['1010','1001','1100','1110'],'answer':'A','explanation':'Use place values 8 and 2: 10 = 8 + 2, so 1010.'}


def response(content):return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(content)}}]}


def test_pair_uses_strict_schema_and_trusted_metadata(monkeypatch):
    calls=transport(monkeypatch,body=response({'question':mcq(),'follow_up':mcq('Convert decimal 12 to binary.')}))
    resource=NS(id=7,reviewed=True,text='Binary place values are powers of two.')
    request=GenerateInput(outcome_id='binary')
    first,follow=ai.generate(None,request,NS(id='binary',text='Converts decimal to binary'),[resource],groq.MODELS[0],with_follow_up=True)
    assert first.prompt!=follow.prompt and first.sources==follow.sources==[7]
    assert first.outcome_id=='binary' and first.key=={'answer':'A'}
    payload=calls[0]['json']
    assert len(calls)==1 and payload['response_format']['json_schema']['strict'] is True
    assert payload['include_reasoning'] is False and 'reasoning_format' not in payload
    assert payload['max_completion_tokens']<=4096
    assert calls[0]['headers']['Authorization']=='Bearer test-private-key'
    def closed(schema):
        if isinstance(schema,dict):
            if schema.get('type')=='object':
                assert schema['additionalProperties'] is False
                assert set(schema['required'])==set(schema['properties'])
            for value in schema.values():closed(value)
        elif isinstance(schema,list):
            for value in schema:closed(value)
    closed(payload['response_format']['json_schema']['schema'])
    assert 'test-private-key' not in json.dumps(payload)


def test_written_question_has_teacher_rubric(monkeypatch):
    body={'prompt':'Explain how an OS manages memory.','answer':'The OS allocates and protects memory.','explanation':'Memory management assigns space to each process.','rubric':[{'criterion':'Explains allocation and protection','marks':2,'expected_elements':['allocation','protection']}]}
    transport(monkeypatch,body=response(body))
    draft=ai.generate(None,GenerateInput(outcome_id='os',kind='short'),NS(id='os',text='Operating systems'),[NS(id=4,reviewed=True,text='An OS allocates and protects memory.')],groq.MODELS[0])
    assert draft.rubric[0]['marks']==2 and draft.key['answer']==body['answer']


@pytest.mark.parametrize('status,code',[(401,'groq_auth'),(403,'groq_auth'),(429,'groq_rate_limit'),(400,'groq_response_rejected'),(500,'groq_unavailable'),(302,'groq_unavailable')])
def test_errors_are_safe_and_never_retry(monkeypatch,status,code):
    calls=transport(monkeypatch,status,{'error':'test-private-key confidential provider body'},{'Retry-After':'12'})
    with pytest.raises(groq.GroqError) as error:groq.complete(groq.MODELS[0],[],{},1280)
    assert error.value.code==code and len(calls)==1
    assert 'test-private-key' not in str(error.value) and 'confidential' not in str(error.value)
    if status==429:assert error.value.status==429 and error.value.retry_after==12


@pytest.mark.parametrize('body',[
    {},{'choices':[{'finish_reason':'length','message':{'content':'{}'}}]},
    {'choices':[{'finish_reason':'stop','message':{'content':'not json'}}]},
    {'choices':[{'finish_reason':'stop','message':{'refusal':'refused','content':'{}'}}]},
])
def test_incomplete_responses_rejected(monkeypatch,body):
    transport(monkeypatch,body=body)
    with pytest.raises(groq.GroqError):groq.complete(groq.MODELS[0],[],{},1280)


def test_key_missing_stops_before_network(monkeypatch):
    monkeypatch.setattr(ai.settings,'groq_api_key',SecretStr(''))
    monkeypatch.setattr(groq.httpx,'Client',lambda **kw:pytest.fail('No request without key'))
    with pytest.raises(ai.AISetupError,match='GROQ_API_KEY'):ai.require_generation_setup(None,[])


def test_provider_models_do_not_reuse_ollama_setting():
    class DB:
        def get(self,model,key):
            assert key=='groq_model'
            return None
    assert ai.model_name(DB())==groq.MODELS[0]


def test_retrieval_excludes_unreviewed_deduplicates_and_bounds():
    resources=[NS(id=1,reviewed=False,text='Secret unreviewed binary'),NS(id=2,reviewed=True,text='Binary place values.'),NS(id=3,reviewed=True,text='Binary place values.'),NS(id=4,reviewed=True,text='Binary '+('place value '*1000))]
    selected=ai.retrieve(resources,'binary')
    assert 1 not in [r.id for r in selected]
    assert len(selected)<=3 and sum(len(r.text) for r in selected)<=6400
    assert len({r.text for r in selected})==len(selected)


def test_repeated_followup_is_rejected(monkeypatch):
    transport(monkeypatch,body=response({'question':mcq(),'follow_up':mcq()}))
    with pytest.raises(ValueError,match='different prompt'):
        ai.generate(None,GenerateInput(outcome_id='binary'),NS(id='binary',text='binary'),[NS(id=7,reviewed=True,text='Binary numbers use base two.')],groq.MODELS[0],with_follow_up=True)


def test_endpoint_rate_limit_preserves_status_and_code(signed,monkeypatch):
    monkeypatch.setattr(ai,'require_generation_setup',lambda *args:None)
    def limited(*args):raise ai.AISetupError('groq_rate_limit','Groq usage limit reached.',429,45)
    monkeypatch.setattr(ai,'generate',limited)
    result=signed(2,'teacher').post('/api/ai/generate',json={'outcome_id':'3.1-test'})
    assert result.status_code==429 and result.headers['Retry-After']=='45'
    assert result.json()['error_code']=='groq_rate_limit'


@pytest.mark.parametrize('failure',[httpx.ReadTimeout('private transport detail'),httpx.ConnectError('private transport detail')])
def test_transport_errors_are_sanitized(monkeypatch,failure):
    class Client:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,*args,**kwargs):raise failure
    monkeypatch.setattr(groq.httpx,'Client',Client)
    with pytest.raises(groq.GroqError) as error:groq.complete(groq.MODELS[0],[],{},1280)
    assert 'private transport detail' not in str(error.value)


def test_models_reject_unsupported_destination_before_request(monkeypatch):
    monkeypatch.setattr(groq.httpx,'Client',lambda **kw:pytest.fail('Unsupported model must not be sent'))
    with pytest.raises(groq.GroqError):groq.complete('https://other-provider.invalid',[],{},1280)


def test_readiness_uses_only_selected_outcome_reviewed_text(signed,env):
    from app import models as m
    with env() as db:
        db.add(m.Resource(outcome_id='3.1-test',title='Checked binary',source='Teacher source',text='Binary numbers use base two.',reviewed=True))
        db.commit()
    client=signed(2,'teacher')
    status=client.get('/api/ai/readiness?outcome_id=3.1-test').json()
    assert status['ready'] and status['provider']=='groq' and status['indexed_resources']==0
    assert 'Connection is checked during generation' in status['message']
    model=client.get('/api/admin/ai').json()
    assert model['configured'] and model['connected'] is False
    assert 'test-private-key' not in json.dumps(model)
    assert client.post('/api/admin/resources/1/index').status_code==409
