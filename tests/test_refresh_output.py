import json
import sys


# search and import the data from main
sys.path.insert(0, "src/seattle-renting-dashboard")
import refresh_data
sys.path.pop(0)

# given test examples
NAME = "Seattle snapshot sfrcondomfr.csv"
HEADER = "RegionID,RegionName,State,City,Metro,CountyName,2026-01-31,2026-02-28\n"
FIRST = '1,98103,WA,Seattle,"Seattle-Tacoma-Bellevue, WA",King County,1500,1550\n'
SECOND = '2,98105,WA,Seattle,"Seattle-Tacoma-Bellevue, WA",King County,1800,\n'


def test_smoke(tmp_path):
    source = tmp_path / NAME
    source.write_text(HEADER + FIRST, encoding="utf-8") #cooking test case

    refresh_data.main(source, tmp_path) #enlight

    data = tmp_path / "data"
    assert (data / "zori_seattle.json").is_file()
    assert (data / "zori_seattle.js").is_file()
# smoke test
    text = (data / "zori_seattle.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert len(result["locations"]) > 0


def test_one(tmp_path):
    source = tmp_path / NAME
    source.write_text(HEADER + FIRST, encoding="utf-8")
    refresh_data.main(source, tmp_path)

    data = tmp_path / "data"
    text = (data / "zori_seattle.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert result["sourceFile"] == NAME
#vierification

def test_edge(tmp_path):
    source = tmp_path / NAME
    source.write_text(HEADER + FIRST, encoding="utf-8")
    refresh_data.main(source, tmp_path)

    data = tmp_path / "data"
    json_file = data / "zori_seattle.json"
    js_file = data / "zori_seattle.js"
    assert '"98103"' in json_file.read_text(encoding="utf-8")
    assert '"98103"' in js_file.read_text(encoding="utf-8")

    source.write_text(HEADER + SECOND, encoding="utf-8")
    refresh_data.main(source, tmp_path)
    result = json.loads(json_file.read_text(encoding="utf-8"))
    locations = result["locations"]
    assert len(locations) == 1
    assert locations[0]["zip"] == "98105"
# to see if it will be replacing or not
    js_text = js_file.read_text(encoding="utf-8")
    assert '"98105"' in js_text
    assert '"98103"' not in js_text


def test_pattern(tmp_path):
    samples = [FIRST, SECOND, FIRST + SECOND]
    for number in range(3):
        folder = tmp_path / str(number)
        folder.mkdir()
        source = folder / NAME
        source.write_text(HEADER + samples[number], encoding="utf-8")
        refresh_data.main(source, folder)

        data = folder / "data"
        json_text = (data / "zori_seattle.json").read_text(encoding="utf-8")
        js_text = (data / "zori_seattle.js").read_text(encoding="utf-8")
        expected = "window.ZORI_DATA = " + json_text + ";"
        assert js_text.strip() == expected
