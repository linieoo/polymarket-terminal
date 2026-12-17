from polysim.side import compact_event, kind_of, stations_of


def test_kinds_and_stations():
    assert kind_of("elon-musk-of-tweets-december-12-december-19") == "elon"
    assert kind_of("highest-temperature-in-chicago-on-december-4") == "weather"
    assert kind_of("btc-updown-5m-1765800000") is None
    ev = {"slug": "highest-temperature-in-chicago-on-december-4",
          "description": "Resolves on https://www.wunderground.com/history/daily/us/il/chicago/KORD "
                         "and https://aviationweather.gov/data/metar/?ids=KORD",
          "markets": [{"groupItemTitle": "56-57°F", "description": "", "clobTokenIds": "[\"1\",\"2\"]"}]}
    assert stations_of(ev) == ["KORD"]
    c = compact_event(ev, with_rules=True)
    assert c["stations"] == ["KORD"] and c["markets"][0]["groupItemTitle"] == "56-57°F"
