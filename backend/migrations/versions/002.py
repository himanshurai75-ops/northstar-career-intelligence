"""Local accounts, sessions and revision history."""
from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""CREATE TABLE accounts(
        id uuid PRIMARY KEY, login text UNIQUE NOT NULL, verifier text NOT NULL,
        tenant_id uuid UNIQUE NOT NULL, profile_id uuid NOT NULL,
        FOREIGN KEY (tenant_id,profile_id) REFERENCES profiles(tenant_id,id),
        enabled boolean NOT NULL DEFAULT true,
        role text NOT NULL DEFAULT 'candidate' CHECK(role='candidate'))""")
    op.execute("""CREATE TABLE sessions(
        digest text PRIMARY KEY, account_id uuid NOT NULL REFERENCES accounts(id),
        expires timestamptz NOT NULL)""")
    op.execute("CREATE INDEX session_account ON sessions(account_id)")
    op.execute("""CREATE TABLE profile_versions(
        tenant_id uuid NOT NULL, profile_id uuid NOT NULL, revision integer NOT NULL,
        snapshot jsonb NOT NULL, saved_at timestamptz DEFAULT now(),
        PRIMARY KEY(tenant_id,profile_id,revision),
        FOREIGN KEY(tenant_id,profile_id) REFERENCES profiles(tenant_id,id))""")
    op.execute("""CREATE TABLE account_events(
        tenant_id uuid NOT NULL REFERENCES tenants(id), action text NOT NULL,
        occurred_at timestamptz NOT NULL DEFAULT now())""")
    for table in ('profile_versions','account_events'):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY private_rows ON {table} TO ns_runtime
            USING (tenant_id=nullif(current_setting('northstar.tenant',true),'')::uuid)""")
    op.execute("GRANT INSERT ON account_events, profile_versions TO ns_runtime")
    op.execute("GRANT SELECT ON profile_versions TO ns_runtime")
    op.execute("GRANT SELECT,UPDATE(verifier) ON accounts TO ns_runtime")
    op.execute("GRANT SELECT,INSERT,DELETE ON sessions TO ns_runtime")


def downgrade():
    for table in ('account_events','profile_versions','sessions','accounts'):
        op.execute(f"DROP TABLE {table}")
