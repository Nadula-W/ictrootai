'use client';
import {useEffect,useRef,useState} from 'react';
import {useUi} from './UiLanguage';
type Row=Record<string,any>;
type Api=(path:string,method?:string,body?:unknown)=>Promise<any>;
export default function Recheck({api,questionId,attemptId,practiceId}:{api:Api;questionId:number;attemptId?:number;practiceId?:number}){
 const {t,language}=useUi();const previousLanguage=useRef(language);
 const [lesson,setLesson]=useState<Row|null>(null),[feedback,setFeedback]=useState<Row|null>(null),[value,setValue]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const request=useRef<Row|null>(null);
 useEffect(()=>{if(previousLanguage.current===language)return;previousLanguage.current=language;let active=true;
  if(lesson?.question)api(`/practice/${lesson.question.id}`).then(q=>{if(active)setLesson(current=>current?{...current,question:q}:current)}).catch(e=>{if(active)setError(e.message)});
  if(feedback?.id)api(`/practice/answers/${feedback.id}`).then(r=>{if(active)setFeedback(r)}).catch(e=>{if(active)setError(e.message)});
  return()=>{active=false};
 },[language,api]);
 const origin={source_question_id:questionId,...(attemptId?{source_attempt_id:attemptId}:{source_practice_id:practiceId})};
 async function load(){setBusy(true);setError('');try{const params=new URLSearchParams(Object.entries(origin).map(([k,v])=>[k,String(v)]));setLesson(await api('/practice/recheck?'+params));}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 async function submit(){if(!lesson?.question||busy||feedback)return;setBusy(true);setError('');request.current??={...origin,request_id:crypto.randomUUID(),value};try{setFeedback(await api(`/practice/${lesson.question.id}/submit`,'POST',request.current))}catch(e){setError((e as Error).message+' Your answer is kept; retry to retrieve feedback.')}finally{setBusy(false)}}
 return <section className="panel spaced" aria-label="Understand and recheck"><h4>{t("Understand, then try a different question")}</h4>{!lesson&&<button className="secondary" disabled={busy} onClick={load}>{busy?t("Finding an approved recheck…"):t("Teach me and check again")}</button>}{error&&<p role="alert">{error}</p>}{lesson&&<><p>{lesson.targeted?t("Your teacher’s correction"):t("Review the approved explanation")}{lesson.skill?`: ${lesson.skill}`:''}</p><p style={{whiteSpace:'pre-wrap'}}>{lesson.teaching_note}</p><p className="small-print">{lesson.message}</p>{lesson.question&&<><h4>{lesson.question.prompt}</h4>{lesson.question.language_notice&&<p>{lesson.question.language_notice}</p>}{lesson.question.kind==='mcq'?<div className="practice-options">{lesson.question.options.map((o:Row)=><button type="button" key={o.id} disabled={busy||!!feedback||!!request.current} aria-pressed={value===o.id} onClick={()=>setValue(o.id)}>{o.id}: {o.text}</button>)}</div>:<label>{t("Your recheck answer")}<textarea value={value} disabled={busy||!!feedback||!!request.current} maxLength={10000} onChange={e=>setValue(e.target.value)}/></label>}{!feedback?<button className="primary" disabled={busy||!value.trim()} onClick={submit}>{busy?t("Checking…"):request.current?t("Retry recheck"):t("Submit recheck")}</button>:<div role="status"><strong>{feedback.pending?t("Awaiting teacher review"):feedback.score===1?t("Correct on this different question"):t("This skill still needs practice")}</strong><p>{feedback.pending?'Your answer is saved for teacher marking.':feedback.score===1?'You applied the skill successfully here. Revisit it later to check that it sticks.':'Read the correction again and ask your teacher to work through another example with you.'}</p><p>{feedback.explanation}</p></div>}</>}</>}</section>
}
