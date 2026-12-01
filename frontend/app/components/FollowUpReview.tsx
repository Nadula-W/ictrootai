'use client';
type Row=Record<string,any>;
export default function FollowUpReview({question}:{question:Row}){
 return <section className="panel spaced" aria-label="Generated follow-up"><h4>Follow-up question · {question.status}</h4><p>{question.display?.prompt||question.prompt}</p><ul>{(question.display?.options||question.options).map((o:Row)=><li key={o.id}>{o.id}: {o.text}</li>)}</ul><p>Answer: {JSON.stringify(question.key)}</p><p>{question.explanation}</p><p>Sources: {(question.sources||[]).join(', ')}</p>{question.rubric?.length>0&&<pre>{JSON.stringify(question.rubric,null,2)}</pre>}<p className="small-print">This checks the same skill with a different example after a mistake. It is reserved for practice rechecks.</p></section>
}
