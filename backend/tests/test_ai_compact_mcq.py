from types import SimpleNamespace
import json as jsonlib
import httpx
import pytest
from app import ai
from app.schemas import GenerateInput


def run(monkeypatch, content, *, count=4, done_reason='stop', reference=None, paired=False):
    model=ai.settings.ollama_model
    monkeypatch.setattr(ai,'local_models',lambda:[{'name':model}])
    monkeypatch.setattr(ai,'retrieve',lambda *_:[SimpleNamespace(id=21,text='Reviewed binary place values.')])
    payloads=[]
    class Client:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,json):
            payloads.append(json)
            return httpx.Response(200,json={'done_reason':done_reason,'message':{'content':jsonlib.dumps(content)}},request=httpx.Request('POST',url))
    monkeypatch.setattr(ai.httpx,'Client',Client)
    draft=ai.generate(None,GenerateInput(outcome_id='official',option_count=count),SimpleNamespace(id='official',text='Convert decimal to binary.'),[],model,reference,paired)
    return draft,payloads[0]


@pytest.mark.parametrize('count',[4,5])
def test_compact_mcq_assembles_server_metadata_and_grounding(monkeypatch,count):
    draft,payload=run(monkeypatch,{'prompt':'Which is decimal three in binary?','options':['11','10','01','00','100'][:count],'answer':'A','explanation':'Three is two plus one.'},count=count)
    assert draft.outcome_id=='official' and draft.kind=='mcq' and draft.difficulty=='medium'
    assert [o.id for o in draft.options]==list('ABCDE'[:count])
    assert draft.key=={'answer':'A'} and draft.sources==[21] and draft.rubric==[]
    assert set(payload['format']['properties'])=={'prompt','options','answer','explanation'}
    assert payload['format']['properties']['answer']['enum']==list('ABCDE'[:count])
    assert payload['format']['properties']['options']['minItems']==count
    assert payload['format']['properties']['options']['maxItems']==count
    assert payload['options']['num_predict']==640 and payload['think'] is False
    assert 'Reviewed binary place values.' in payload['messages'][1]['content']
    assert 'compact JSON' in payload['messages'][0]['content']


@pytest.mark.parametrize('change',[
    {'answer':'E'}, {'options':['11','10','01']}, {'options':['11','10','01','00','100']},
    {'options':['','10','01','00']}, {'outcome_id':'spoofed'},
])
def test_invalid_compact_mcq_is_rejected(monkeypatch,change):
    with pytest.raises(ValueError):
        run(monkeypatch,{'prompt':'Which is decimal three in binary?','options':['11','10','01','00'],'answer':'A','explanation':'Three is two plus one.',**change})


def test_truncated_response_is_never_accepted_as_draft(monkeypatch):
    with pytest.raises(ai.AISetupError,match='No draft was saved') as captured:
        run(monkeypatch,{},done_reason='length')
    assert captured.value.code=='generation_incomplete'

def test_variant_uses_teacher_reference_and_rejects_same_prompt(monkeypatch):
    content={'prompt':'Which is decimal three in binary?','options':['11','10','01','00'],'answer':'A','explanation':'Three is two plus one.'}
    _,payload=run(monkeypatch,content,reference='Which is decimal five in binary?')
    assert 'same reasoning skill' in payload['messages'][0]['content']
    assert 'Which is decimal five in binary?' in payload['messages'][0]['content']
    with pytest.raises(ValueError,match='different prompt'):
        run(monkeypatch,content,reference='WHICH is decimal three in binary?   ')

def test_main_and_follow_up_share_one_inference_and_validate_both(monkeypatch):
    main={'prompt':'Which is decimal three in binary?','options':['11','10','01','00'],'answer':'A','explanation':'Three is two plus one.'}
    follow={**main,'prompt':'Which is decimal five in binary?','options':['101','100','110','111']}
    (first,second),payload=run(monkeypatch,{'question':main,'follow_up':follow},paired=True)
    assert first.prompt!=second.prompt and first.sources==second.sources==[21]
    assert payload['options']['num_predict']==1280
    assert set(payload['format']['properties'])=={'question','follow_up'}
    for invalid in [main,{**follow,'answer':'E'}]:
        with pytest.raises(ValueError):run(monkeypatch,{'question':main,'follow_up':invalid},paired=True)
