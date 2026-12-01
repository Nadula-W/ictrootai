# Teaching mistakes and checking understanding

## Teacher setup

Open **Question bank → Teach a mistake and prepare a recheck**. Select an approved original question. Write the skill and a worked correction: explain the confusion, demonstrate the right method and contrast the approaches. Select a different approved question of the same format and learning outcome, then save the pair.

For MCQ, short and structured questions, **Generate a different AI draft** uses reviewed source passages and the original question wording to propose a new scenario. No student answers or identities enter the prompt. Check the scenario, answer, explanation and sources, explicitly approve the draft, and save the teaching pair. Logical number, Boolean, output and SQL exercises can be prepared with **Manual draft**, approved, and selected as rechecks. Approved questions remain immutable.

## Student learning loop

After a submitted, marked answer needs improvement, **Teach me and check again** opens the teacher's correction followed by a different, unseen approved question. If no explicit pair exists, an unseen approved question of the same format/outcome is offered with the original approved explanation, without claiming it targets a particular misconception. Identical prompts (including case/whitespace copies) are excluded. If no alternative exists, the system asks for teacher help; it never silently reuses the original or exposes an unapproved AI question.

Follow-up marking material is hidden until its own submission. Recheck answers are stored as practice, linked to the original submitted assessment/practice answer. Network retries keep the request ID and cannot create extra evidence. Correct means successful application on this check, not a diagnosis of resolved misconceptions or lasting mastery. Descriptive answers await teacher marking.

## Planning the next lesson

In **My classes → Class progress reports**, the teaching-priorities section defaults to the whole class. Selecting a learner switches to their priorities. It combines submitted assessment answers from that class with personal practice of its current members; the existing assessment-only report remains separately labelled.

For each observed topic, the report shows marked accuracy, pending marks, learners needing support, limited evidence, repeated possible distractor patterns and recheck results. Support flags use less than 60% on the learner's latest five marked responses. Fewer than three different marked questions is limited evidence. Pending marks never count as wrong. Repeated labels are discussion prompts, not proof of a misconception.

Choose **Concept I want to teach next** and open **Set prerequisite concepts for my teaching plan** to record what must be understood first and why. Links belong to the teacher, are explicitly teacher-defined rather than official NIE relationships, and cannot form cycles. Transitive prerequisites with weak or missing evidence are flagged before moving on. Use discussion and a diagnostic before deciding what to reteach; the heuristic does not automatically prevent teaching the next concept.

## Database

Alembic revision `0006` adds `question_support`, `outcome_prerequisites` and `remediation_checks`. Existing records are preserved. The tables use server authorization with RLS enabled and browser roles denied. Apply with `python -m alembic upgrade head` from the backend environment. Integration tests require a separate disposable `TEST_DATABASE_URL`.
