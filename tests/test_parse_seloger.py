"""Tests du parser SeLoger contre la fixture (hors-ligne)."""

from __future__ import annotations

from immoscrap.fetch.fake import FakeFetcher
from immoscrap.fetch.base import FetchRequest
from immoscrap.parse.seloger import SeLogerParser


def _parse():
    resp = FakeFetcher().fetch(FetchRequest(url="http://x"))
    return SeLogerParser(), resp


def test_extracts_all_listings():
    parser, resp = _parse()
    listings = parser.parse_search_results(resp)
    assert len(listings) == 3
    ids = {item.listing_id for item in listings}
    assert ids == {"200001", "200002", "200003"}


def test_fields_are_normalised():
    parser, resp = _parse()
    by_id = {item.listing_id: item for item in parser.parse_search_results(resp)}
    house = by_id["200001"]
    assert house.property_type == "maison"
    assert house.price == 540000           # prix imbrique {"value": ...} deplie
    assert house.rooms == 5
    assert house.bedrooms == 4
    assert house.surface_m2 == 120.0
    assert house.postal_code == "69009"
    assert house.city == "Lyon 9eme"
    assert len(house.photo_urls) == 2
    assert house.content_hash  # hash calcule


def test_has_next_page():
    parser, resp = _parse()
    assert parser.has_next_page(resp) is True
