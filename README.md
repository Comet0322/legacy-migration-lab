# Legacy Migration Lab

## Company workflow on a Windows Runner

The proposed company check runs legacy Delphi and its C# replacement from the same starting state. Each GitLab job computes a fresh legacy baseline. This checkout implements the [historical Linux lab](#historical-linux-lab) only. The Windows and MES integrations still require company inspection and validation.

```mermaid
flowchart TD
  A["Multica agents share local files in one sandbox"] -->|Submit revision| G["GitLab trigger"]
  G -->|Repository revision and optional historical time| W["Protected Windows Runner"]
  W --> I["Prepare identical invocation, clocks and initial TX state"]
  D[("Full approved CAT test restore")] --> I
  I --> L["Run Delphi with writable copy A and fresh TX mock"]
  L --> B["Record this job's legacy baseline"]
  B --> R["Reset DB, TX state and clocks or switch to identical copies"]
  R --> C["Run candidate with the same invocation"]
  B --> V["Compare ordered DB and TX interactions, outcomes and final state"]
  C --> V
  V --> E["GitLab artifacts with coverage, traces and diff"]
  E --> A
```

The legacy program finds its own work through normal queries against the full restored CAT test database. Nobody selects cases or extracts a subset for a run. Configure a deterministic entry point or input event only if the program needs one. Keep the database on existing company infrastructure if appropriate. Serialize jobs sharing routes or a writable database.

Prefer the original Delphi library with isolated Windows VM hostname overrides once both DB and TX connections pass name, port and TLS checks. Otherwise use a test library. The job's stateful TX mock models only the first transaction and rejects unknown calls. Initialize it from CAT when possible. Document any MES evidence or synthetic assumptions needed to fill gaps.

A matching idle run shows zero work. Require an observed transaction and prove that omitting a state-changing TX fails comparison. Keep evidence in restricted GitLab artifacts without adding a central data store. Multica agents share files and coordinate through Multica. Use MCP only for external tools where needed.

See the [company onboarding skill](skills/company-migration-onboarding/SKILL.md) for setup checks, configuration examples and acceptance criteria.

## Historical Linux lab

A synthetic warehouse transaction shows how to check a Pascal-to-C# migration against observable behavior. At midnight UTC an unplaced item becomes due. Does the new implementation send the same command, with the same arguments, in the same order?

