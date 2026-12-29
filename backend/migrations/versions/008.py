"""Versioned worker outputs scoped to the run and its tenant."""
from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.execute("""CREATE TABLE agent_outputs(
        tenant_id uuid NOT NULL, run_id uuid NOT NULL, agent text NOT NULL,
        id uuid NOT NULL DEFAULT gen_random_uuid(), version int NOT NULL DEFAULT 1,
        content jsonb NOT NULL CHECK(jsonb_typeof(content)='object'),
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(tenant_id,run_id,agent), UNIQUE(tenant_id,id),
        FOREIGN KEY(tenant_id,run_id) REFERENCES supervisor_tasks(tenant_id,run_id))""")
    op.execute("ALTER TABLE agent_outputs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE agent_outputs FORCE ROW LEVEL SECURITY")
    op.execute("""CREATE POLICY own_output ON agent_outputs TO ns_runtime USING
        (tenant_id=nullif(current_setting('northstar.tenant',true),'')::uuid)""")
    op.execute("GRANT SELECT,INSERT ON agent_outputs TO ns_runtime")


def downgrade():
    op.execute("DROP TABLE agent_outputs")
