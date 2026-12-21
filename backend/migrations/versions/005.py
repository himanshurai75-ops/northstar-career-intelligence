"""Private discovery feedback."""
from alembic import op
revision='005'
down_revision='004'


def upgrade():
    op.execute("""CREATE TABLE dismissals (
        tenant_id uuid NOT NULL REFERENCES tenants(id), identity text NOT NULL,
        profile_id uuid NOT NULL, payload jsonb NOT NULL,
        changed timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(tenant_id,identity,profile_id))""")
    op.execute("ALTER TABLE dismissals ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE dismissals FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY private_feedback ON dismissals TO ns_runtime USING
        (tenant_id=nullif(current_setting('northstar.tenant',true),'')::uuid)""")
    op.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON dismissals TO ns_runtime")


def downgrade():
    op.execute('DROP TABLE dismissals')
