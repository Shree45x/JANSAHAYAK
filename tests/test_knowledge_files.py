"""Checks that scheme files can be read and have the agreed shape."""
import pytest
import yaml

from app.tools.knowledge import list_concepts, read_concept


def test_reads_pm_kisan():
    """The right file comes back, with its official link."""
    assert "https://pmkisan.gov.in" in read_concept("pm-kisan")


def test_both_id_styles_work():
    """pm_kisan and pm-kisan must give the same file."""
    assert read_concept("pm_kisan") == read_concept("pm-kisan")


@pytest.mark.parametrize("bad_id", ["wrong-name", "", "../../.env"])
def test_unknown_scheme_is_not_found(bad_id):
    """An unknown name gives a clear message, not a crash."""
    assert read_concept(bad_id).startswith("Scheme not found")


@pytest.mark.parametrize("concept_id", list_concepts())
def test_every_file_has_the_agreed_shape(concept_id):
    """Every scheme file needs a title, a link and valid rules."""
    # The part between the first two --- lines is the YAML
    data = yaml.safe_load(read_concept(concept_id).split("---")[1])
    assert data["type"] == "Scheme"
    assert data["title"]
    assert data["official_link"].startswith("https://")
    assert isinstance(data["helpline"], str)  # in quotes, or YAML makes it a number
    for rule in data["eligibility"]["all"]:
        assert set(rule) == {"field", "op", "value", "reason"}
        assert rule["op"] in {">=", "<=", "==", "<"}