[Pascal source](examples/simple-transaction/Main.pas) · [C# candidate](examples/target/Program.cs) · [Boundary trace](fixtures/boundary.jsonl) · [Company onboarding skill](skills/company-migration-onboarding/SKILL.md)

### Reproduce locally

Use a clean Git clone on Linux x86-64. Tested on Ubuntu 26.04 with Python 3.14, Git, Docker Engine with Compose v2-compatible commands, Free Pascal 3.2.2 with fpjson, .NET SDK 10.0.116 and runtime 10.0.16. The runner expects Ubuntu's `/usr/lib/dotnet` layout and shared libraries listed in [runtime_mounts](testing/runner.py). Use a local Docker daemon with bind mounts. Builds run on the host, so use trusted source on a disposable test machine.

```bash
git clone https://github.com/Comet0322/legacy-migration-lab.git
cd legacy-migration-lab
fpc -iV
dotnet --version
docker compose version
docker pull postgres@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d
python3 testing/accept.py .lab/accept
cat .lab/accept/gate.json
cat .lab/accept/full/{junit.xml,diff.json}
```

Choose a new output directory on each run. Allow several minutes. The acceptance script deliberately prints `failed` for negative controls. Expect exit zero, a final gate status of `passed`, four Full tests and an empty diff. The script rejects spoofed stdout, wrong order, missing or extra sends, invalid requests, timeouts and corrupted artifacts. See [accept.py](testing/accept.py) for the assertions and [reference](testing/reference/Program.cs) for the fault injector.

After preloading the image, `python3 testing/accept.py .lab/offline --offline` rebuilds fixtures from [saved SQL rows](fixtures/expected.rows) and skips live capture and SQL verification. Docker is still required for replay. Git revisions and runtime hashes bind each new snapshot and Golden. Their IDs can differ from another checkout or toolchain.

### Historical Phase 4 architecture

This diagram records the earlier synthetic design. The public checkout runs the capture, replay and SQL paths locally. The private coordination and delivery services are represented by examples.

```mermaid
flowchart TD
  L[Multica Leader] -->|delegate| PM[PM]
  L -->|delegate| R[Reviewer]
  L -->|after Gate A| B[Builder]
  L --> M[Role-scoped MCP gateway]
  PM -->|versioned spec| M
  R -->|Gate A and Gate B| M
  B -->|Git bundle and MR request| M
  M -->|read-only capture| DB[(Legacy PostgreSQL)]
  DB -->|ordered procedure results| S[Pinned snapshot]
  M --> G[GitLab central CI and candidate MR]
  G --> J[Protected GitLab Runner]
  J --> P[Pascal baseline]
  J --> C[C# verification]
  S --> F[Per-case FIFO mock broker]
  P -->|Query and Send| F
  C -->|Query and Send| F
  F -->|Legacy events| H[Golden manifest and traces]
  F -->|candidate events| D[Ordered comparator]
  H --> D
  D -->|Full JUnit and diff| V[Verification evidence]
  J -->|same candidate SHA| SQL[(Clean PostgreSQL)]
  SQL -->|procedure results| V
  V --> M
  V --> X[Protected Delivery Check]
  G -->|open MR and review revisions| X
  X -->|decision| L
```

1. **Capture.** Compose starts a temporary, network-disabled PostgreSQL 16.16 database with synthetic [seed data](synthetic-data/seed.sql) and [Legacy SQL](examples/simple-transaction/db/migrations/001.sql). A restricted reader issues four CALLs in a read-only repeatable-read transaction. The harness checks privileges, procedure text, schema and ordering, repeats capture for determinism, then discards the databases.
2. **Golden.** FPC compiles the Legacy program in Delphi mode. Each isolated replay receives a FIFO endpoint, case and fixed clock. The [broker](testing/broker.py) validates requests against the snapshot and records responses itself. Only diagnostic output goes to stdout. Two baseline manifests must agree and the resulting events must match the reviewed traces in [fixtures](fixtures).
3. **Candidate.** The C# adapter uses the [same API contract](knowledge-base/api-mapping.json). Quick checks normal and multi. Full adds empty and boundary. The [comparator](testing/comparator.py) checks event sequence, types, parameters and responses. A separate clean database applies [candidate SQL](examples/target/db/migrations/001.sql) and compares returned rows. Local acceptance checks SQL before replay. Protected CI ran SQL after Full passed.
4. **Review.** Leader pins the evidence. PM writes the spec. Reviewer compares it with Pascal, SQL and traces at Gate A and returns omissions to PM. Builder implements the approved spec, runs Quick and submits a candidate. GitLab Runner executes the centrally controlled jobs and produces evidence. Reviewer inspects the exact head, code, SQL and passing report at Gate B. Leader requests a protected Delivery Check that revalidates the open MR, unchanged base and head, approvals, job bindings and pins. Delivery leaves the MR open.

### Recorded Phase 4 results

| Check | Observed outcome |
| --- | --- |
| Gate A | First draft rejected for incomplete branch and ordering rules. Revised specification passed independent review. |
| Quick | 2/2 passed even with an intentionally exclusive time filter. |
| Full #51 | 3/4. At the inclusive boundary, sequence 2 lacked `HoldItem(44, "unplaced")`. SQL was skipped. |
| Full #52 | After the fix, 4/4 and same-head SQL passed. Reviewer approved Gate B. |
| Delivery #54 | Passed. A stale MR head was rejected in a separate check. No merge or deployment. |

The exercise used controlled faults. Qwen3 stalled during coordination and the team switched to an authorized Claude Code Sonnet fallback. Four manual technical retries were needed. These are historical private-run results. Running the local suite does not repeat the model sessions, human intervention or protected delivery.

### Integration examples

- [GitLab CI](.gitlab-ci.yml) runs synthetic acceptance manually on a protected ref using a dedicated shell runner tagged `migration-lab` with the prerequisites above. Use a fresh trusted checkout. Never give untrusted submissions a shell runner with Docker access. Private CI used a separate protected project, confined compilation and replay ([isolated.py](testing/isolated.py), [confine.py](ci/confine.py)), and independent SQL and delivery jobs.
- [MCP](gateway/server.py) exposes three read-only stdio tools for mapping lookup and fixture inspection. Run the following from the root. Configure an MCP client with the resulting virtual environment's Python executable and the absolute path to `gateway/server.py` as its argument.

```bash
python3 -m venv .lab/mcp
.lab/mcp/bin/python -m pip install -r gateway/requirements.lock
.lab/mcp/bin/python gateway/smoke.py
```

- [Multica Squad](squad/squad.md) and [role instructions](squad/roles) illustrate the private workflow. The roles assume a private workspace helper, roster, authenticated gateway and tools for capture, reviews, publication and delivery. Those operations are absent from the public stdio server. See the [onboarding skill](skills/company-migration-onboarding/SKILL.md) for adaptation steps.

### Limits and provenance

One console transaction, a single C# source file, ASCII identifiers, fixed UTC seconds, read-only queries and stateless successful sends. No evidence covers a held item with a NULL bin, empty strings, failed sends, business exceptions, writes, rollback, concurrent squads or actual company data. Trace agreement describes the tested cases only.

This repository contains synthetic source and selected synthetic expected outputs. Private history, credentials, service state, agent transcripts and raw CI archives are excluded. Dependencies are installed separately under their respective licenses. No project-wide license is granted here.
