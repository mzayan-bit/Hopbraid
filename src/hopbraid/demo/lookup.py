"""Translate a fixture's public tool contracts into scoped read dependencies."""

from hopbraid.contracts.binding import Evidence
from hopbraid.retrieval.facts import Fact, Rule
from hopbraid.retrieval.resolution import Observation, Requirement, resolve
from hopbraid.retrieval.routes import discover
from hopbraid.runtime.journal import digest, encode

BASE = {"workspace": "demo", "schema_version": "1"}


def requirement(brief):
    project = brief["project"]
    ref = brief["reference"]
    return Requirement(
        **BASE,
        consumer="read",
        input_path="/number",
        namespace="number",
        entity="issue",
        scope=f"project-{project}",
        subject=f"issue-{ref}",
        kind="integer",
        question=f"Which local issue number in project {project} corresponds to reference {ref} at revision {brief['revision']}?",
    )


def locate(service, need):
    target = Fact(need.entity, need.namespace, need.scope)
    ref = Fact("issue", "global", need.scope)
    rev = Fact("commit", "revision", need.scope, "string")
    known = frozenset([target if service.brief["namespace"] == "project" else ref, rev])

    def rules(catalog):
        return {
            name: Rule(frozenset([source]), frozenset([target]))
            for name, source in (("resolve", ref), ("commit", rev))
            if name in catalog
        }

    return discover(
        target, known, rules(service.brief["tools"]), lambda _: rules(service.catalog())
    )


def gather(service, need, route, log):
    observations = []
    for name in route.producers:
        if name == "resolve":
            arg = {"reference": service.brief["reference"]}
            number = service.directory.get(arg["reference"])
        else:
            arg = {"revision": service.brief["revision"]}
            number = service.revisions.get(arg["revision"])
        payload = {"action": name, "arguments": arg, "result": {"number": number}}
        seq = log.append("observed", "probe", payload)
        if type(number) is int:
            source = Evidence(
                **BASE,
                run_id=log.run,
                call_id=f"probe-{seq}",
                output_path="/result/number",
                payload_digest=digest(encode(payload)),
            )
            observations.append(
                Observation(
                    **BASE,
                    entity=need.entity,
                    namespace=need.namespace,
                    scope=need.scope,
                    subject=need.subject,
                    value=number,
                    relation="resolve",
                    source=source,
                )
            )
    return resolve(need, tuple(observations))
