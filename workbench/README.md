# Contract explorer

Use Node 24 (tested with the version in `.node-version`). Run `make workbench` at the repository root. Run `npm run dev` from this directory to inspect the six wire contracts. Repeat `make schemas` after editing a Python model.

The build includes only generated JSON Schema. No user records, tool invocations or experiment results are bundled. Custom validators, such as cycle detection, still run in Python.

## Visual foundations

Use 4 px spacing increments, system type and monospace identifiers. Teal indicates selection, amber pending evidence and red failure. Include a text or shape cue as well. Support keyboard navigation, responsive panels and both system themes. Avoid remote assets.

With Chrome installed, run `npm run check` here to test the built UI against the exported catalog in both themes at three viewport widths. The test fulfills page requests from local files.
