"""Northstar v1.0 private foundation."""
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    op.execute("""CREATE TABLE tenants (
        id uuid PRIMARY KEY, name text NOT NULL CHECK (length(trim(name)) > 0),
        created_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE profiles (
        tenant_id uuid NOT NULL REFERENCES tenants(id),
        id uuid NOT NULL, display_name text NOT NULL,
        preferences jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(preferences)='object'),
        revision integer NOT NULL DEFAULT 1 CHECK (revision > 0),
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (tenant_id, id))""")
    for table, key in (("tenants", "id"), ("profiles", "tenant_id")):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        predicate = f"{key} = nullif(current_setting('northstar.tenant', true),'')::uuid"
        op.execute(f"""CREATE POLICY tenant_only ON {table} TO ns_runtime
            USING ({predicate}) WITH CHECK ({predicate})""")
    op.execute("GRANT USAGE ON SCHEMA public TO ns_runtime")
    op.execute("GRANT SELECT ON tenants TO ns_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON profiles TO ns_runtime")


def downgrade():
    op.execute("DROP TABLE profiles")
    op.execute("DROP TABLE tenants")
