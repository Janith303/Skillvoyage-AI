"""The local-knowledge file has the structure the platform expects; nothing is unverified."""

import json
from importlib import resources

import pytest


@pytest.fixture
def knowledge():
    text = resources.files("skillvoyage").joinpath("data/local_knowledge.json").read_text("utf-8")
    return json.loads(text)


def test_every_route_has_the_fields_the_screens_need(knowledge):
    required = {"id", "title", "days", "region", "stops", "best_for", "notes", "verified"}
    for route in knowledge["routes"]:
        assert required <= set(route), route.get("id")
        assert route["stops"], route["id"]

        assert isinstance(route["days"], int)
        assert route["days"] >= 1


def test_route_ids_are_unique(knowledge):
    ids = [route["id"] for route in knowledge["routes"]]
    assert len(ids) == len(set(ids))


def test_nothing_is_marked_verified_until_a_local_guide_checks_it(knowledge):
    assert all(route["verified"] is False for route in knowledge["routes"])


def test_guides_have_etiquette_and_seasons(knowledge):
    assert knowledge["etiquette"]
    assert knowledge["seasons"]
    assert knowledge["guide_tips"]
