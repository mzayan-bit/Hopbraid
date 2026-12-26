# Hopbraid workbench

Use Node 24 (tested with the version in `.node-version`). Run `make workbench` at the repository root. Run `npm run dev` from this directory to inspect capabilities or open Contracts for the six wire contracts. Repeat `make schemas` after editing a Python model.

The build includes generated JSON Schema and the checked synthetic retrieval snapshot from research/day04.json. No user records, live adapters or model weights are bundled. Filtering preserves original ranks. Switch investigations, retrieval methods and cutoffs to inspect recorded results. Pin a candidate and select another to compare source declarations. Permission labels describe required grants. Custom validators, such as cycle detection, still run in Python.

## Visual foundations

Use 4 px spacing increments, system type and monospace identifiers. Teal indicates selection, amber pending evidence and red failure. Include a text or shape cue as well. Support keyboard navigation, responsive panels and both system themes. Avoid remote assets.

With Chrome installed, run `npm run check` here to test the built UI against the exported catalog in both themes at three viewport widths. The test fulfills page requests from local files.

## Studio integration test

From the root, build with `make workbench`. With port 19485 free, run `cd workbench && node studio-check.mjs`. This starts the synthetic server, checks origin rejection and actual recorded calls in Chrome, then shuts down the server. It creates local synthetic runs. Use `node check.mjs` separately for the static replay, Explorer and Contracts checks.

Use the root `make workbench` target for the full application build. It generates the research kit after Vite clears the output directory. The Research download includes every redacted attempt regardless of active filters. **Disagreeing pairs** uses the selected endpoint, so disagreements about clarification do not appear as wrong accesses. The public kit verifies reported arithmetic without contacting a model.

### Record the local walkthrough

After `make workbench`, run `node record.mjs` from this directory with Chrome installed and the Playwright FFmpeg executable available. The script needs port 19485 free. It launches an isolated synthetic Studio journal and captures only the new browser page. It checks the two issue revisions and paired evidence before reporting a WebM under the ignored `artifacts/walkthrough` directory. The development failure and pilot evidence are historical. The paused run and incremental branch execute locally during capture. No model, external account or live hosted service is used.
