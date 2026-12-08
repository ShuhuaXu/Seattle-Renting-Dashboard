import json
import sys
import os


# search and import the data from main
tests_dir, filename = os.path.split(__file__)
source_dir = os.path.join(tests_dir, "..", "src", "seattle-renting-dashboard")

sys.path.insert(0, source_dir)
import refresh_data
sys.path.pop(0)

# given test examples
NAME = "Seattle snapshot sfrcondomfr.csv"
HEADER = "RegionID,RegionName,State,City,Metro,CountyName,2026-01-31,2026-02-28\n"
FIRST = '1,98103,WA,Seattle,"Seattle-Tacoma-Bellevue, WA",King County,1500,1550\n'
SECOND = '2,98105,WA,Seattle,"Seattle-Tacoma-Bellevue, WA",King County,1800,\n'
bad_row = 'bad,98103,WA,Seattle,"Seattle-Tacoma-Bellevue, WA",King County,1500,1550\n'

def test_smoke(tmp_path): 
    """
    Check that a valid CSV creates the rent data the Python dashboard loads.

    author: DonaldUW
    reviewer: Shuhuaxu
    category: smoke test
    """
    source = tmp_path / NAME
    source.write_text(HEADER + FIRST, encoding="utf-8") #cooking test case

    refresh_data.main(source, tmp_path) #enlight

    data = tmp_path / "data"
    assert (data / "zori_seattle.json").is_file()

    text = (data / "zori_seattle.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert len(result["locations"]) > 0

def test_one(tmp_path):
 
    """
    Test that program is process the data that we need

    author: DonaldUW
    reviewer: Shuhuaxu
    category: one shot test
    """
    source = tmp_path / NAME
    source.write_text(HEADER + FIRST, encoding="utf-8")
    refresh_data.main(source, tmp_path)

    data = tmp_path / "data"
    text = (data / "zori_seattle.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert result["sourceFile"] == NAME
    #vierification
       
    locations = result["locations"]
    assert len(locations) == 1
    assert locations[0]["county"] == "King" #further confirmation
    

def test_edge(tmp_path): #new edge test as requested: Check that a nonnumeric RegionID is rejected before output is written
    """
    Test that invaild input wont hurt our programme

    author: DonaldUW
    reviewer: Shuhuaxu
    category: edge test
    """
    source = tmp_path / NAME
    source.write_text(HEADER + bad_row, encoding="utf-8")

    try:
        refresh_data.main(source, tmp_path)  #make sure only error can make correct output
    except ValueError as error:  #pass or not pass
        assert str(error) == "invalid literal for int() with base 10: 'bad'"
    else:
        raise AssertionError("Expected a ValueError for an invalid RegionID")

    assert not (tmp_path / "data").exists()  # iditrnify is incorrect

def test_pattern(tmp_path):
    """
    Check that ZIP codes and monthly rents stay paired across three inputs.

    author: DonaldUW
    reviewer: Shuhuaxu
    category: pattern test
    """
    samples = [FIRST, SECOND, FIRST + SECOND]
    expected = [
        {"98103": [1500.0, 1550.0]},
        {"98105": [1800.0, None]},
        {"98103": [1500.0, 1550.0], "98105": [1800.0, None]},
    ]
    for number in range(3):
        folder = tmp_path / str(number)
        folder.mkdir()
        source = folder / NAME
        source.write_text(HEADER + samples[number], encoding="utf-8")
        refresh_data.main(source, folder)

        data = folder / "data"
        json_text = (data / "zori_seattle.json").read_text(encoding="utf-8")
        result = json.loads(json_text)
        rents_by_zip = {}
        for location in result["locations"]:
            rents_by_zip[location["zip"]] = location["rents"]
        assert len(result["locations"]) == len(expected[number])
        assert rents_by_zip == expected[number]
