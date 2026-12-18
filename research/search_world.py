"""Original synthetic read contracts. No actual service connections."""

from hashlib import sha256

from hopbraid.contracts.capability import Capability, FieldClaim
from hopbraid.retrieval.catalog import Snapshot
from hopbraid.retrieval.facts import Fact

BASE = {"schema_version": "1", "workspace": "lab"}
SOURCES = ("mcp", "python", "openapi")
SUBJECTS = ("issue", "build", "incident", "release", "artifact", "review", "deployment", "alert")
QUESTIONS = (
    "Read the issue record and owner blocking a rollout",
    "Find the build record with its final status",
    "Inspect the incident record for the assigned responder",
    "Show the release record and its publication date",
    "Fetch the artifact record to verify its checksum",
    "Get the review record including its decision",
    "Report the deployment record with the active environment",
    "Retrieve the alert record showing its severity",
)
ATTRIBUTES = (
    "owner",
    "status",
    "responder",
    "date",
    "checksum",
    "decision",
    "environment",
    "severity",
)


def field(entity, namespace, scope="project"):
    return FieldClaim(
        **BASE,
        path="/" + namespace,
        kind="integer",
        entity=entity,
        namespace=namespace,
        scope=scope,
        basis="declared",
    )


def catalog():
    tools = []
    for i, (subject, attribute) in enumerate(zip(SUBJECTS, ATTRIBUTES, strict=True)):
        for j, (verb, purpose, source, dest) in enumerate(
            [
                ("read", f"Read the {subject} record including {attribute}", "local", "record"),
                ("translate", "Convert global reference to local number", "global", "local"),
                ("link", "Resolve revision relation into local number", "revision", "local"),
                ("list", f"List {subject} record summaries by project", "project", "summary"),
                (
                    "history",
                    f"Inspect historical {subject} {attribute} changes",
                    "local",
                    "history",
                ),
                (
                    "stats",
                    f"Report {subject} record counts grouped by {attribute}",
                    "project",
                    "count",
                ),
            ]
        ):
            operation = f"{verb}_{subject}"
            inp = field(subject, source)
            out = field(subject, dest).model_copy(
                update={"kind": "object" if dest in {"record", "summary", "history"} else "integer"}
            )
            digest = sha256((operation + inp.canonical() + out.canonical()).encode()).hexdigest()
            tools.append(
                Capability(
                    **BASE,
                    source=SOURCES[(i + j) % 3],
                    provider="sandbox",
                    operation=operation,
                    description=purpose,
                    inputs=(inp,),
                    outputs=(out,),
                    effect="read",
                    permissions=(f"{subject}.read",),
                    contract_digest=digest,
                )
            )
    return Snapshot.authorized(tools, "lab", frozenset(f"{s}.read" for s in SUBJECTS))


def known(i):
    return frozenset(Fact(SUBJECTS[i], x, "project") for x in ("global", "revision", "project"))
