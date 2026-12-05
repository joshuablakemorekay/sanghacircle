"""temples working together: thanks between temples, co-hosted events, neighbours

post.thanks_to_id marks a post as Anumodanā from one temple to another.
event.cohost_group_id lets two temples host an event together.
group.neighbours is a temple's note about the outside organisations it works with.

Revision ID: a8bc26d7e348
Revises: f7ab15c6d237
Create Date: 2026-12-05 18:00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a8bc26d7e348'
down_revision = 'f7ab15c6d237'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('post') as batch_op:
        batch_op.add_column(sa.Column('thanks_to_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_post_thanks_to_group', 'group', ['thanks_to_id'], ['id'])
    with op.batch_alter_table('event') as batch_op:
        batch_op.add_column(sa.Column('cohost_group_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_event_cohost_group', 'group', ['cohost_group_id'], ['id'])
    with op.batch_alter_table('group') as batch_op:
        batch_op.add_column(sa.Column('neighbours', sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table('group') as batch_op:
        batch_op.drop_column('neighbours')
    with op.batch_alter_table('event') as batch_op:
        batch_op.drop_constraint('fk_event_cohost_group', type_='foreignkey')
        batch_op.drop_column('cohost_group_id')
    with op.batch_alter_table('post') as batch_op:
        batch_op.drop_constraint('fk_post_thanks_to_group', type_='foreignkey')
        batch_op.drop_column('thanks_to_id')
