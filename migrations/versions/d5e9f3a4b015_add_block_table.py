"""add the block table

Lets a member block another member. Each row is one block, and it works both
ways: neither person sees the other on the site.

Revision ID: d5e9f3a4b015
Revises: c4d8e1f2a903
Create Date: 2026-11-13 15:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd5e9f3a4b015'
down_revision = 'c4d8e1f2a903'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'block',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('blocker_id', sa.Integer(), nullable=False),
        sa.Column('blocked_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['blocker_id'], ['user.id']),
        sa.ForeignKeyConstraint(['blocked_id'], ['user.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('blocker_id', 'blocked_id'),
    )


def downgrade():
    op.drop_table('block')
