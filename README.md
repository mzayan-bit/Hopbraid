# Hopbraid

**Discover. Compose. Execute.**

Retrieval-Augmented Capability Intelligence and Semantic Composition for Autonomous Agents

Hopbraid investigates a failure that survives schema validation. Two tools can accept integers called `id` while referring to entirely different records. What evidence should an agent require before it connects them?

This repository is in early development. There are no validated benchmark or production-readiness claims. The Python library lives under `src/hopbraid`. Research cases, optional integrations and the workbench stay outside the core dependency path.

See the [planning reference](docs/PLANNING.md) for wire contracts, the runnable missing-producer example and managed read boundaries.

## Build a local preview archive

Use a reviewed, trusted Git index. Run `python3 checks/package_preview.py artifacts/preview.zip --browser` with uv, Python 3.11, Node 24, npm, Make and Chrome installed. The script builds staged content in a temporary checkout, creates a wheel and static workbench, installs the archive into a second clean directory and runs browser checks there. The output path must be new. Drop `--browser` for an installation and planning smoke test only. No upload, tagging or publication occurs.

After extraction follow the [local preview guide](docs/LOCAL_PREVIEW.md). The [technical review](docs/TECHNICAL_REVIEW.md) summarizes the pilot, negative findings and limitations. Compare outer SHA-256 digests between two independent builds to check local reproducibility. Build tools and dependency caches can vary across machines.

## Preview rehearsal

From a fresh checkout, use Python 3.11, uv, Node 24, npm, Make and Chrome. Leave loopback port 19485 free. Run `make check-preview` to test the native application. The command installs the locked dependencies and optional framework checks, builds the workbench, verifies public pilot arithmetic and the offline export, tests isolated recovery and transfer controls, checks all four planning interfaces, runs two managed routes and exercises the browser. It uses synthetic data and local services. It never requests model inference. The initial dependency installation requires network access.

On macOS, run `make check-boundary` separately to exercise the sandboxed child-process probe. With Docker running, use `sh checks/restore_volume.sh` for the separate-volume rehearsal. The native suite does not certify external provider availability, hosted writes, tenant isolation or OS-wide offline operation.

## Local verification

Install uv and Python 3.11.15. From the repository root run `make check`. The first sync downloads locked dependencies. Tests require no model, API credentials or paid service.

For a library-only environment run `uv sync --locked --no-dev` and `.venv/bin/python -I -c "import hopbraid"`. Use `make check` again to restore development tools.

Keep local artifacts and credentials out of commits. Use only synthetic or explicitly authorized inputs when evaluating tools.

## Optional compatibility checks

- `make check-mcp` installs the locked MCP extra and calls a synthetic tool over local stdio.
- `.venv/bin/python -I checks/ollama_local.py generate` validates a structured Qwen3 8B reply.
- `.venv/bin/python -I checks/ollama_local.py embed` checks a finite nonzero vector from all-minilm.

The last two commands require Ollama and their respective preinstalled models. Set `OLLAMA_MODELS` to a local model directory if needed. Each check starts and stops its own server on loopback port 19483, with cloud features disabled. No model downloads occur in these checks. They establish protocol compatibility only, without certifying network isolation or retrieval quality.

## Further checks

Run `make check-core` to install the locked package into a temporary environment without development, web or MCP dependencies. It checks JSON round trips and rejects unknown wire versions away from the source checkout.

Run `make workbench` with Node 24 to build the [contract explorer](workbench/README.md) from the Python schemas. See [the research controls](research/README.md) for the synthetic record example.

## Local execution boundaries

`make check-route` exercises a scripted local MCP → Python → OpenAPI investigation against [synthetic data](research/README.md). It needs a loopback listener and the MCP extra.

`make check-boundary` is a macOS experiment using sandbox-exec. A local TCP receiver must see the positive control before and after two independently launched network-denied processes. All four processes validate a local Hopbraid record. A missing sandbox or a failed control invalidates the test. This only checks the tested Python process against the local receiver. The workbench, model runner and all transport paths have not been certified offline.

## Approval recovery

The SQLite checkpoint store persists pending operations with protected content references. Restoring a snapshot never invokes the operation. A trusted host supplies the reviewer set. Recording a decision does not dispatch the approved tool or guarantee exactly-once delivery. Current policy and pending external effects still require runtime checks.

Run `make check-interrupt` for a separate, optional LangGraph SQLite comparison. It runs suspension, inspection and explicit resumption in three fresh interpreters, using a temporary database and synthetic receipt. The interrupted node begins twice, while the approved fixture effect runs once. Keep side effects after the review boundary. This check does not simulate a crash after an external write.

