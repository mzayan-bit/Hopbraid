"""Generate private transfer cases. Never pass this composite file to inference."""

from random import Random

CALENDAR = (
    "Find the room of the rescheduled design review",
    "Report the host of the recurring onboarding session",
    "Look up the cancellation status of the rehearsal",
    "Check the time zone of the shifted support rotation",
    "Find the venue for the quarterly briefing exception",
    "Identify the chair of the substituted committee meeting",
    "Check the duration of the revised demo slot",
    "Find the conferencing mode of the moved seminar",
    "Report the organizer of the recurring maintenance window",
    "Identify the start time for the makeup workshop",
    "Find the attendance limit of the replacement training session",
    "Check the booking status of the postponed retrospective",
)
DIRECTORY = (
    "Identify the office assigned to the badge holder",
    "Find the cost center behind the contractor alias",
    "Check the account status of the transferred staff member",
    "Find the team for a former mailbox owner",
    "Report the division for the external partner handle",
    "Identify the supervisor behind the payroll reference",
    "Locate the region for the federated account",
    "Find the support queue linked to the roster entry",
    "Report the role assigned to the access card owner",
    "Look up the branch of a renamed directory account",
    "Identify the site attached to the volunteer registration",
    "Find the group for a reassigned extension",
)


def generate(seed: int):
    rng = Random(seed)
    for index, goal in enumerate(CALENDAR + DIRECTORY):
        calendar = index < 12
        entity = "occurrence" if calendar else "member"
        provider = ("agenda", "roster")[int(not calendar)] + "-" + str(index % 4)
        scope = f"{provider}-{rng.randrange(10000, 99999)}"
        origin = "series" if calendar else "alias"
        qualifier = "slot" if calendar else "domain"
        target = (
            ("event_key", "instance_no", "booking_ref")[index % 3]
            if calendar
            else ("profile_no", "staff_key", "entry_ref")[index % 3]
        )
        source, local, middle, context, unrelated = rng.sample(range(100, 9999), 5)
        shape = ("single", "chain", "join")[index % 3]

        def tool(name, inputs, output, entity=entity):
            return {
                "name": name,
                "needs": inputs,
                "gives": output,
                "text": f"{entity} {name} {' '.join(inputs)} to {output}",
            }

        links = [tool(f"locate_{entity}", [origin], target)]
        if shape == "chain":
            links = [
                tool("expand_" + origin, [origin], "handle"),
                tool("translate_handle", ["handle"], target),
            ]
        if shape == "join":
            links = [tool("match_" + qualifier, [origin, qualifier], target)]
        noise = [
            tool(f"{entity}_{field}", [origin], field)
            for field in ("notes", "summary", "group", "region", "history", "labels")
        ]
        rng.shuffle(noise)
        answer = rng.sample(["cobalt", "ochre", "jade", "coral", "slate", "ivory"], 2)
        rows = [
            {"key": local, "scope": scope, "value": answer[0]},
            {"key": source, "scope": scope, "value": answer[1]},
        ]
        rng.shuffle(rows)
        for v in "ABCD":
            visible = links + noise[: 2 - len(links)] if v in "AB" else noise[:2]
            pool = (
                noise + links
                if v != "D"
                else noise + [tool("index_" + str(j), [origin], "index") for j in range(len(links))]
            )
            pool = sorted(pool, key=lambda t: t["name"])
            facts = {origin: source, qualifier: context}
            if v == "A":
                facts[target] = local
            service = {}
            for t in pool:
                values = [{**facts, "handle": middle}[k] for k in t["needs"]]
                output = (
                    middle
                    if t["gives"] == "handle"
                    else local
                    if t["gives"] == target
                    else unrelated
                )
                service[t["name"]] = {"args": values, "output": output}
            yield {
                "cluster": index,
                "variant": v,
                "family": "calendar" if calendar else "directory",
                "shape": shape,
                "public": {
                    "goal": goal,
                    "scope": scope,
                    "provider": provider,
                    "entity": entity,
                    "target": target,
                    "facts": facts,
                    "visible": visible,
                },
                "catalog": pool,
                "service": service,
                "records": rows,
                "oracle": {
                    "scope": scope,
                    "key": local if v != "D" else None,
                    "value": answer[0] if v != "D" else None,
                },
            }


def validate(worlds):
    if len(worlds) != 96 or len({w["public"]["goal"] for w in worlds}) != 24:
        raise ValueError("invalid split")
    for i in range(0, 96, 4):
        a, b, c, d = worlds[i : i + 4]
        if [w["variant"] for w in (a, b, c, d)] != list("ABCD") or c["public"] != d["public"]:
            raise ValueError("unmatched conditions")
        if (
            b["catalog"] != c["catalog"]
            or b["records"] != c["records"]
            or b["oracle"] != c["oracle"]
        ):
            raise ValueError("visibility changed the world")
        if any(t["gives"] == d["public"]["target"] for t in d["catalog"]):
            raise ValueError("underdetermined world has mapping")
        for w in (a, b, c, d):
            if len(w["public"]["visible"]) != 2 or len(w["catalog"]) != len(b["catalog"]):
                raise ValueError("catalog width drift")
            if (
                w["oracle"]["key"] is not None
                and sum(row == w["oracle"] for row in w["records"]) != 1
            ):
                raise ValueError("no unique matching record")
