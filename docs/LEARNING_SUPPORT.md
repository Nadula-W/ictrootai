# Teaching mistakes and checking understanding

## Teacher setup

Generate a question from **Question bank** or the exam builder. One local AI request creates a main question and a different follow-up question for the same skill. Both are saved as linked drafts, or neither is saved if either response is invalid. The main explanation provides the worked correction before the follow-up. The separate **Teach a mistake and prepare a recheck** setup panel has been removed.

Expand the generated main question to inspect both prompts, answer choices, answers, explanations and sources. Check the pair-review box and enter a reason, then choose **Approve question and follow-up**. The exam builder provides the same combined review. Approval validates both questions and sources in one transaction; it cannot partially approve a bad pair. Only the main question counts toward the exam. Automatic follow-ups are reserved for rechecks and excluded from exam selection and ordinary practice. Existing manually prepared questions and earlier teaching links are preserved.

AI generation currently supports MCQ, short and structured formats. It uses one reviewed-resource search and one schema-constrained inference call for each pair, with no student data in its prompts. The Ollama request timeout is now **300 seconds**, configured through `OLLAMA_TIMEOUT` in `backend/.env`; the frontend proxy permits **660 seconds** for embedding, inference and overhead. This increases the time allowed; actual generation speed still depends on the computer. If setting a larger custom model timeout, also adjust `AI_PROXY_TIMEOUT_MS` in the frontend environment to cover both embedding and inference.

## Student learning loop

After a submitted, marked answer needs improvement, **Teach me and check again** opens the teacher's correction followed by a different, unseen approved question. If no explicit pair exists, an unseen approved question of the same format/outcome is offered with the original approved explanation, without claiming it targets a particular misconception. Identical prompts (including case/whitespace copies) are excluded. If no alternative exists, the system asks for teacher help; it never silently reuses the original or exposes an unapproved AI question.

Follow-up marking material is hidden until its own submission. Recheck answers are stored as practice, linked to the original submitted assessment/practice answer. Network retries keep the request ID and cannot create extra evidence. Correct means successful application on this check, not a diagnosis of resolved misconceptions or lasting mastery. Descriptive answers await teacher marking.

## Planning the next lesson

In **My classes → Class progress reports**, the teaching-priorities section defaults to the whole class. Selecting a learner switches to their priorities. It combines submitted assessment answers from that class with personal practice of its current members; the existing assessment-only report remains separately labelled.

For each observed topic, the report shows marked accuracy, pending marks, learners needing support, limited evidence, repeated possible distractor patterns and recheck results. Support flags use less than 60% on the learner's latest five marked responses. Fewer than three different marked questions is limited evidence. Pending marks never count as wrong. Repeated labels are discussion prompts, not proof of a misconception.

Choose **Concept I want to teach next** and open **Set prerequisite concepts for my teaching plan** to record what must be understood first and why. Links belong to the teacher, are explicitly teacher-defined rather than official NIE relationships, and cannot form cycles. Transitive prerequisites with weak or missing evidence are flagged before moving on. Use discussion and a diagnostic before deciding what to reteach; the heuristic does not automatically prevent teaching the next concept.

## Database

Alembic revision `0006` adds `question_support`, `outcome_prerequisites` and `remediation_checks`. Existing records are preserved. The tables use server authorization with RLS enabled and browser roles denied. Apply with `python -m alembic upgrade head` from the backend environment. Integration tests require a separate disposable `TEST_DATABASE_URL`.
