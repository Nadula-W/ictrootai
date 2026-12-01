"""Teach, then test a different approved question. No student data enters AI."""
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as m
from .database import get_db
from .security import staff

router=APIRouter(prefix='/api',tags=['Learning support'])

def different(a,b):
    return a.id!=b.id and ' '.join(a.prompt.lower().split())!=' '.join(b.prompt.lower().split())

def approved(db,qid):
    q=db.scalar(select(m.Question).join(m.Outcome).where(m.Question.id==qid,m.Question.status=='approved',m.Outcome.verified==True))
    if not q:raise HTTPException(404,'Approved question not found')
    return q

class SupportInput(BaseModel):
    follow_up_id:int=Field(gt=0)
    skill:str=Field(min_length=5,max_length=200)
    teaching_note:str=Field(min_length=20,max_length=4000)

@router.get('/questions/{qid}/support')
def question_support(qid:int,user=Depends(staff),db:Session=Depends(get_db)):
    approved(db,qid)
    row=db.get(m.QuestionSupport,qid)
    return {key:getattr(row,key) for key in ('question_id','follow_up_id','skill','teaching_note','teacher_id')} if row else None

@router.put('/questions/{qid}/support')
def save_support(qid:int,data:SupportInput,user=Depends(staff),db:Session=Depends(get_db)):
    q=approved(db,qid);follow=approved(db,data.follow_up_id)
    if not different(q,follow) or q.outcome_id!=follow.outcome_id or q.kind!=follow.kind:
        raise HTTPException(422,'Choose a different approved question of the same format and learning outcome; changing option order alone is not a recheck')
    row=db.get(m.QuestionSupport,qid)
    if row and row.teacher_id!=user.id and user.role!='admin':raise HTTPException(403,'Only the reviewing teacher can replace this teaching explanation')
    if not data.skill.strip() or len(data.teaching_note.strip())<20:raise HTTPException(422,'Explain the skill, the reasoning error and a worked correction')
    if not row:row=m.QuestionSupport(question_id=qid);db.add(row)
    row.follow_up_id=data.follow_up_id;row.skill=data.skill.strip();row.teaching_note=data.teaching_note.strip();row.teacher_id=user.id
    db.commit();return {'ok':True}

class Origin(BaseModel):
    source_question_id:int|None=Field(default=None,gt=0)
    source_attempt_id:int|None=Field(default=None,gt=0)
    source_practice_id:int|None=Field(default=None,gt=0)

    @model_validator(mode='after')
    def complete(self):
        count=int(self.source_attempt_id is not None)+int(self.source_practice_id is not None)
        if count and (count!=1 or self.source_question_id is None):raise ValueError('A recheck needs one original submitted answer')
        if not count and self.source_question_id is not None:raise ValueError('Original attempt or practice response required')
        return self

def validate_origin(db,user,origin):
    if origin.source_question_id is None:return None
    if origin.source_attempt_id:
        attempt=db.get(m.Attempt,origin.source_attempt_id)
        if not attempt or attempt.student_id!=user.id or not attempt.submitted:raise HTTPException(404,'Submitted answer not found')
        answer=db.get(m.Answer,(attempt.id,origin.source_question_id))
    else:
        answer=db.get(m.PracticeAnswer,origin.source_practice_id)
        if answer and (answer.student_id!=user.id or answer.question_id!=origin.source_question_id):answer=None
    if not answer:raise HTTPException(404,'Submitted answer not found')
    if answer.score is None or answer.score>=1:raise HTTPException(409,'Rechecks follow a marked answer that needs improvement')
    return approved(db,origin.source_question_id)

def candidate(db,user,q):
    support=db.get(m.QuestionSupport,q.id)
    seen_practice=select(m.PracticeAnswer.question_id).where(m.PracticeAnswer.student_id==user.id)
    seen_exam=select(m.Answer.question_id).join(m.Attempt).where(m.Attempt.student_id==user.id,m.Attempt.submitted==True)
    choices=db.scalars(select(m.Question).where(m.Question.status=='approved',m.Question.outcome_id==q.outcome_id,m.Question.kind==q.kind,m.Question.id!=q.id,~m.Question.id.in_(seen_practice),~m.Question.id.in_(seen_exam)).order_by(m.Question.id)).all()
    choices=[choice for choice in choices if different(q,choice)]
    reserved=set(db.scalars(select(m.QuestionSupport.follow_up_id).where(m.QuestionSupport.auto_generated==True)))
    choices=[choice for choice in choices if choice.id not in reserved or support and choice.id==support.follow_up_id]
    if support:
        match=next((choice for choice in choices if choice.id==support.follow_up_id),None)
        if match:return match,support
    return (choices[0] if choices else None),None

