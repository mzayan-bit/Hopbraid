from hopbraid.demo.world import fixture


def test_matched_catalogs():
    for i in range(1, 9):
        a, b, c, d = (fixture(f"{i}{v}") for v in "ABCD")
        assert b.records == c.records and b.catalog() == c.catalog()
        assert len({len(s.brief["tools"]) for s in (a, b, c, d)}) == 1
        assert a.directory[a.brief["reference"]] == a.brief["reference"]
        assert b.read(b.brief["reference"])["revision"] != b.brief["revision"]
        assert c.brief == d.brief and not d.catalog() and not d.revisions
        assert all(r["revision"] == d.brief["revision"] for r in d.records)
