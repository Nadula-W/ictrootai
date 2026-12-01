import pytest
import json
from pathlib import Path
from app.reference_library import sections,chunks

def test_sections_include_shared_headings_and_do_not_use_syllabus_overview():
    pages=['Competency Level 9.1 overview','Competency Level 9.1\nCompetency Level 9.2\nShared explanation','Continuation','Competency 9.3: Next topic','References\nUnrelated bibliography']
    assert sections(pages,2)=={'9.1':(2,3),'9.2':(2,3),'9.3':(4,4)}

def test_duplicate_detailed_header_requires_review():
    with pytest.raises(ValueError):sections(['Competency Level 1.1','Competency Level 1.1'],1)

def test_chunks_preserve_code_spacing_and_skip_empty_image_pages():
    text='Reading material\nfor digit in values:\n    print(digit)\n'+'Original explanatory source text. '*60
    result=list(chunks(text))
    assert '    print(digit)' in result[0]
    assert len(result)>1 and all(len(chunk)<=1200 for chunk in result)
    assert list(chunks('   '))==[]

def test_manifest_maps_every_catalogued_outcome_to_official_detailed_sources():
    root=Path(__file__).resolve().parents[2]
    manifest=json.loads((root/'curriculum/reference-library-manifest.json').read_text(encoding='utf-8'))
    source_ids={o['id'] for path in (root/'curriculum/reviewed').glob('units-*.json') for unit in json.loads(path.read_text(encoding='utf-8'))['units'] for level in unit['levels'] for o in level['outcomes']}
    mapped={oid for level in manifest['levels'] for oid in level['outcome_ids']}
    assert mapped==source_ids and len(mapped)==368
    assert len(manifest['levels'])==82
    for level in manifest['levels']:
        assert level['references']
        for reference in level['references']:
            assert reference['source'] in manifest['sources']
            assert reference['pages'][0]<=reference['pages'][1]

def test_library_install_is_resumable_and_preserves_teacher_notes(env,monkeypatch,tmp_path):
    from app import reference_library as lib,models as m,ai
    from app.config import settings
    from sqlalchemy import select
    import httpx
    monkeypatch.setattr(lib,'ROOT',tmp_path)
    monkeypatch.setattr(ai,'local_models',lambda:[{'name':settings.embedding_model}])
    calls=[]
    class Client:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,json):
            calls.append(json['input'])
            return httpx.Response(200,json={'embeddings':[[.1,.2] for _ in json['input']]},request=httpx.Request('POST',url))
    monkeypatch.setattr(lib.httpx,'Client',Client)
    entries=[{'level':'3.1','source_key':'grade12-guide','page':87,'chunk':0,'text':'Official source text with enough explanatory material to index faithfully.','source':'https://nie.lk/reference#page=87'}]
    with env() as db:
        db.get(m.Outcome,'3.1-test').catalogued=True
        db.add(m.Resource(outcome_id='3.1-test',title='Teacher original',source='Original notes',text='Private teacher note',reviewed=False))
        db.commit()
        assert lib.install(db,entries,{})==[]
        assert lib.install(db,entries,{})==[]
        assert len(calls)==1
        rows=db.scalars(select(m.Resource)).all()
        assert len(rows)==2
        original=next(row for row in rows if row.title=='Teacher original')
        assert original.text=='Private teacher note' and original.reviewed is False

def test_shared_sources_are_loaded_by_outcome_without_exposing_vectors(env,signed):
    from app import models as m
    with env() as db:
        db.add(m.Resource(outcome_id='3.1-test',title='ICTRoot shared NIE library v1 · 3.1',source='https://nie.lk/source#page=87',text='Official teaching material',reviewed=True,embedding=[.1,.2],embedding_model='embeddinggemma'))
        db.commit()
    c=signed(2,'teacher')
    assert c.get('/api/admin/resources').json()==[]
    rows=c.get('/api/admin/resources?outcome_id=3.1-test').json()
    assert len(rows)==1 and rows[0]['indexed'] is True
    assert 'embedding' not in rows[0]
    assert c.get('/api/admin/resources?offset=-1').status_code==422
    signed();assert c.get('/api/admin/resources?outcome_id=3.1-test').status_code==403
