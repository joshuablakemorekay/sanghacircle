"""drop the old free-text monastery column

Home monastery used to be typed in as text. It is now monastery_id, a link to an
approved monastery group, so the text column is unused. Databases created before
migrations still have it; new ones never did, so only drop it where it exists.

Revision ID: b7c1e2d4f901
Revises: 3a63075a0618
Create Date: 2026-10-26 13:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7c1e2d4f901'
down_revision = '3a63075a0618'
branch_labels = None
depends_on = None


def upgrade():
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("user")}
    if "monastery" in columns:
        with op.batch_alter_table('user', schema=None) as batch_op:
            batch_op.drop_column('monastery')


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('monastery', sa.String(length=160), nullable=True))
