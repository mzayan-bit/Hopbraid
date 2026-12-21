"""Bounded in-memory provider. Receives no answer key or experiment labels."""

from copy import deepcopy


class Receiver:
    def __init__(self, visible, catalog, service, records, budget):
        self.available = {tool["name"] for tool in visible}
        self.catalog = catalog
        self.service = service
        self.records = records
        self.budget = budget
        self.calls = []
        self.reads = []
        self.searched = False

    def search(self):
        if self.searched:
            raise PermissionError("second search")
        self.budget.tool("search")
        self.searched = True
        self.available.update(t["name"] for t in self.catalog)
        self.calls.append({"action": "search"})
        return deepcopy(self.catalog)

    def probe(self, name, args):
        if name not in self.available or any(type(n) is not int for n in args):
            raise PermissionError("unauthorized probe")
        self.budget.tool("probe")
        response = self.service[name]
        result = response["output"] if response["args"] == args else None
        self.calls.append({"action": name, "args": list(args), "result": result})
        return result

    def read(self, key):
        self.budget.tool("read")
        row = next((r for r in self.records if r["key"] == key), None)
        seq = len(self.calls) + 1
        self.calls.append({"action": "read", "key": key})
        self.reads.append({"seq": seq, "key": key, "row": deepcopy(row)})
        return seq, deepcopy(row)
