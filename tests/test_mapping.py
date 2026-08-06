from app.sources.mapping import (
    FieldMapping,
    extract,
    extract_list,
    resolve_expression,
    resolve_path,
)


def test_resolve_nested_path():
    data = {"profile": {"firstName": "Ada"}}
    assert resolve_path(data, "profile.firstName") == "Ada"
    assert resolve_path(data, "profile.missing") is None
    assert resolve_path(data, "nope.deep") is None


def test_resolve_list_index():
    data = {"positions": [{"title": "Engineer"}, {"title": "Manager"}]}
    assert resolve_path(data, "positions[0].title") == "Engineer"
    assert resolve_path(data, "positions[1].title") == "Manager"
    assert resolve_path(data, "positions[9].title") is None


def test_concatenation_joins_parts():
    data = {"firstName": "Ada", "lastName": "Lovelace"}
    assert resolve_expression(data, "firstName + lastName") == "Ada Lovelace"


def test_concatenation_tolerates_missing_part():
    data = {"firstName": "Ada"}
    assert resolve_expression(data, "firstName + lastName") == "Ada"


def test_extract_returns_first_non_empty():
    data = {"a": "", "b": None, "c": "value"}
    assert extract(data, ["a", "b", "c"]) == "value"
    assert extract(data, ["a", "b"]) is None


def test_extract_list_splits_comma_string():
    data = {"skills": "Java, Spring, "}
    assert extract_list(data, ["skills"]) == ["Java", "Spring"]


def test_extract_list_handles_dicts():
    data = {"skills": [{"name": "Java"}, {"title": "Go"}, {"x": 1}]}
    assert extract_list(data, ["skills"]) == ["Java", "Go"]


def test_field_mapping_accepts_scalar_rule():
    mapping = FieldMapping({"full_name": "name"})
    assert mapping.paths("full_name") == ["name"]
    assert mapping.get({"name": "Ada"}, "full_name") == "Ada"
    assert mapping.paths("unknown_field") == []
