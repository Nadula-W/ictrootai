"""Install a shared, source-linked NIE reference library; no LLM-authored notes.

Official PDFs and extracted text stay in ignored backups/reference-library.
Review means publisher/source fidelity and competency mapping, not question
approval. Teachers must still check generated answers and source context.
"""
import argparse
import hashlib
import json
import re
import math
from pathlib import Path
import httpx
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import defer
from .curriculum_catalogue import ROOT,load_catalogue

SOURCES={
 'grade12-guide':{'url':'https://nie.lk/pdffiles/tg/eGr12TG%20ICT.pdf','sha256':'b82126f40f8bd89734dae9da1364703bc07a9e9352239154577c26176b280a91','first_page':43},
 'grade13-guide':{'url':'https://nie.lk/pdffiles/tg/eGr13TG%20ICT.pdf','sha256':'04f7497f7ab36edbf692fe33d0a60c77f643b3c5b482d7566eb34dc4baadb014','first_page':68},
 'grade13-resource':{'url':'https://nie.lk/pdffiles/other/eOMAL%20ICT%20Resource%20book.pdf','sha256':'ee7ba4a1a0c2371644d707262e13c5738b4d93f97f7b748a135fdb801a3041ef','first_page':8},
}
HEADER=re.compile(r'Competency\s+(?:Level\s*)?[:\-]?\s*(\d{1,2}\.\d{1,2})\b',re.I)

def sections(pages,first_page):
    headings=[]
    for index,text in enumerate(pages,1):
        if index<first_page:continue
        codes=list(dict.fromkeys(HEADER.findall(text)))
        if codes:headings.append((index,codes))
    result={}
    for position,(start,codes) in enumerate(headings):
        end=headings[position+1][0]-1 if position+1<len(headings) else len(pages)
        if position+1==len(headings):
            for index in range(start,len(pages)):
                if re.search(r'(?m)^\s*(?:References|REFERENCES|Glossary|GLOSSARY|11\.0\s*School|12\.0\s*Assessment)\s*',pages[index]):
                    end=index;break
        for code in codes:
            if code in result:raise ValueError('Repeated detailed competency header: '+code)
            result[code]=(start,end)
    return result

def chunks(text):
    # Preserve line breaks/indentation in source code and examples.
    text=text.replace('\x00',' ').replace('\r\n','\n').strip()
    for start in range(0,len(text),1050):
        piece=text[start:start+1200]
        if len(piece)>=60 and sum(c.isalpha() for c in piece)>40:yield piece

def compile_library(directory=None,download=False):
    directory=Path(directory or ROOT/'backups/reference-library');directory.mkdir(parents=True,exist_ok=True)
    catalogue=load_catalogue();references={};manifest={'reviewed_on':'2026-12-01','reviewed_by':'Codex publisher/source and competency cross-check','review_scope':'Exact official PDF extraction and detailed competency mapping; not teacher approval of generated questions. Diagrams/images are not indexed.','sources':SOURCES,'levels':[]}
    for name,source in SOURCES.items():
        path=directory/(name+'.pdf')
        if not path.exists() and download:
            response=httpx.get(source['url'],timeout=60,follow_redirects=True);response.raise_for_status();path.write_bytes(response.content)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=source['sha256']:raise ValueError('Official source changed; review it before import: '+name)
        pages=[p.extract_text() or '' for p in PdfReader(path).pages]
        references[name]=(pages,sections(pages,source['first_page']))
    output=[]
    for unit in catalogue['units']:
        for level in unit['levels']:
            code=level['id'];matches=[]
            for name,(pages,ranges) in references.items():
                if code not in ranges:continue
                start,end=ranges[code];matches.append({'source':name,'pages':[start,end]})
                for page in range(start,end+1):
                    for index,text in enumerate(chunks(pages[page-1])):
                        output.append({'level':code,'source_key':name,'page':page,'chunk':index,'text':text,'source':SOURCES[name]['url']+'#page='+str(page)})
            if not matches:raise ValueError('No detailed official source for competency '+code)
            manifest['levels'].append({'level':code,'title':level['title'],'outcome_ids':[o['id'] for o in level['outcomes']],'references':matches})
    return output,manifest

