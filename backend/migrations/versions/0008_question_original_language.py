"""Record the original language of newly authored questions; preserve old text."""
from alembic import op
import sqlalchemy as sa

revision='0008'
down_revision='0007'


def upgrade():
    op.add_column('questions',sa.Column('original_language',sa.String(2),nullable=False,server_default='en'))
    op.create_check_constraint('ck_questions_original_language','questions',"original_language IN ('en','si')")


def downgrade():
    op.drop_constraint('ck_questions_original_language','questions',type_='check')
    op.drop_column('questions','original_language')
