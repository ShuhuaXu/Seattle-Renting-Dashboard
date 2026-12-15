"""Tests for dashboard state, controls, and page helpers."""

import json
from types import SimpleNamespace

from seattle_renting_dashboard import dashboard


class State(dict):
    """Store test values with both key and attribute access."""

    def __getattr__(self, name):
        """Read a saved value as an attribute."""
        return self[name]

    def __setattr__(self, name, value):
        """Save an attribute as a dictionary value."""
        self[name] = value


class QueryParams(dict):
    """Provide the small query-parameter API used by the dashboard."""

    def get_all(self, key):
        """Return one parameter as a list."""
        value = self.get(key, [])
        return value if isinstance(value, list) else [value]

    def from_dict(self, values):
        """Replace all parameters with new values."""
        self.clear()
        self.update(values)


class Block:
    """Acts as a small Streamlit page for unit tests."""

    def __init__(self):
        """Set up lists to store page output."""
        self.html_messages = []
        self.markdown_messages = []
        self.frames = []
        self.errors = []
        self.column_config = SimpleNamespace(
            NumberColumn=lambda *args, **kwargs: SimpleNamespace(),
            TextColumn=lambda *args, **kwargs: SimpleNamespace(),
            DateColumn=lambda *args, **kwargs: SimpleNamespace(),
        )

    def __enter__(self):
        """Open this test layout block."""
        return self

    def __exit__(self, *args):
        """Close this test layout block."""
        return False

    def container(self, *args, **kwargs):
        """Open a harmless layout block."""
        return self

    def form(self, *args, **kwargs):
        """Open a harmless form block."""
        return self

    def columns(self, sizes, **kwargs):
        """Return the requested number of simple columns."""
        count = sizes if isinstance(sizes, int) else len(sizes)
        return tuple(self for _ in range(count))

    def html(self, message):
        """Store HTML added to the page."""
        self.html_messages.append(message)

    def markdown(self, message):
        """Store Markdown text added to the page."""
        self.markdown_messages.append(message)

    def dataframe(self, frame, **kwargs):
        """Store a table displayed on the page."""
        self.frames.append(frame)


    def form_submit_button(self, *args, **kwargs):
        """Leave test forms unsubmitted."""
        return False

    def title(self, *args, **kwargs):
        """Accept a page title."""

    def caption(self, *args, **kwargs):
        """Accept small page text."""

    def info(self, *args, **kwargs):
        """Accept an information message."""

    def error(self, message):
        """Remember an error message."""
        self.errors.append(message)

    def set_page_config(self, **kwargs):
        """Accept page settings."""


def test_inject_styles_adds_cards_and_blue_buttons(monkeypatch):
    """The shared style should include card shadows and the brand color."""
    page = Block()
    monkeypatch.setattr(dashboard, "st", page)
    dashboard.inject_styles()
    assert "box-shadow" in page.html_messages[0]
    assert dashboard.BRAND_BLUE in page.html_messages[0]


def test_load_files_reads_rents_and_boundaries(tmp_path):
    """Both dashboard data files should load together."""
    rents = tmp_path / "rents.json"
    borders = tmp_path / "borders.json"
    rents.write_text(json.dumps({"locations": []}), encoding="utf-8")
    borders.write_text(json.dumps({"features": [1]}), encoding="utf-8")
    assert dashboard.load_files(str(rents), str(borders), 1) == ({"locations": []}, [1])


def test_initial_preferences_reads_valid_query_values(monkeypatch):
    """A saved page address should restore ZIP codes and a budget."""
    params = QueryParams(setup="1", zip=["98103", "bad"], budget="2500")
    state = State()
    monkeypatch.setattr(
        dashboard, "st", SimpleNamespace(query_params=params, session_state=state)
    )
    dashboard.initial_preferences({"98103": {}})
    assert state.search_zips == ["98103"]
    assert state.budget == 2500
    assert state.setup_done is True


