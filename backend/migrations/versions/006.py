"""Allow private activity reporting under existing tenant row policies."""
from alembic import op
revision='006'
down_revision='005'


def upgrade():
    op.execute("GRANT SELECT ON account_events TO ns_runtime")


def downgrade():
    op.execute("REVOKE SELECT ON account_events FROM ns_runtime")
