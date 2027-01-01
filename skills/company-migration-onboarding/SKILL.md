---
name: company-migration-onboarding
description: Plan or review the first private Delphi-to-C# migration check on a GitLab Windows Runner using a full CAT test restore and a stateful MES transaction mock. Use for company onboarding, environment inspection and acceptance design.
---

# Onboard one company transaction

Treat this as a proposed private integration. The [historical Linux lab](../../README.md#historical-linux-lab) demonstrates synthetic replay only. Its case lists, FIFO broker and saved Golden files do not implement this design. Keep company material in approved private systems. Confirm permissions for source, licensing, data, artifacts and model processing before use.

## Inspect once before enabling CI

1. **Build and launch.** Identify the transaction owner and trace the normal path from startup to completion. Record the Delphi project, units, defines, code page, licensed compiler, driver and library versions, .NET SDK and dependencies. Verify unattended builds and a bounded run on a disposable Windows VM. Configure a fixed entry point or event only if startup requires one. Let the application discover eligible work.
2. **Restore CAT.** Have the database owner demonstrate a full approved CAT test restore, including procedures, triggers, sequences and permissions. Verify two writable copies start identically or prove reset by writing, restoring and checking data and counters. Existing company DB infrastructure can host the copies. Prevent access to production and protect the restore source from writes.
3. **Test routing.** Inspect hardcoded DB and TX names, aliases, ports, protocol, TLS certificate names, trust and pinning. In the isolated VM, override DNS or hosts entries for the original Delphi library. Verify actual connections reach only the intended test services with TLS verification intact. Block outbound access to live services and confirm failed test endpoints cannot fall back. If redirection is incompatible, rewrite the connection layer in a test library and verify its wire behavior against approved evidence.
4. **Check clocks.** Inventory application time reads, database server functions, defaults and triggers. Confirm a boundary test observes the same instant, timezone and precision from both application and SQL. Use isolated clock controls or injectable sources. Never change a shared host clock. Block historical comparisons if a relevant source still reads live time.
5. **Map ownership.** Trace the first transaction through DB calls, TX requests and later reads. Record which component owns each state change, where it persists, and when it commits or rolls back. Identify observable success, rejection and retry behavior. Document gaps before interpreting agreement.

## Configure the protected job

These illustrative keys describe a private configuration contract. The public CI does not consume them. Replace placeholders privately. Omit optional keys when unused.

```yaml
trigger:
  revision: "<repository-commit-sha>"
  historical_time: "<optional-ISO-8601-instant>"
runner:
  restore_ref: "<approved-full-CAT-test-restore>"
  db_route: "<original-db-name>:<port>"
  tx_route: "<original-tx-name>:<port>"
  entry_or_event: "<optional-fixed-invocation>"
  tx_model: "<reviewed-first-transaction-version>"
  resource_group: "<shared-route-or-database-lock>"
```

Keep runner settings under protected control. Bind both builds to resolved revisions and record toolchain versions. Use a protected Windows Runner with isolated execution, test-only identities and restricted artifact retention. Keep restore credentials and CI control tokens outside application processes. Serialize the entire prepare-through-cleanup interval for shared routing or databases, including across projects sharing those resources.

## Run both sides for every revision

1. Resolve a single clock value for both runs, using the requested historical instant when supplied. Record the invocation and time policy. No human or agent chooses cases, rows or batches per run. Do not extract a subset. Run the normal queries on the full writable test copy.
2. Initialize a job-scoped stateful TX mock. Derive known starting values from CAT where the mapping is established. For missing MES-owned state use an approved MES test export, specification or interaction evidence. Label any explicit synthetic assumption and limit the conclusion accordingly. If required state is still unknown, stop and report it.
3. Implement only the first transaction's observed semantics. Validate requests and model responses, errors and transitions so later calls see the correct state. Write to CAT only where the real service owns that write. Leave application writes to the application. Fail on unknown TX even if the caller ignores the error.
4. Run legacy Delphi and capture a new baseline from independent DB and TX observers. Reset the database, mock and clocks or switch to separately initialized identical writable copies. Verify the starting state before running C# with the same invocation and time. Never feed the candidate the legacy end state or reuse a previous job's baseline.
5. Compare the complete interleaved sequence of DB and TX requests, parameters, returned rows in order, responses, errors and transaction boundaries. Check downstream decisions, exit status and affected final DB and mock state. Report the first mismatch and retain the full sanitized diff. Treat incomplete observation as inconclusive.

## Verify coverage and hand off

- Record eligible work and completed transaction counts. Report matching idle runs as zero work without transaction coverage. Require a covered state-changing path before claiming equivalence. On a fresh reset, deliberately suppress a state-changing candidate TX and require a failing comparison identifying the omission. Check the downstream and final-state differences expected from that transition.
- Return a manifest with revisions, restore identity, clock, invocation, routes, model version and assumptions, plus sanitized traces, state deltas, coverage, negative-control result, JUnit and diff as restricted GitLab artifacts. Publish diagnostic evidence on failure too. Remove temporary routes, writable copies and mock state even on failure. No new central data store is required.
- In one shared Multica sandbox, PM writes the specification to a local file. Reviewer checks it against source and ownership evidence before Builder starts. Builder hands off the revision and artifact links through Multica. Reviewer checks the matching revision and coverage, then Leader records the decision. Use local files and Multica for handoffs. MCP is optional for external tools only. Keep secrets and raw company records out of prompts and logs. Stop before merge or deployment unless separately authorized.