## Inspect a synthetic investigation

After `make check`, run the deterministic control. Copy the run ID printed on the first line into the replay command.

```sh
.venv/bin/hopbraid demo 1C --control
.venv/bin/hopbraid replay RUN_ID
.venv/bin/hopbraid demo 1D --control
```

The graph links source, mapping, issue and report by SQLite event sequence. In 1C the source reference 46 maps to project number 5. In 1D the control asks for the missing number. This demonstration stops there. Playback uses recorded events only. Place `--json` or `--db PATH` before the subcommand to inspect structured data or select a separate database.

For model decisions, use a trusted local Ollama instance with qwen3:8b installed, started with `OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:19483 ollama serve`. Omit `--control`. Only use these synthetic fixtures. The demo has a fixed local provider and fixed read permissions. See the [development timing report](research/day03.md) for failure cases, accounting and replication.

## Explore retrieval

Run `make workbench`, then `cd workbench && npm run dev` with Node 24. Capability Explorer compares four recorded rankings on a synthetic registry. Pin a tool to compare schemas. See the [retrieval screen and replication instructions](research/day04.md).

## Run Workflow Studio

With Node 24, Python 3.11 and uv installed, run `make studio` from the repository root and open [the loopback workbench](http://127.0.0.1:19485). Use only synthetic goals. Stop with Ctrl+C. The Vite frontend alone displays recorded data and has no execution service.

1. Inspect the [first model error](research/day05/README.md) in the timeline.
2. Run the hidden-resolver control. Select the edge from resolve.number to the read input. Compare the returned number with the recorded argument. Select the remote branch to see the policy denial.
3. Select Replay journal to load the same run from local SQLite. Try Missing evidence to see unresolved and blocked steps while the independent log branch completes.

The server matches keywords to eight synthetic goals. It returns the completed event stream or a waiting snapshot. It has no user authentication, arbitrary tool execution or live model dispatch. Keep it on loopback. The transfer guard trusts host classification and applies to configured routes only. This demo does not certify offline isolation. Local journals live in artifacts/studio.sqlite.

## Reproduce the Day 6 decision

See [the matched control study and decision](research/day06/README.md). After `make check`, run `.venv/bin/python -m research.replay_controls` to verify the synthetic comparisons and `make check-recovery` to exercise recovery after a controlled issue write. Both use temporary local storage and require no model or external service.

The experimental effect journal accepts host-authorized operations with current permissions, evidence references and budget snapshots. Use a distinct branch for each logical occurrence of the same operation in a run. A renewed approval for the same occurrence retains its operation key. The host must supply fresh state and trusted adapters. Budget reservation here is per snapshot. Shared workflow-wide scheduling and integration with real write adapters remain pending.

## Clarify a missing input

In Workflow Studio, choose Missing evidence and Pause for input. The local demo asks which issue number belongs to the project and revision. Supply a confirmed number only when you have the missing fact. For the first synthetic deployment, the fixture author can confirm 5. The journal keeps the original blocked steps and labels the subsequent read as assisted. Open waiting run restores the latest waiting run saved in this browser. Proposal only ends with findings and a recommended next step without creating a waiting job.

Studio uses the local operator identity on loopback. Its deterministic controls and the separate [frozen transfer pilot](research/transfer/PROTOCOL.md) have different purposes. The public pilot checksum verifies the manifest. Full regeneration requires the private bundle retained on the research machine.

## Branch a development investigation

In Workflow Studio select Pause after source, change Planning or Uncertainty, then select Branch from checkpoint. A child keeps the original fixture goal and source snapshot. Open Plan changes to inspect stage revisions, reuse and invalidated descendants. Reopen the waiting parent to try another branch. The checkpoint boundary is limited to immutable synthetic source and log reads. The parent remains unchanged. See the [paired planning screen](research/day08/README.md).

## Compile a read plan

Run `make check` and then `.venv/bin/hopbraid plan examples/lookup.json`. The shared planner matches declared semantic fields within the same workspace. It returns a versioned plan, ranked IDs and a step-to-capability map. Unknown producers yield explicit requirements. No adapter is invoked during planning.

```python
from pathlib import Path
from hopbraid.sdk import LOCAL, PlanRequest, compile_plan

request = PlanRequest.model_validate_json(Path("examples/lookup.json").read_bytes())
compiled = compile_plan(request, LOCAL)
print(compiled.plan.plan_id, compiled.operations)
```

The local demonstration identity has only demo.read. The Studio server accepts the same JSON at POST /api/v1/plan with the X-Hopbraid header set to studio. The optional MCP extra exposes a stdio server via `uv run --locked --extra mcp python -m hopbraid.mcp_server`. Its plan tool takes one string named request_json. Use `make check-parity` to compare all four responses locally. The fixed local identity and origin checks do not provide multi-user authentication.

Use `make check-managed` for a synthetic read across MCP stdio, a trusted Python resolver and a loopback OpenAPI service. The host assigns semantic fields to reviewed wire contracts and supplies a current identity on each read. The managed API compiles from the registry each time. Never treat a client-authored plan as an execution grant. Only flat read contracts are supported by this example.

## Inspect the transfer pilot

Choose Research in the workbench. Select a metric and family, then filter to failed attempts or inspect a redacted record alongside its paired outcome. The [pilot report](research/transfer/README.md) covers missing data, controlled outages and the absence of a measured safety improvement. Run `.venv/bin/python -m checks.verify_pilot` to recompute the published estimates offline.

### Framework planning examples

Run `make check-frameworks` with uv and Python 3.11. The [example](examples/framework_planning.py) passes a local request through a LangGraph node and the OpenAI Agents SDK function-tool invocation boundary, then checks both serialized plans against the library. The optional framework dependencies install separately. Tracing is disabled. No model, credentials or execution worker are needed.

### Local Compose preview

With Docker running, use `docker compose up --build --wait` and open http://127.0.0.1:19485. The first build downloads base images and dependencies. The container serves the synthetic workbench and planning endpoint with a fixed demo identity. Keep it on a trusted development machine and avoid sharing the container network with other services. Only the host loopback port is published. Never use the internal `--container` flag on the host.

The SQLite journal lives in the named studio-data volume. Stop with `docker compose down` and restart with `docker compose up --wait`. Do not use the volume removal option if you want to preserve history. The recovery check below exercises a synthetic investigation across container recreation.

### Generation support

The synthetic pilot used local Ollama. The separate `hopbraid.adapters.generation` module tests single-turn text request and response shapes for Ollama, OpenAI chat, OpenRouter, compatible chat, Anthropic messages and Gemini content. All six translators use synthetic responses in the contract suite. No hosted service was contacted or certified. Structured tool turns, streaming, remote credentials and MLX are outside this check.

Only trusted host code may configure an endpoint. Bind Ollama to local inference only. Other transports are disabled by default and require a verified free route, hybrid mode, public classification and a host review for secrets. These flags cannot validate a remote service or sanitize arbitrary inputs. No hosted transport is installed by the workbench. Missing usage or price stays unknown. Do not retry with an unmetered result or transfer to another provider after an outage.

In Workflow Studio, open **Compare managed reads** to inspect the [recorded synthetic paths](research/managed-evidence.json). The second catalog exposes a Python mirror keyed by global reference instead of the numbered OpenAPI lookup. Expand a step for its input sources and output digest. Both final digests must match the independently resolved full issue, even though all three titles are identical. Reproduce with `make -s check-managed`. The primary plan and capability revision include the ephemeral HTTP port, so compare the citation and output digest across runs.

### Journal backup and recovery

For trusted local SQLite journals, use the installed CLI. Keep backup files private. They contain full demo evidence, including intermediate results. Store an independent copy on protected storage. These commands cover the event journal only. They do not export model files, configuration, credentials or private research data.

```sh
.venv/bin/hopbraid --db artifacts/studio.sqlite backup artifacts/snapshot.sqlite
.venv/bin/hopbraid --db artifacts/recovered.sqlite restore artifacts/snapshot.sqlite
.venv/bin/hopbraid --db artifacts/recovered.sqlite replay RUN_ID
```

The commands use SQLite backup, check database integrity and replay every event prefix before creating a new owner-only file. Choose unused names on a filesystem supporting hard links. Validation catches inconsistent payloads but cannot establish the authenticity of an untrusted file. Stop Studio before switching databases. Preserve the old directory, including SQLite sidecars, and put the verified copy in a new artifacts directory as studio.sqlite.

For Compose, prefix the CLI commands with `docker compose exec -T studio`. Copy a backup out of the volume with `docker compose cp studio:/app/artifacts/snapshot.sqlite ./snapshot.sqlite` into a private directory. To rehearse recovery on an isolated demo project with the native core installed and the loopback port free, run the following from the checkout. Use a new receipt path on every run.

```sh
export COMPOSE_PROJECT_NAME=hopbraidrehearsal
mkdir -p artifacts
docker compose up --build --wait
.venv/bin/python -m checks.studio_recovery begin artifacts/wait.json
docker compose up --no-build --force-recreate --wait
.venv/bin/python -m checks.studio_recovery verify artifacts/wait.json
docker compose down
```

Create the host artifacts directory first if needed. The check compares the complete waiting history, supplies a known fixture answer and verifies the final replay. For native testing run the same two phases around a restart of `make studio`.

### Comparing Studio histories

Open **Recent runs** for the latest local Studio records, or **Replay journal** for the displayed run. Replay reads persisted events only. **Run fresh** resolves the saved synthetic case and repeats authorized reads under its recorded settings. It never imports a previous clarification, checkpoint result or approval.

For a branch, choose **Pause after source**, change planning or uncertainty, then select **Branch from checkpoint**. Only stable source and log observations from this fixture are eligible for reuse. Open **Compare source and current run** to inspect step dependencies, outcomes and revisions. The comparison verifies the source prefix captured at creation, even if that source later receives an answer. Older histories without the prefix digest cannot be compared this way. The demo has no external write path or multi-user authentication.

### Checking the network boundary

Run `make check-transfers` for a loopback receiver with positive controls before and after the test. The fixture expects zero accepted transfers in offline mode, one public OpenAPI GET in local inference mode and that tool plus one public synthetic generation in hybrid mode. It exercises failed local inference, repeated denials, unknown destinations, secret markers and blocked telemetry. The optional policy audit callback receives a configured route ID, mode, classification, purpose, byte count and dispatch state. Use opaque route IDs without credentials. A delivery error does not prove the receiver did nothing.

When registering a loopback OpenAPI read with `local_get`, pass the workflow's `policy` and a host-assigned `level` explicitly. Only `Level.PUBLIC` is eligible for this adapter. Use `None` for unknown data and keep the read blocked. Register only operations whose arguments the host can classify, pin the port independently of the spec and use the registry for grants and schema checks. The gateway scans both the original argument JSON and encoded request target before opening the connection. Offline policy blocks even this loopback GET. Audit callbacks for these reads run on a worker thread. Keep them thread-safe. MCP sessions and Python callbacks remain trusted host code and require separate isolation.

On macOS, `make check-boundary` separately checks a sandboxed child process against a reachable receiver. These checks cover the policy gateway and a test process only. The default Compose service does not enforce OS-wide offline isolation, and arbitrary third-party code is outside this boundary.

### Local approvals and call limits

Set **Call limit** in Studio to 1–12 and run the deployment investigation with the hidden resolver and pause handling. Open **Prepare or inspect local follow-up** to review the exact local record, destination, reason, expiry and remaining calls. Approve, reject or cancel it. Approval alone does not create the follow-up. After a restart, open the same run under **Recent runs**, inspect the request and select **Execute local follow-up**. The only supported write here creates one synthetic record in the local SQLite database. The operator is the fixed demo identity. Do not expose this server to other users.

A pending decision expires after one hour. A stale capability or permission blocks execution. Inspect the decision and receipt history. If dispatch was interrupted, use **Check receipt**. An unknown outcome stays blocked. Never retry by duplicating the request. Proposal-only runs cannot prepare a follow-up. Replay reads history without sending a request or repeating an effect. A new run checks for an identical prior record before offering another write.

Read attempts, clarification reads and a claimed write spend from one run balance. Failed or uncertain attempts stay charged. Reused steps and denied permissions do not consume calls. A checkpoint branch starts with at most its parent's remaining allowance and has its own run ID. Fresh executions have a new limit. These limits apply per run, not across every fork or to provider billing. The standalone managed reader accepts an optional host-owned `Budget` from `hopbraid.runtime.budget`. Initializing the same balance again cannot replenish it. Pending legacy operations without a provable balance fail closed.

To rehearse on an **empty, isolated** Compose installation, use the native environment to run `.venv/bin/python -m checks.review_recovery approve artifacts/review.json`, recreate the service with `docker compose up --no-build --force-recreate --wait`, then run `.venv/bin/python -m checks.review_recovery verify artifacts/review.json`. Keep the same Compose project throughout. This exercise creates one local test record. Use a fresh receipt path and keep it private.

The independent integration in `tests/test_distribution_route.py` resolves the installed Python import namespace `_pytest` to distribution `pytest` through local package metadata, checks its version against the imported library and verifies denial on budget exhaustion. This is a deterministic contract check with hand-declared semantic fields. It supplies no evidence of generalization to unseen providers.

### Navigating evidence

Start `make studio` and open the printed loopback address. Use **Ctrl K** or **⌘ K** to find a workspace, Enter to open the first match and Escape to dismiss the palette.

- **Overview** reads up to 30 recent local Studio runs. Filter waiting runs or open a row in **Inspector**. Select an event, inspect the payload and identity, then choose **Locate in Studio**. **Inspect selected event** returns to the same sequence. **Follow every 4 s** polls read-only journal endpoints while that workspace is open. Refresh retries a failed read. No automatic retry invokes an operation.
- **Configuration** saves planning, ambiguity handling, pause behavior and call limits in this browser. Applying defaults opens Studio. These preferences cannot grant permissions or connect a provider.
- **Capabilities** and **Retrieval** use the recorded synthetic catalog. Select an investigation, cutoff and ranker to inspect its ordering, missing inputs and source contracts. Switching between these two views keeps the current selection.
- **Research** links each paired estimate to its contributing attempts. Select a record and inspect its paired attempt, calls, timing, usage and redacted evidence. Private prompts and hidden labels stay outside the workbench. Frozen research attempts cannot be edited or executed as Studio workflows.
- For a separate development example, use **Open recorded failure in Studio**. With the default hidden resolver and pause handling, select **Pause after source**, change planning to incremental and **Branch from checkpoint**. Open **Compare source and current run** for lineage, then **Compare read with development failure** to compare the recorded issue 46 against the control lookup of issue 5. This starts a deterministic control. It does not claim a new model result. On wider screens use the evidence width slider to resize the inspector.

### Local recovery and privacy checks

Run `.venv/bin/python -m checks.studio_scope` to exercise positive playback, mismatched-workspace rejection, index filtering and an access-log marker through a temporary loopback server. The demo service omits raw HTTP access logs. This test covers the fixed local identity only.

To rehearse moving an approved synthetic operation between independent Docker volumes, free port 19485, install the native environment and run `sh checks/restore_volume.sh`. The script creates isolated Compose projects, stops the source before restoring, verifies a single local effect, and stops both services. It leaves both named volumes and a private temporary receipt directory for inspection. This is a disposable fixture rehearsal. Never operate two copies of a production approval ledger. A restored snapshot cannot establish whether newer external effects occurred.

### Dependency notices

The full native and Compose builds collect the installed Python core and browser runtime license texts. Download them from **Configuration** or read `workbench/dist/notices.txt` after `make workbench`. The collector checks package versions against both lockfiles. It excludes optional integrations, development tools, model weights and base images. Review those separately if distributing them. No license for the Hopbraid project itself is granted by this inventory.

Supply a trusted host callback via `Policy(credentials=...)` returning a tuple of secret strings. Hosted text generation replaces these literals before JSON serialization and checks the outbound body again. The policy rejects configured secret values and common credential markers on routed bytes. It omits unrecognized or sensitive route IDs from audit records. The inventory defaults to empty. Detection is deliberately conservative and cannot catch every encoding or confidential fact. Host review, the destination allowlist, public-only classification and zero-billing checks still apply. No live hosted route is enabled by this demo.

### Profile the synthetic Studio workload

On macOS or Linux, stop Studio and run `.venv/bin/python -m checks.profile_preview` from the checkout after `make check`. Add `--preview /path/to/extracted-preview` to measure a bundle installed into its own .venv. The harness starts a dedicated server on loopback with a temporary journal. It fails if the port is occupied, a control returns the wrong issue, replay differs or recent history is incomplete.

The JSON reports time to bind, server peak resident memory, final database size and median HTTP round trips. Thirty sequential variant C investigations rotate through the three planners. Each is replayed once, then ten requests list the full 30-run history. The measurements include Python and local SQLite work. They exclude the browser, model inference, external adapters and concurrent clients. Use the same machine and background load for comparisons. These are operational measurements on fixtures.

### Exercise the runtime without external networking

From the repository root, run `image=$(docker build -q .) && sh checks/isolated_session.sh "$image"`. The script runs a disposable workflow in a read-only container with only loopback and temporary storage. No ports or host directories are shared. It checks resolution, approval recovery, receipt, replay and clarification. Building the image may require network access. The interactive Compose service uses a different network configuration.

On macOS the packaged preview also includes the worker and receiver check in [the local guide](docs/LOCAL_PREVIEW.md). The sandbox applies to the headless workflow only.
