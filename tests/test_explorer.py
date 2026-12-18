from research.explorer import export


def test_independent_complete_counts():
    data = export()
    for case in data["cases"]:
        for method in case["methods"].values():
            for cutoff, metrics in method["metrics"].items():
                top = method["order"][: int(cutoff)]
                assert set(metrics["missing"]) == set(top)
                assert all(data["tools"][key]["permissions"] for key in top)
    first = data["cases"][0]["methods"]
    assert first["Fusion"]["metrics"]["5"]["missing"]["read_issue"]
    assert not first["Producers"]["metrics"]["5"]["missing"]["read_issue"]
