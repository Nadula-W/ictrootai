"""Reviewed rechecks, evidence links and teacher-defined prerequisite maps."""
from alembic import op
import sqlalchemy as sa
revision='0006'
down_revision='0005'

def upgrade():
    op.create_table('question_support',
        sa.Column('question_id',sa.Integer(),sa.ForeignKey('questions.id'),primary_key=True),
        sa.Column('follow_up_id',sa.Integer(),sa.ForeignKey('questions.id'),nullable=False),
        sa.Column('skill',sa.String(200),nullable=False),sa.Column('teaching_note',sa.Text(),nullable=False),
        sa.Column('teacher_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.CheckConstraint('question_id <> follow_up_id',name='ck_support_distinct'))
    op.create_table('outcome_prerequisites',
        sa.Column('teacher_id',sa.Integer(),sa.ForeignKey('users.id'),primary_key=True),
        sa.Column('outcome_id',sa.String(120),sa.ForeignKey('learning_outcomes.id'),primary_key=True),
        sa.Column('prerequisite_id',sa.String(120),sa.ForeignKey('learning_outcomes.id'),primary_key=True),
        sa.Column('reason',sa.Text(),nullable=False),sa.CheckConstraint('outcome_id <> prerequisite_id',name='ck_prerequisite_distinct'))
    op.create_table('remediation_checks',
        sa.Column('answer_id',sa.Integer(),sa.ForeignKey('practice_answers.id'),primary_key=True),
        sa.Column('source_question_id',sa.Integer(),sa.ForeignKey('questions.id'),nullable=False),
        sa.Column('source_attempt_id',sa.Integer(),sa.ForeignKey('student_attempts.id'),nullable=True),
        sa.Column('source_practice_id',sa.Integer(),sa.ForeignKey('practice_answers.id'),nullable=True),
        sa.CheckConstraint('(source_attempt_id IS NULL) <> (source_practice_id IS NULL)',name='ck_recheck_one_origin'))
    for table,columns in [('question_support',['follow_up_id','teacher_id']),('remediation_checks',['source_question_id','source_attempt_id','source_practice_id'])]:
        for column in columns:op.create_index(f'ix_{table}_{column}',table,[column])
    for table in ('question_support','outcome_prerequisites','remediation_checks'):
        op.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE {table} FROM PUBLIC')
        for role in ('anon','authenticated'):
            op.execute(f"DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN REVOKE ALL ON TABLE {table} FROM {role}; END IF; END $$")

def downgrade():
    for table in ('remediation_checks','outcome_prerequisites','question_support'):op.drop_table(table)
