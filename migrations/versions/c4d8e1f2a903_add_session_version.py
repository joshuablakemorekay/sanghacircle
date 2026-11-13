"""add user.session_version

Counts password changes. It is part of the login cookie, so changing your
password (for example through a reset link) signs out every other device.
Existing members start at 0, which matches their current cookies, so nobody is
signed out by this change itself.

Revision ID: c4d8e1f2a903
Revises: b7c1e2d4f901
Create Date: 2026-11-13 12:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c4d8e1f2a903'
down_revision = 'b7c1e2d4f901'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('session_version', sa.Integer(), nullable=False,
                                      server_default='0'))


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_column('session_version')
