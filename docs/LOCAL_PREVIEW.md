# Hopbraid local preview

Discover. Compose. Execute.

This archive contains a Python wheel, a prebuilt workbench, an SDK example, dependency notices, a technical review and a redacted research kit. It is a development preview for a single trusted operator. The investigations use synthetic data. There is no public release, hosted service or production authentication.

## Start on macOS or Linux

Extract into an empty private directory. Open a terminal there. Install Python 3.11 and choose either uv or the standard venv and pip tools. No Node installation or model is needed. The first setup can download locked Python dependencies if absent from the local cache. No API credentials are required.

```sh
shasum -a 256 -c SHA256SUMS
uv venv --python 3.11
uv pip install --python .venv/bin/python --require-hashes -r requirements.txt
.venv/bin/python -I checks/studio_server.py
```

If you use pip, start in a fresh extraction and run this sequence instead.

```sh
shasum -a 256 -c SHA256SUMS
python3.11 -m venv .venv
.venv/bin/python -I -m pip install --disable-pip-version-check --require-hashes --only-binary=:all: -r requirements.txt
.venv/bin/python -I -m pip check
.venv/bin/python -I checks/studio_server.py
```

If no compatible wheel is available, leave hash checking enabled and use a supported interpreter and platform. Installation requires access to dependencies in a cache or on a package index. The ZIP alone is insufficient for a new offline machine.

Open http://127.0.0.1:19485 in a browser on the same machine. Press Ctrl C to stop the server. Use the last command to restart it. The manifest detects changed files. It does not authenticate the distributor. Compare the outer ZIP digest with a trusted copy before running the preview.

## Reopen on macOS

Once installed, stop any running Studio instance and double-click **Open Hopbraid.command** in the extracted folder. Leave its Terminal window open while using Studio. Press Control-C there to stop it. The browser opens only after the local server binds successfully. If your archive tool did not preserve execute permissions, use the terminal command above. Keep the installed folder in place. A virtual environment can depend on its original location.

## First investigation

1. In Studio inspect the recorded failure. Global reference 46 was passed as a local number, yielding the wrong revision.
2. With the default hidden resolver and pause handling, select **Pause after source**. Change planning to incremental and choose **Branch from checkpoint**. Open **Compare read with development failure**. The local control resolves issue 5.
3. Select a graph edge and **Inspect selected event**. Return via **Locate in Studio**. Replay never dispatches the recorded actions.
4. To exercise approvals on this fixture, select **Prepare or inspect local follow-up**. Inspect the arguments, choose **Approve**, then explicitly execute. This creates one synthetic record in the local SQLite journal. If execution is interrupted, inspect the existing receipt. Never repeat an uncertain write.
5. In Research, choose the ambiguous clarification endpoint and **Disagreeing pairs**. The interrupted producer attempt and its lexical partner account for the observed difference. Extract the bundled workbench/dist/hopbraid-pilot.zip separately to run the offline checks described inside it.

## SDK, CLI and HTTP

See the [planning reference](PLANNING.md) for wire contracts, the runnable missing-producer example and managed read boundaries.

Compile a plan without dispatching operations. Run the following from the extracted directory.

```sh
.venv/bin/hopbraid plan examples/lookup.json
.venv/bin/python -I -c 'from pathlib import Path; from hopbraid.sdk import plan_json; print(plan_json(Path("examples/lookup.json").read_bytes()))'
curl --fail --silent --show-error -H 'X-Hopbraid: studio' -H 'Content-Type: application/json' --data-binary @examples/lookup.json http://127.0.0.1:19485/api/v1/plan
```

All three accept the same read-only planning request. The fixed local identity has demo.read access. A valid response includes the plan, selected operations and retrieval order. An unresolved requirement is not permission to execute. The HTTP service accepts the exact loopback host and requires the Studio header. Keep it private. The optional MCP integration and framework tests require the [source checkout](https://github.com/mzayan-bit/Hopbraid).

## Back up before moving or upgrading

Use new destination paths. Keep the snapshot protected. It includes intermediate results, approvals, budgets and local synthetic effects.

```sh
.venv/bin/hopbraid --db artifacts/studio.sqlite backup artifacts/snapshot.sqlite
.venv/bin/hopbraid --db artifacts/recovered.sqlite restore artifacts/snapshot.sqlite
.venv/bin/python -I checks/studio_server.py --journal artifacts/recovered.sqlite
```

Stop the old service before launching the restored copy. Reopen **Recent runs** and check recorded evidence. Do not run two copies of a restored approval ledger. Treat unknown outcomes as unresolved until checked against the receiver. Configuration preferences are stored separately in your browser.

Backup and restore check SQLite integrity, replay each recorded run and check the available review tables for inconsistent checkpoints, reservations and receipts. These checks assume a trusted source. They cannot detect every edit or prove that a snapshot is current. An older copy can predate a successful write. Before any new dispatch, compare with the authoritative receiver and keep the original ledger protected. If verification fails, preserve both originals, use a fresh destination and investigate the discrepancy. Never edit a decision or erase an intent to unblock execution.

## Boundaries

Keep the server on loopback. Do not use the internal container bind option on a host. The UI has no account isolation or remote credential manager. Local controls use deterministic fixtures. They do not implement arbitrary tool execution or hosted inference. The network tests cover selected routes and a separate sandbox probe. This application does not guarantee OS-wide offline operation.

See TECHNICAL_REVIEW.md and workbench/dist/notices.txt for scope and runtime dependencies. The Python dependencies themselves are installed separately. Redistribution, public release and a project license decision are outside this preview.

## Run a network-restricted example on macOS

After installation, use a disposable journal to check a hidden mapping, an approved synthetic follow-up, restoration, historical replay and a clarification. This command confines the example process for its lifetime. It requires the macOS sandbox tool. If the command fails, stop and investigate before relying on the restriction.

```sh
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' .venv/bin/python -I checks/local_session.py
```

To verify the boundary use `.venv/bin/python -I checks/network_boundary.py`. The parent starts a loopback receiver. The same workflow runs in four fresh workers. Expect connected, denied, denied, connected. Only the middle pair is confined. This test is separate from interactive Studio. It does not cover the browser, external model services or third-party plugins. The synthetic approval is scripted for this disposable example only.
