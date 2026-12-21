"""Private hiring leads, distinct from verified jobs."""
from alembic import op
revision = '003'
down_revision = '002'


def upgrade():
    op.execute("""CREATE TABLE leads(
        tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid PRIMARY KEY,
        identity text NOT NULL, source text NOT NULL, kind text NOT NULL,
        url text NOT NULL, evidence text NOT NULL, author_name text NOT NULL,
        published_at timestamptz, first_seen_at timestamptz DEFAULT now() NOT NULL,
        stage text NOT NULL DEFAULT 'Review',
        UNIQUE(tenant_id,identity))""")
    op.execute("CREATE INDEX lead_inbox ON leads(tenant_id,first_seen_at DESC)")
    op.execute("ALTER TABLE leads ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE leads FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY own_leads ON leads TO ns_runtime USING
                (tenant_id=nullif(current_setting('northstar.tenant',true),'')::uuid)""")
    op.execute("GRANT SELECT,INSERT,UPDATE(stage) ON leads TO ns_runtime")


def downgrade():
    op.execute("DROP TABLE leads")
