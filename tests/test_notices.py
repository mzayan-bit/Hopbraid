from checks.notices import closure, python_notices


def test_runtime_scope():
    assert closure(["root"], {"root": ["leaf"], "leaf": ["root"]}.__getitem__) == ["leaf", "root"]
    texts = {name: notice for name, _, notice in python_notices()}
    assert set(texts) == {
        "pydantic",
        "annotated-types",
        "typing-inspection",
        "typing-extensions",
        "pydantic-core",
    }
    assert all(len(text) > 500 for text in texts.values())
