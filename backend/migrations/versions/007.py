"""Agent 00 durable queue and append-only handover history."""
from alembic import op

revision = "007"
down_revision = "006"


def upgrade():
    op.execute("""CREATE TABLE supervisor_tasks (
        tenant_id uuid NOT NULL, profile_id uuid NOT NULL,
        run_id uuid NOT NULL DEFAULT gen_random_uuid(), slot timestamptz NOT NULL,
        step int NOT NULL DEFAULT 0 CHECK(step BETWEEN 0 AND 6),
        state text NOT NULL DEFAULT 'ready' CHECK(state IN ('ready','running','blocked','done')),
        attempts int NOT NULL DEFAULT 0, available timestamptz NOT NULL DEFAULT now(),
        token uuid, payload jsonb NOT NULL DEFAULT '{}',
        PRIMARY KEY(tenant_id,run_id), UNIQUE(tenant_id,profile_id,slot),
        FOREIGN KEY(tenant_id,profile_id) REFERENCES profiles(tenant_id,id),
        CHECK ((state='running') = (token IS NOT NULL)))""")
    op.execute("""CREATE TABLE supervisor_events (
        tenant_id uuid NOT NULL, run_id uuid NOT NULL, agent text NOT NULL,
        attempt int NOT NULL, outcome text NOT NULL, detail jsonb NOT NULL,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        FOREIGN KEY(tenant_id,run_id) REFERENCES supervisor_tasks(tenant_id,run_id))""")
    op.execute("CREATE INDEX supervisor_history ON supervisor_events(tenant_id,run_id,recorded_at)")
    for table in ("supervisor_tasks", "supervisor_events"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_only ON {table} TO ns_runtime USING
            (tenant_id=nullif(current_setting('northstar.tenant',true),'')::uuid)""")
        op.execute(f"GRANT SELECT,INSERT ON {table} TO ns_runtime")
    op.execute("GRANT UPDATE ON supervisor_tasks TO ns_runtime")


def downgrade():
    op.execute("DROP TABLE supervisor_events")
    op.execute("DROP TABLE supervisor_tasks")
