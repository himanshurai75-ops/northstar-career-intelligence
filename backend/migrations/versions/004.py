"""Private application records and historical snapshots."""
from alembic import op
revision='004'
down_revision='003'


def upgrade():
    op.execute("""CREATE TABLE applications (
        tenant_id uuid NOT NULL REFERENCES tenants(id), identity text NOT NULL,
        revision int NOT NULL, payload jsonb NOT NULL, attachment bytea,
        changed timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(tenant_id,identity,revision))""")
    op.execute("ALTER TABLE applications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE applications FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY private_apps ON applications TO ns_runtime USING
        (tenant_id=nullif(current_setting('northstar.tenant',true),'')::uuid)""")
    op.execute("GRANT SELECT,INSERT ON applications TO ns_runtime")


def downgrade():
    op.execute('DROP TABLE applications')
