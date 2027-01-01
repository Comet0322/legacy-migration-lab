---
name: library
description: Use the migration lab DB and TX API and inspect offline evidence.
---
Use knowledge_search and knowledge_get_mapping for public.list_due and Send. Verify the procedure, batch, at_time, SQL revision and snapshot digest. Query and Send resolve against the local Mock channel. Unknown requests must fail. Use migration-test run with a pinned snapshot ID and baseline ID, inspect diff.json, then rerun Full. Use approved GitLab MCP tools for external synchronization and official checks. Never alter a fixture or Golden to make a failing target pass.