def install(db,entries,manifest):
    from . import models as m
    from .config import settings
    from . import ai
    marker='ICTRoot shared NIE library v1'
    existing={(r.outcome_id,r.source):r for r in db.scalars(select(m.Resource).options(defer(m.Resource.embedding)).where(m.Resource.title.like(marker+'%')))}
    outcomes={o.id:o for o in db.scalars(select(m.Outcome).where(m.Outcome.catalogued==True,m.Outcome.verified==True))}
    by_level={}
    for oid,outcome in outcomes.items():by_level.setdefault(outcome.level,[]).append(oid)
    # Cache identical source chunks once, across the multiple outcomes that share
    # a competency. No placeholder vectors and no automatic model downloads.
    # Loading every repeated per-outcome vector would turn a metadata read into
    # a large transfer. Real vectors are cached once per source text on disk.
    cache={}
    db.commit()
    cache_dir=ROOT/'backups/reference-library/embeddings'/hashlib.sha256(settings.embedding_model.encode()).hexdigest()[:16]
    cache_dir.mkdir(parents=True,exist_ok=True)
    inserted=0;indexed=0
    pending={hashlib.sha256(entry['text'].encode()).hexdigest():entry['text'] for entry in entries if by_level.get(entry['level'])}
    pending={digest:text for digest,text in pending.items() if digest not in cache and not (cache_dir/(digest+'.json')).exists()}
    if pending:
        if not ai.model_installed(settings.embedding_model,ai.local_models()):raise ValueError('Configured local embedding model is not installed')
        items=list(pending.items())
        with httpx.Client(timeout=settings.ollama_timeout,trust_env=False) as client:
            for start in range(0,len(items),8):
                batch=items[start:start+8]
                response=client.post(settings.ollama_url+'/api/embed',json={'model':settings.embedding_model,'input':[text for _,text in batch],'options':{'num_ctx':2048,'num_batch':64}})
                response.raise_for_status();vectors=response.json()['embeddings']
                if len(vectors)!=len(batch):raise ValueError('Local embedding batch count mismatch')
                for (digest,_),vector in zip(batch,vectors):
                    if not vector or not all(type(v) in (int,float) and math.isfinite(v) for v in vector):raise ValueError('Invalid local embedding')
                    (cache_dir/(digest+'.json')).write_text(json.dumps(vector),encoding='utf-8')
                print('Embedded source chunks: '+str(min(start+8,len(items)))+' / '+str(len(items)),flush=True)
    for number,entry in enumerate(entries,1):
        ids=by_level.get(entry['level'],[])
        if not ids:continue
        digest=hashlib.sha256(entry['text'].encode()).hexdigest()
        vector=cache.get(digest)
        vector_file=cache_dir/(digest+'.json')
        if vector is None and vector_file.exists():vector=json.loads(vector_file.read_text())
        if vector is None:vector=ai.embed(entry['text'])
        cache[digest]=vector
        if not vector or not all(type(v) in (int,float) and math.isfinite(v) for v in vector):raise ValueError('Invalid local embedding')
        vector_file.write_text(json.dumps(vector),encoding='utf-8')
        source=entry['source']+'; chunk='+str(entry['chunk'])+'; sha256='+SOURCES[entry['source_key']]['sha256']
        for oid in ids:
            row=existing.get((oid,source))
            if row is None:
                row=m.Resource(outcome_id=oid,title=marker+' · '+entry['level'],source=source,text=entry['text'],reviewed=True);db.add(row);existing[(oid,source)]=row;inserted+=1
            elif row.text!=entry['text']:raise ValueError('Library source collision; existing content preserved')
            row.embedding=vector;row.embedding_model=settings.embedding_model;indexed+=1
        # Persist resumable progress without deleting/replacing prior user notes.
        db.flush()
        if number%5==0:db.commit()
        if number%20==0:print('Indexed source chunks: '+str(number)+' / '+str(len(entries)),flush=True)
    db.commit()
    covered=set(db.scalars(select(m.Resource.outcome_id).where(m.Resource.reviewed==True,m.Resource.embedding.is_not(None),m.Resource.embedding_model==settings.embedding_model)))
    missing=sorted(set(outcomes)-covered)
    print(json.dumps({'inserted_resources':inserted,'indexed_resources':indexed,'covered_official_outcomes':len(set(outcomes)&covered),'missing_outcome_ids':missing}),flush=True)
    return missing

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');parser.add_argument('--download',action='store_true');args=parser.parse_args()
    entries,manifest=compile_library(download=args.download)
    path=ROOT/'curriculum/reference-library-manifest.json';path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Mapped '+str(len(manifest['levels']))+' competency levels; '+str(len(entries))+' source chunks.',flush=True)
    if args.apply:
        from .database import SessionLocal
        with SessionLocal() as db:
            if install(db,entries,manifest):raise SystemExit('Some outcomes remain uncovered; see the report.')
    else:print('Validation only; --apply creates reviewed source-fidelity records and real local embeddings.')
if __name__=='__main__':main()
