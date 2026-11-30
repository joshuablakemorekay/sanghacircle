"""confirm monastics and give temples their own invite codes

Adds user.monastic_confirmed (starts False for everyone, so an admin checks
each existing monk, nun or novice once) and invite_code.group_id (the temple
a code belongs to, if any).

Revision ID: e6fa04b5c126
Revises: d5e9f3a4b015
Create Date: 2026-11-30 12:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e6fa04b5c126'
down_revision = 'd5e9f3a4b015'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user') as batch:
        batch.add_column(sa.Column('monastic_confirmed', sa.Boolean(), nullable=False,
                                   server_default=sa.false()))
    with op.batch_alter_table('invite_code') as batch:
        batch.add_column(sa.Column('group_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_invite_code_group_id', 'group', ['group_id'], ['id'])


def downgrade():
    with op.batch_alter_table('invite_code') as batch:
        batch.drop_constraint('fk_invite_code_group_id', type_='foreignkey')
        batch.drop_column('group_id')
    with op.batch_alter_table('user') as batch:
        batch.drop_column('monastic_confirmed')