class PrerequisiteInput(BaseModel):
    outcome_id:str=Field(min_length=1,max_length=120)
    prerequisite_id:str=Field(min_length=1,max_length=120)
    reason:str=Field(min_length=10,max_length=2000)

@router.get('/teaching/prerequisites')
def prerequisites(user=Depends(staff),db:Session=Depends(get_db)):
    return [{key:getattr(r,key) for key in ('outcome_id','prerequisite_id','reason')} for r in db.scalars(select(m.OutcomePrerequisite).where(m.OutcomePrerequisite.teacher_id==user.id))]

def ancestors(edges,node):
    found=set();pending=list(edges.get(node,[]))
    while pending:
        item=pending.pop()
        if item not in found:found.add(item);pending.extend(edges.get(item,[]))
    return found

@router.put('/teaching/prerequisites')
def save_prerequisite(data:PrerequisiteInput,user=Depends(staff),db:Session=Depends(get_db)):
    # Serialise graph edits for this teacher, including concurrent cycle checks.
    db.scalar(select(m.User).where(m.User.id==user.id).with_for_update())
    for oid in (data.outcome_id,data.prerequisite_id):
        outcome=db.get(m.Outcome,oid)
        if not outcome or not outcome.verified:raise HTTPException(422,'Choose source-verified learning outcomes')
    edges=defaultdict(list)
    for row in db.scalars(select(m.OutcomePrerequisite).where(m.OutcomePrerequisite.teacher_id==user.id)):edges[row.outcome_id].append(row.prerequisite_id)
    if data.outcome_id==data.prerequisite_id or data.outcome_id in ancestors(edges,data.prerequisite_id):raise HTTPException(422,'Prerequisite links must not form a cycle')
    row=db.get(m.OutcomePrerequisite,(user.id,data.outcome_id,data.prerequisite_id))
    if not row:row=m.OutcomePrerequisite(teacher_id=user.id,outcome_id=data.outcome_id,prerequisite_id=data.prerequisite_id);db.add(row)
    row.reason=data.reason.strip();db.commit();return {'ok':True}

@router.delete('/teaching/prerequisites')
def delete_prerequisite(data:PrerequisiteInput,user=Depends(staff),db:Session=Depends(get_db)):
    db.scalar(select(m.User).where(m.User.id==user.id).with_for_update())
    row=db.get(m.OutcomePrerequisite,(user.id,data.outcome_id,data.prerequisite_id))
    if not row:raise HTTPException(404,'Prerequisite link not found')
    db.delete(row);db.commit();return {'ok':True}

