# Hopbraid planning reference

The planning interfaces consume approved metadata. They perform no inference, discovery over the network or tool dispatch. The separate managed read path accepts a trusted registry. Studio exposes a fixed synthetic investigation.

## Inspect a complete and an incomplete plan

From the root of an installed local preview or a synced source checkout, run

```sh
.venv/bin/python -I examples/inspect_plan.py
.venv/bin/hopbraid plan examples/lookup.json
```

The first command compiles the same metadata twice. The complete case maps a reference through `translate_issue` and passes its result to `read_issue`. Removing the translator leaves `/record` unresolved. The second command writes a canonical JSON result. Errors reading or validating the request exit with code 2 and a generic message. A successful compile can return unresolved steps.

## Python

Use `hopbraid.sdk.plan_json(payload, identity)` with UTF-8 JSON bytes up to 65,536 bytes. The default identity is the local demo operator. For a trusted host, construct `Identity(workspace, actor, grants)` from the authenticated caller and a frozen set of grant names. Keep credentials and authority outside the request. For typed code use `PlanRequest.model_validate_json(payload)`, then `compile_plan(request, identity)` and `result.canonical()`. Apply the same byte limit before parsing. Treat validation errors as sensitive.

The preview includes `schemas/PlanRequest.json` and `schemas/Compiled.json`. These describe wire structure. Python validation also checks scope, duplicates and graph integrity.

| Request field | Meaning |
|---|---|
| schema_version, workspace | String version 1 and the same workspace on every nested record |
| goal | Nonblank query up to 2,048 UTF-8 bytes |
| tools | 1–128 capabilities. Supply at least one authorized read with nonempty permissions. Each authorized record is limited to 32,768 canonical bytes |
| known | Up to 32 facts already available to the caller. These are declarations without values |
| target | One requested output fact |

Facts match on entity, namespace, scope and kind. A matching field name or primitive type alone is insufficient. Use declared facts for the target, known inputs and rule dependencies. Inferred labels cannot prove compatibility. Review the source contracts independently before trusting declarations.

| Output | How to use it |
|---|---|
| ranked | Authorized catalog in lexical order of relevance followed by unmatched entries. Discovery can include unusable routes |
| operations | Step key to capability ID. This mapping supplies no execution authority |
| plan.steps | Ordered nodes with revision, predecessor keys and unresolved paths. Stop if any missing list is nonempty |
| plan.reason | Distinguishes dependencies, already supplied facts, search bounds and missing producers |
| plan.definition_id, plan.catalog_digest | Content identifiers for the request and approved catalog. In Python, use plan.plan_id for the compiled graph digest |

The compiler searches up to four dependency layers, three producers per fact and six reachable operations. A truncated search can return an unresolved target even when a longer path exists. Reachable prerequisites of incomplete alternatives are omitted from dispatch. Multiple viable producers can remain. The managed reader refuses conflicting values.

## Loopback HTTP and optional MCP

Start Studio using the local preview guide. The HTTP request uses a fixed local identity with the demo.read grant. Supply the exact loopback host and Studio header. A browser Origin, when present, must match the loopback origin.

```sh
curl --fail --silent --show-error -H 'X-Hopbraid: studio' -H 'Content-Type: application/json' --data-binary @examples/lookup.json http://127.0.0.1:19485/api/v1/plan
```

Expect HTTP 200 and a Compiled object, 400 for an invalid or unauthorized planning document, 403 for the request boundary, or 413 for invalid framing or size. The header provides no authentication. Keep the service private. The Studio and follow-up routes are internal UI contracts.

With the optional MCP extra installed from source, launch `python -I -m hopbraid.mcp_server` over stdio. Call the tool `plan` with a single `request_json` string containing the same document. Read the first text result on success. Run `make check-parity` in the source checkout for the four-interface comparison.

## Managed reads

Use `hopbraid.managed.annotate` for host-reviewed fields and `Registry.register` for trusted read handles. Await `investigate(registry, identity_callback, goal, target, limit=6, budget=ledger)` from the managed module. The callback must supply current authority on every call. A shared Budget ledger charges attempts before dispatch. The result carries a plan ID, resolved value and step evidence with source paths and output digests. See research/managed_route.py in the repository for an executable example.

Keep Python callbacks and MCP sessions isolated at the host. The pinned OpenAPI loopback GET requires an explicit Policy and Level.PUBLIC classification. Unknown or nonpublic requests are denied. A failed or revoked read can consume allowance. Do not use this API for writes.