def test_save_search_updates_the_page_address(monkeypatch):
    """New search choices should appear in the page address."""
    params = QueryParams()
    monkeypatch.setattr(dashboard, "st", SimpleNamespace(query_params=params))
    dashboard.save_search(["98103"], 2500)
    assert params == {"setup": "1", "zip": ["98103"], "budget": "2500"}


def test_start_over_clears_search_state(monkeypatch):
    """Starting over should remove every saved search choice."""
    state = State(
        setup_done=True, search_zips=["98103"], budget=2500, focused_zip="98103"
    )
    params = QueryParams(setup="1")
    monkeypatch.setattr(
        dashboard, "st", SimpleNamespace(session_state=state, query_params=params)
    )
    dashboard.start_over()
    assert state == {
        "setup_done": False,
        "search_zips": [],
        "budget": None,
        "focused_zip": "",
    }
    assert params == {}


def test_zip_picker_labels_zip_codes_with_city_names(monkeypatch):
    """The ZIP picker should show both the code and city."""
    calls = []
    fake = SimpleNamespace(
        multiselect=lambda *args, **kwargs: calls.append((args, kwargs)) or ["98103"]
    )
    monkeypatch.setattr(dashboard, "st", fake)
    result = dashboard.zip_picker({"98103": {"city": "Seattle"}}, "zip_key")
    assert result == ["98103"]
    assert calls[0][1]["format_func"]("98103") == "98103 · Seattle"


def test_budget_picker_uses_a_clear_range(monkeypatch):
    """The budget picker should accept useful monthly rent values."""
    calls = []
    fake = SimpleNamespace(
        number_input=lambda *args, **kwargs: calls.append(kwargs) or 2500
    )
    monkeypatch.setattr(dashboard, "st", fake)
    assert dashboard.budget_picker("budget_key") == 2500
    assert calls[0]["min_value"] == 1
    assert calls[0]["max_value"] == 100000


def test_welcome_shows_the_first_search_form(monkeypatch):
    """The welcome page should show its form without changing state."""
    page = Block()
    monkeypatch.setattr(dashboard, "st", page)
    monkeypatch.setattr(dashboard, "zip_picker", lambda *args, **kwargs: [])
    monkeypatch.setattr(dashboard, "budget_picker", lambda *args, **kwargs: None)
    dashboard.welcome({"98103": {"city": "Seattle"}}, "https://example.com")
    assert page.frames == []


def test_change_zips_resets_map_filters(monkeypatch):
    """Changing ZIP codes should clear the focused ZIP and county filter."""
    state = State(focused_zip="98103", county="King")
    monkeypatch.setattr(dashboard, "st", SimpleNamespace(session_state=state))
    dashboard.change_zips()
    assert state.focused_zip == ""
    assert state.county == "All counties"


def test_show_budget_summary_explains_matching_months(monkeypatch):
    """The budget summary should name the ZIP and number of matching months."""
    page = Block()
    monkeypatch.setattr(dashboard, "st", page)
    regional = [{"zip": "98103", "city": "Seattle"}]
    dashboard.show_budget_summary(
        regional, ["98103"], ["2026-01-31"], 0, 2500, {"98103": [("2026-01-31", 2000)]}
    )
    assert "98103 · Seattle" in page.markdown_messages[1]


def test_show_budget_results_displays_current_rents(monkeypatch):
    """Without a budget, the result table should show current rent by ZIP."""
    page = Block()
    monkeypatch.setattr(dashboard, "st", page)
    regional = [{"zip": "98103", "city": "Seattle", "rents": [2000]}]
    dashboard.show_budget_results(regional, 0, None, None)
    assert page.frames[0].iloc[0]["Rent"] == 2000


def test_main_reports_missing_data_files(monkeypatch, tmp_path):
    """The page should explain when its data files are missing."""
    page = Block()
    monkeypatch.setattr(dashboard, "st", page)
    monkeypatch.setattr(dashboard, "DATA_PATH", tmp_path / "missing.json")
    monkeypatch.setattr(dashboard, "BOUNDARIES", tmp_path / "missing.geojson")
    dashboard.main()
    assert "Could not load" in page.errors[0]
