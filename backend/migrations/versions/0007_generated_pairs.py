"""Distinguish automatic question/recheck pairs from existing teacher links."""
from alembic import op
import sqlalchemy as sa
revision='0007'
down_revision='0006'

def upgrade():
    op.add_column('question_support',sa.Column('auto_generated',sa.Boolean(),nullable=False,server_default=sa.false()))

def downgrade():op.drop_column('question_support','auto_generated')
