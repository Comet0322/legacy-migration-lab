---
name: company-migration-onboarding
description: Adapt Legacy Migration Lab to a first private Delphi-to-C# transaction with a CAT DB snapshot, reviewed Golden traces, GitLab Runner, MCP and a Multica Squad. Use when onboarding company source or designing its acceptance workflow.
---

# Onboard one private transaction

Work from the repository root. Keep the public clone synthetic. Before importing anything, use a separate private repository with an approved remote and restricted artifact store. Confirm rights to source, compiler, schema, test data and model processing. If access is missing, exercise only the synthetic path and identify the missing integration.

## Establish the proven baseline

Run the README acceptance command. Inspect `.lab/accept/gate.json`, `full/diff.json` under the same directory and `fixtures/boundary.jsonl`. The lab supports one query and ordered synchronous sends. The following substitutions require private implementation and validation. The lab has no CAT connector or Delphi compiler distribution.

## Define the private inputs

1. Record one transaction ID, business owner, source and target Git revisions, procedure version, clock, timezone, input cases and allowed output fields. Inspect `git remote -v` locally before copying. Never include credentials in a URL. Use approved local checkouts and an explicit file list. For a compatible console entry point and single-file target, set DELPHI_ENTRY and CSHARP_ENTRY to the reviewed files in those checkouts.

```bash
install -m 0644 "$DELPHI_ENTRY" examples/simple-transaction/Main.pas
install -m 0644 "$CSHARP_ENTRY" examples/target/Program.cs
git diff --stat
```

2. For a Delphi project, preserve the .dpr, units, defines, code page, framework and dependency versions in private storage. Extract a console adapter for the transaction. Change `testing/runner.py` build and execute paths for a licensed Windows runner if FPC Delphi mode is incompatible. Replace Linux FIFO isolation with an equivalent isolated transport before using that runner. For multi-file .NET change `libraries/csharp/Probe.csproj`, source staging, `testing/isolated.py` and `testing/harness.py` target_info to bind every input. Check compiler and runtime hashes in versions.
3. Map the real procedure and transaction codes in `knowledge-base/api-mapping.json`. Replace public.list_due(batch, at_time) and HoldItem/ReleaseItem(item_id, reason) with exact IN, OUT, return and error semantics. Document NULL versus empty, decimal precision, encoding, row order, time boundaries, retries and state. Update `libraries/pascal/Warehouse.pas`, `libraries/csharp/Warehouse.cs`, `testing/artifacts.py` FULL, QUICK, TX, fixture and snapshot_info, `testing/broker.py` dispatch and `testing/harness.py` validate_trace together. Reject unmapped calls. Implement a resettable state model before claiming write or rollback equivalence.
4. Replace both `examples/simple-transaction/db/migrations/001.sql` and `examples/target/db/migrations/001.sql` with reviewed versions. Adapt `synthetic-data/seed.sql` for disposable masked test data only. Update test assumptions in `testing/accept.py`, including expected IDs, reference SQL and negative controls. Commit reviewed inputs privately before capture.

## Put CAT behind the private mock

A dedicated private capture job alone may read an approved CAT test replica. Use a restricted read-only identity, procedure allowlist, statement timeout and consistent snapshot. Inspect procedures for side effects before execution. Route writing procedures to a disposable clone. Never run the lab seed or migration on CAT.

Replace the Compose invocation in `testing/artifacts.py` capture and the four CALLs in `synthetic-data/capture.sql` with the approved driver and parameterized calls. Verify database version, privileges, isolation and procedure source. Mask identifiers consistently before persistence. Preserve relationships and boundary cases. Bind the manifest to schema, SQL, source revision, case hashes, masking version and fixed clock. Keep raw extracts out of logs and artifacts. Close the connection and revoke capture access before replay. Both programs receive only the per-case mock endpoint. Test that unknown requests fail and that neither runtime can reach CAT.

## Regenerate and approve Golden

The commands below use the lab CLI after the private adapters are implemented. For synthetic capture alone, start Compose and load seed and Legacy SQL as in `testing/accept.py` database first. Set PRIVATE_RUNS to a restricted directory outside Git. Run in Bash.

```bash
set -euo pipefail
umask 077
run=$(mktemp -d "${PRIVATE_RUNS:?}/migration.XXXXXXXX")
./migration-test capture --out "$run/snapshot"
sid=$(sha256sum "$run/snapshot/snapshot.json" | cut -d' ' -f1)
base=(--snapshot "$run/snapshot" --snapshot-id "$sid")
for pass in first repeat; do
  ./migration-test baseline "${base[@]}" --out "$run/$pass"
done
cmp "$run/first/golden.json" "$run/repeat/golden.json"
sha256sum "$run/first/golden.json"
```

Inspect trace.jsonl, exit.json, raw.log and summary.json per run. Have an independent reviewer and business owner reconcile the Legacy traces to source, mappings and masked inputs. Record approval, hashes, toolchain and revisions in protected storage. Promote an immutable snapshot and Golden together. Never refresh expectations from the target or automatically accept changed outputs. On drift, stop and review a new version.

## Wire private delivery and verify

- Configure a dedicated protected GitLab Runner. Start with `.gitlab-ci.yml` for trusted synthetic tests. Separate protected baseline, verify, SQL and delivery jobs in central CI. Keep candidate code away from runner credentials, host Docker access and central configuration. Use an isolated executor for untrusted builds. Fetch only the reviewed SHA. Restrict artifact access and retention.
- Configure masked protected file variables such as CAT_DSN_FILE only for capture, GITLAB_TOKEN_FILE for the gateway and separate MCP_TOKEN_FILE values per role. These are suggested adapter inputs. Read file contents inside the authorized process, disable shell tracing and rotate after exposure. Never send tokens, raw rows or unapproved source to model providers.
- Test `python gateway/smoke.py` in the MCP environment. Extend `gateway/server.py` privately with authenticated transport, server-side project and ref allowlists, per-role authorization and audit logs. Use `squad/squad.md` and `squad/roles/` as Multica instructions. Bind each role to its own identity and workspace. Replace example paths and roster links. Deny a Builder review request and a Reviewer push in staging before enabling writes.
- Leader pins inputs. PM writes the spec. Reviewer performs Gate A against source, traces and unknowns. Return omissions to PM and require a fresh verdict before Builder starts. Supply APPROVED_SNAPSHOT and APPROVED_GOLDEN from the protected approval record in the same shell.

```bash
test "$sid" = "${APPROVED_SNAPSHOT:?}"
for suite in quick full; do
  ./migration-test run "${base[@]}" --golden "$run/first" \
    --baseline-id "${APPROVED_GOLDEN:?}" --target examples/target \
    --suite "$suite" --out "$run/$suite"
done
cat "$run/full/diff.json" "$run/full/junit.xml"
```

Require the complete expected case count, empty diff, passing JUnit and ordered calls for the first transaction. Apply target SQL from that same SHA to a fresh isolated database and compare every procedure result with the pinned snapshot. Prove a missing call fails. Reviewer records Gate B on code, SQL, report, spec and head. Leader independently rechecks the open MR, unchanged base and head, both approvals and successful jobs. Reject stale evidence. Report gaps and stop before merge unless separately authorized.
