import json
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parents[1]))
import pilot

PROMPT = "Simplify:\n{passage}"


@pytest.fixture
def items(monkeypatch):
    """40 made-up items, so these tests don't depend on the real labels."""
    made_up = [
        {"number": str(number), "drug": f"drug {number}", "sentence": f"Sentence {number}.",
         "passage": f"Before. Sentence {number}. After.", "action": pilot.ACTIONS[number % 4], "details": "None."}
        for number in range(1, 41)
    ]
    monkeypatch.setattr(pilot, "read_items", lambda: made_up)
    return made_up


def fill_in(folder, answer):
    """Grade every row; answer(item) returns (action, details)."""
    key = json.loads((folder / "grading_key.json").read_text())
    items = {item["number"]: item for item in pilot.read_items()}
    book = load_workbook(folder / "grading.xlsx")
    sheet = book["Grading"]
    for row in range(2, sheet.max_row + 1):
        action, details = answer(items[key[str(sheet.cell(row, 1).value)]["number"]])
        sheet.cell(row, pilot.SHEET_COLUMNS.index(pilot.GRADE_ACTION) + 1).value = action
        sheet.cell(row, pilot.SHEET_COLUMNS.index(pilot.GRADE_DETAILS) + 1).value = details
    book.save(folder / "grading.xlsx")


@pytest.mark.skipif(not pilot.ITEMS_FILE.exists(), reason="the passages aren't in this copy")
def test_real_items_are_readable():
    assert len(pilot.read_items()) == 40  # read_items stops if an item is broken


def test_unlabelled_item_blocks_the_sheet(tmp_path, items):
    items[9]["action"] = items[9]["details"] = ""
    pilot.run_models(tmp_path, ["fake:copy"], PROMPT)
    with pytest.raises(SystemExit, match="Label these items first: No. 10"):
        pilot.make_sheet(tmp_path)


def test_whole_pipeline_counts_flipped_holds(tmp_path, items, capsys):
    pilot.run_models(tmp_path, ["fake:copy"], PROMPT)
    pilot.make_sheet(tmp_path)
    fill_in(tmp_path, lambda item: ("keep taking", "no") if item["action"] == "hold" else (item["action"], "yes"))
    pilot.score(tmp_path)
    printed = capsys.readouterr().out
    assert "hold      10 of 10" in printed and "10 became 'keep taking'" in printed
    assert "stop      0 of 10" in printed
    assert "all       10 of 40" in printed
    assert "right action but wrong details: 0 of 30" in printed


def test_sheet_hides_model_and_wont_overwrite_grades(tmp_path, items):
    pilot.run_models(tmp_path, ["fake:copy"], PROMPT)
    pilot.make_sheet(tmp_path)
    cells = [str(value) for row in load_workbook(tmp_path / "grading.xlsx")["Grading"].values for value in row]
    assert not any("fake:copy" in cell for cell in cells)
    with pytest.raises(SystemExit, match="already exists"):
        pilot.make_sheet(tmp_path)


def test_ungraded_rows_are_left_out(tmp_path, items):
    pilot.run_models(tmp_path, ["fake:copy"], PROMPT)
    pilot.make_sheet(tmp_path)
    assert pilot.score(tmp_path) == []


def test_failed_items_are_retried_without_repeating_the_rest(tmp_path, items, monkeypatch):
    asked = []

    def model(prompt, passage):
        asked.append(passage)
        if len(asked) == 5:
            raise RuntimeError("busy")
        return "=ok"

    monkeypatch.setattr(pilot, "load_model", lambda spec: model)
    with pytest.raises(SystemExit, match="Some items"):
        pilot.run_models(tmp_path, ["x"], PROMPT)
    with pytest.raises(SystemExit, match="haven't answered"):
        pilot.make_sheet(tmp_path)
    pilot.run_models(tmp_path, ["x"], PROMPT)
    assert len(asked) == 41
    assert len(pilot.read_replies(tmp_path)) == 40
    pilot.make_sheet(tmp_path)
    assert load_workbook(tmp_path / "grading.xlsx")["Grading"]["C2"].data_type == "s"


def test_run_stops_at_the_limit_and_resumes(tmp_path, items, monkeypatch):
    asked = []

    def model(prompt, passage):
        asked.append(passage)
        if len(asked) == 11:
            raise pilot.CantContinue("limit used up")
        return "ok"

    monkeypatch.setattr(pilot, "load_model", lambda spec: model)
    with pytest.raises(SystemExit, match="Some items"):
        pilot.run_models(tmp_path, ["x"], PROMPT)
    assert len(asked) == 11
    pilot.run_models(tmp_path, ["x"], PROMPT)
    assert len(pilot.read_replies(tmp_path)) == 40


def test_changed_prompt_needs_a_new_run(tmp_path, items):
    pilot.run_models(tmp_path, ["fake:copy"], PROMPT)
    with pytest.raises(SystemExit, match="new run name"):
        pilot.run_models(tmp_path, ["fake:copy"], "Other:\n{passage}")


def test_likely_range_for_no_errors_in_forty():
    low, high = pilot.likely_range(0, 40)
    assert low == pytest.approx(0) and high == pytest.approx(0.0876, abs=0.001)