def teaching_summary(rows,student_ids,names,rechecks,edges,next_outcome=None):
    """Explicit, inspectable heuristics; missing/pending evidence is unknown."""
    grouped=defaultdict(list)
    for row in rows:grouped[row['outcome_id']].append(row)
    needed=ancestors(edges,next_outcome) if next_outcome else set()
    topics=[]
    for oid in set(grouped)|needed:
        evidence=grouped[oid];per_student=defaultdict(list)
        for row in evidence:
            if row['score'] is not None:per_student[row['student_id']].append(row)
        weak=[];insufficient=[];patterns=defaultdict(set)
        for sid in student_ids:
            marked=sorted(per_student[sid],key=lambda r:(r['created'],r['question_id']))[-5:]
            if len({r['question_id'] for r in marked})<3:insufficient.append(sid)
            if marked and sum(r['score'] for r in marked)/len(marked)<0.6:weak.append(sid)
        for row in evidence:
            if row['score']==0 and row['kind']=='mcq':
                label=next((o.get('misconception') for o in row['options'] if o.get('id')==row['value']),None)
                if isinstance(label,str) and label.strip():patterns[label.strip()].add((row['student_id'],row['question_id']))
        checks=[r for r in rechecks if r['outcome_id']==oid]
        marked=[r['score'] for r in evidence if r['score'] is not None]
        topics.append({'outcome_id':oid,'text':names.get(oid,oid),'accuracy':round(100*sum(marked)/len(marked),1) if marked else None,'marked':len(marked),'pending':sum(r['score'] is None for r in evidence),'needs_support':len(weak),'support_student_ids':weak,'insufficient_evidence':len(insufficient),'is_prerequisite':oid in needed,'correct_rechecks':sum(r['score']==1 for r in checks),'pending_rechecks':sum(r['score'] is None for r in checks),'rechecks':len(checks),'patterns':[{'label':label,'students':len({sid for sid,_ in events}),'distinct_questions':len({qid for _,qid in events})} for label,events in patterns.items() if len(events)>=2],
            'action':'Reteach the reasoning, work through a contrasting example, then use a different approved question.' if weak else 'Collect answers to at least three different questions before deciding whether to move on.' if insufficient else 'Check retention later with a different question; use teacher judgement before moving on.'})
    topics.sort(key=lambda t:(not t['is_prerequisite'],-t['needs_support'],-t['insufficient_evidence'],t['outcome_id']))
    prereqs=[t for t in topics if t['is_prerequisite']]
    return {'outcomes':topics,'next_topic':next_outcome,'readiness':'No learners in this report yet' if not student_ids else 'Review prerequisite gaps first' if any(t['needs_support'] for t in prereqs) else 'Collect prerequisite evidence first' if any(t['insufficient_evidence'] for t in prereqs) else 'No prerequisite gaps flagged; teacher judgement required' if prereqs else 'No teacher-defined prerequisites available for this topic',
        'method':'Class assessment answers plus personal practice from current class members. Pending marks are excluded. Support flags use below 60% on each learner’s latest five marked responses; fewer than three distinct questions is limited evidence. Correct rechecks do not prove mastery. Prerequisites are teacher-defined, not official NIE requirements.'}

@router.get('/classes/{class_id}/teaching-plan')
def teaching_plan(class_id:int,student_id:int|None=None,next_outcome:str|None=None,user=Depends(staff),db:Session=Depends(get_db)):
    from .assessment_tools import _owned_class
    from .assessment_lifecycle import finalize_expired
    room=_owned_class(db,class_id,user)
    students=db.scalars(select(m.User.id).join(m.Membership,m.Membership.student_id==m.User.id).where(m.Membership.class_id==class_id,m.User.role=='student')).all()
    if student_id is not None:
        if student_id not in students:raise HTTPException(404,'Student not found in this class')
        students=[student_id]
    if finalize_expired(db,class_ids=[class_id],student_id=student_id):db.commit()
    cols=[m.Question.id.label('question_id'),m.Question.outcome_id,m.Question.kind,m.Question.options,m.Outcome.text]
    assessed=db.execute(select(m.Attempt.student_id,m.Answer.score,m.Attempt.started.label('created'),m.Answer.value,*cols).select_from(m.Answer).join(m.Attempt).join(m.Assessment).join(m.Question,m.Question.id==m.Answer.question_id).join(m.Outcome).where(m.Attempt.student_id.in_(students),m.Attempt.submitted==True,m.Assessment.class_id==class_id)).mappings().all()
    practised=db.execute(select(m.PracticeAnswer.student_id,m.PracticeAnswer.score,m.PracticeAnswer.created,m.PracticeAnswer.value,*cols).select_from(m.PracticeAnswer).join(m.Question,m.Question.id==m.PracticeAnswer.question_id).join(m.Outcome).where(m.PracticeAnswer.student_id.in_(students))).mappings().all()
    checks=db.execute(select(m.Question.outcome_id,m.PracticeAnswer.score).select_from(m.RemediationCheck).join(m.PracticeAnswer,m.PracticeAnswer.id==m.RemediationCheck.answer_id).join(m.Question,m.Question.id==m.PracticeAnswer.question_id).where(m.PracticeAnswer.student_id.in_(students))).mappings().all()
    edges=defaultdict(list)
    for row in db.scalars(select(m.OutcomePrerequisite).where(m.OutcomePrerequisite.teacher_id==room.teacher_id)):edges[row.outcome_id].append(row.prerequisite_id)
    names=dict(db.execute(select(m.Outcome.id,m.Outcome.text)).all())
    if next_outcome and next_outcome not in names:raise HTTPException(422,'Learning outcome not found')
    return {'class_id':class_id,'student_id':student_id,'learners':len(students),**teaching_summary([*assessed,*practised],students,names,checks,edges,next_outcome)}
