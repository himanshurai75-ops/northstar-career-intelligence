# Northstar v1.0 | Local operation
Use README.md. Development listens on 127.0.0.1 ports 55432 and 8102. Verification uses a transient database port. If a port is busy, inspect the process and stop only your own Northstar instance. Never delete database files to clear a startup error. Check .local/verification.log and the cluster server.log. If interrupted, check pg_ctl status -D .local/development/data and use pg_ctl stop -D .local/development/data -m fast only for that instance.

Verification dumps synthetic data and restores to another database in the same test cluster. A fresh-cluster recovery also needs the ns_runtime role provisioned before restore. No automatic encrypted backup or production deployment is configured.

## Northstar v1.0 Phase 2

Stop the old console with Ctrl+C before starting Northstar.cmd. A pre-002 dump is written to .local/development for an existing schema. Wait for the console prompt to create the first user. Use Northstar.cmd add-account from a stopped state to provision another candidate.

## Northstar v1.0 | Applications

After stopping the prior launcher, rerun Northstar.cmd. The launcher creates a pre-004 dump before upgrading an existing installation. The application dashboard opens on sign-in. The local source text is specific to the owner's December resume layout. Do not replace it with an unrelated profile without adapting the template rules.
