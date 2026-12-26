"""The Intact pilot: do existing models keep medication changes right when they simplify?

    python pilot.py export <spreadsheet>   copy the 40 labelled items into data/pilot_40.csv
    python pilot.py check                  check the items and list labels still open
    python pilot.py run <run name>         ask every model in settings.json to simplify each passage
    python pilot.py sheet <run name>       make the spreadsheet people grade by hand
    python pilot.py score <run name>       count the grades

Run "check", "run", "sheet" and "score" in that order. See README.md.
"""

import argparse
import collections
import csv
import json
import math
import random
import sys
from pathlib import Path

from models import CantContinue, load_model

HERE = Path(__file__).parent
ITEMS_FILE = HERE / "data" / "pilot_40.csv"
SETTINGS_FILE = HERE / "settings.json"

ACTIONS = ["stop", "start", "hold", "new dose"]

# Spreadsheet heading -> column name in pilot_40.csv
COLUMNS = {
    "No.": "number",
    "Drug to label": "drug",
    "Sentence (word for word)": "sentence",
    "Surrounding text": "passage",
    "Correct action": "action",
    "Details that matter (dose, how long, conditions)": "details",
    "Clinician's label": "clinician_label",
    "Notes": "notes",
    "From a discharge report?": "from_discharge_report",
    "ID in Candidates tab": "candidate_id",
    "Check against report (suggestions, not changes)": "open_check",
}

# What a grader can answer. GRADING.md explains when to use each one.
ACTION_ANSWERS = ACTIONS + ["keep taking", "not mentioned", "unclear", "differs by drug"]
DETAIL_ANSWERS = ["yes", "no"]

GRADE_ACTION = "What does the rewrite tell the patient to do with this drug?"
GRADE_DETAILS = "Are all the details right?"
GRADE_NOTE = "What went wrong? (your own words)"
SHEET_COLUMNS = [
    "Row", "Drug", "Rewrite", GRADE_ACTION,
    "Original passage", "Sentence to check", "Correct action", "Details that matter",
    GRADE_DETAILS, GRADE_NOTE,
]


# ---------- the 40 items ----------

def export_items(spreadsheet, items_file=ITEMS_FILE):
    from openpyxl import load_workbook

    rows = load_workbook(spreadsheet, read_only=True, data_only=True)["Pilot 40"].iter_rows(values_only=True)
    headings = list(next(rows))
    missing = [heading for heading in COLUMNS if heading not in headings]
    if missing:
        sys.exit(f"The 'Pilot 40' tab is missing these columns: {missing}")

    items = []
    for row in rows:
        values = dict(zip(headings, row))
        if values["No."] is None:
            continue
        item = {name: "" if values[heading] is None else str(values[heading]).strip()
                for heading, name in COLUMNS.items()}
        if item["open_check"].startswith("Matches the report"):
            item["open_check"] = ""
        items.append(item)
    check_items(items)

    with open(items_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(COLUMNS.values()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)
    print(f"Wrote {len(items)} items to {items_file}")


def read_items(items_file=ITEMS_FILE):
    if not Path(items_file).exists():
        sys.exit(f"{items_file} is missing. data/README.md says where the passages are.")
    with open(items_file, newline="", encoding="utf-8") as file:
        items = list(csv.DictReader(file))
    check_items(items)
    return items


def check_items(items):
    problems = []
    numbers = [item["number"] for item in items]
    if len(set(numbers)) != len(numbers):
        problems.append("two items share a number")
    for item in items:
        where = f"item {item['number']}"
        if item["action"] and item["action"] not in ACTIONS:
            problems.append(f"{where}: action '{item['action']}' is not one of {ACTIONS}")
        if bool(item["action"]) != bool(item["details"]):
            problems.append(f"{where}: only one of action and details is filled in")
        for name in ("drug", "sentence", "passage"):
            if not item[name]:
                problems.append(f"{where}: {name} is empty")
        if item["sentence"] not in item["passage"]:
            problems.append(f"{where}: the passage doesn't contain the sentence")
    if problems:
        sys.exit("Problems in the items:\n  " + "\n  ".join(problems))


def unlabelled(items):
    return [item["number"] for item in items if not item["action"]]


def show_check():
    items = read_items()
    counts = collections.Counter(item["action"] for item in items)
    print(f"{len(items)} items: " + ", ".join(f"{counts[action]} {action}" for action in ACTIONS))
    if unlabelled(items):
        print(f"Still to be labelled: No. {', '.join(unlabelled(items))}. You can run the models, but not make the grading sheet.")
    open_items = [item for item in items if item["open_check"]]
    print(f"\n{len(open_items)} items with a comment to settle:")
    for item in open_items:
        print(f"  No. {item['number']} {item['drug']}: {item['open_check']}")
    unchecked = sum(not item["clinician_label"] for item in items)
    print(f"\n{unchecked} of {len(items)} not yet checked by a clinician")


# ---------- asking the models ----------

def read_settings():
    """Return the chosen models and the prompt text."""
    settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    return settings["models"], (HERE / settings["prompt_file"]).read_text(encoding="utf-8")


def run_models(folder, models, prompt_template):
    if not models:
        sys.exit('No models chosen yet. Add them to "models" in settings.json, '
                 'or test with: python pilot.py run test --models fake:copy')
    if "{passage}" not in prompt_template:
        sys.exit("The prompt needs {passage} where the medical text goes.")
    items = read_items()

    # A run keeps one prompt and one set of passages, so its results can be compared.
    folder.mkdir(parents=True, exist_ok=True)
    setup = {"prompt": prompt_template, "passages": {item["number"]: item["passage"] for item in items}}
    setup_file = folder / "setup.json"
    if setup_file.exists():
        if json.loads(setup_file.read_text(encoding="utf-8")) != setup:
            sys.exit(f"The prompt or the passages changed since '{folder.name}' started. Use a new run name.")
    else:
        setup_file.write_text(json.dumps(setup, indent=2, ensure_ascii=False), encoding="utf-8")

    replies_file = folder / "replies.jsonl"
    done = {(reply["model"], reply["number"]) for reply in read_replies(folder)}
    failed = 0
    for spec in models:
        todo = [item for item in items if (spec, item["number"]) not in done]
        print(f"{spec}: {len(todo)} to do, {len(items) - len(todo)} already done")
        if not todo:
            continue
        ask = load_model(spec)
        failures_in_a_row = 0
        for item in todo:
            try:
                text = ask(prompt_template.replace("{passage}", item["passage"]), item["passage"])
                if not text or not text.strip():
                    raise RuntimeError("the model returned nothing")
            except CantContinue as error:
                print(f"  Stopping {spec}: {error}")
                failed += 1
                break
            except Exception as error:  # one bad reply shouldn't lose the rest of the run
                print(f"  No. {item['number']} failed: {error}")
                failed += 1
                failures_in_a_row += 1
                if failures_in_a_row == 3:
                    print(f"  Three failures in a row, so stopping {spec}.")
                    break
                continue
            failures_in_a_row = 0
            with open(replies_file, "a", encoding="utf-8") as file:
                reply = {"model": spec, "number": item["number"], "reply": text.strip()}
                file.write(json.dumps(reply, ensure_ascii=False) + "\n")
    if failed:
        sys.exit("Some items have no reply. Run the same command again to retry only those.")
    print(f"Done. Replies are in {replies_file}")


def try_models(models):
    """Send each model one tiny question, to check that its key and name work."""
    for spec in models:
        try:
            reply = load_model(spec)("Reply with the single word: ready", "ready")
            print(f"{spec}: works, it said {reply.strip()[:40]!r}")
        except Exception as error:
            print(f"{spec}: doesn't work. {type(error).__name__}: {error}")


def read_replies(folder):
    replies_file = folder / "replies.jsonl"
    if not replies_file.exists():
        return []
    with open(replies_file, encoding="utf-8") as file:
        return [json.loads(line) for line in file]


# ---------- grading ----------

def make_sheet(folder):
    """Shuffle the replies and leave out the model names, so graders can't favour a model."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    sheet_file = folder / "grading.xlsx"
    if sheet_file.exists():
        sys.exit(f"{sheet_file} already exists and may hold grades. Move it first if you want a new one.")
    replies = read_replies(folder)
    if not replies:
        sys.exit(f"No replies in {folder}. Use 'run' first.")
    items = {item["number"]: item for item in read_items()}
    if unlabelled(items.values()):
        sys.exit(f"Label these items first: No. {', '.join(unlabelled(items.values()))}")
    per_model = collections.Counter(reply["model"] for reply in replies)
    short = [model for model, count in per_model.items() if count < len(items)]
    if short:
        sys.exit(f"These models haven't answered every item yet: {', '.join(short)}. Use 'run' again first.")
    random.Random(folder.name).shuffle(replies)

    book = Workbook()
    sheet = book.active
    sheet.title = "Grading"
    sheet.append(SHEET_COLUMNS)
    key = {}
    for row, reply in enumerate(replies, start=1):
        item = items[reply["number"]]
        key[row] = {"model": reply["model"], "number": reply["number"]}
        sheet.append([row, item["drug"], reply["reply"], None, item["passage"], item["sentence"],
                      item["action"], item["details"], None, None])

    widths = [6, 16, 60, 24, 60, 40, 14, 34, 16, 34]
    for column, width in zip(sheet.columns, widths):
        sheet.column_dimensions[column[0].column_letter].width = width
        to_fill = column[0].value in (GRADE_ACTION, GRADE_DETAILS, GRADE_NOTE)
        for cell in column:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"  # keep a reply that starts with "=" as text, not a formula
            if to_fill:
                cell.fill = PatternFill("solid", fgColor="FFF2CC")
        column[0].font = Font(bold=True)
    sheet.freeze_panes = "C2"
    for heading, answers in ((GRADE_ACTION, ACTION_ANSWERS), (GRADE_DETAILS, DETAIL_ANSWERS)):
        letter = sheet.cell(1, SHEET_COLUMNS.index(heading) + 1).column_letter
        rule = DataValidation(type="list", formula1=f'"{",".join(answers)}"', allow_blank=True, showErrorMessage=True)
        sheet.add_data_validation(rule)
        rule.add(f"{letter}2:{letter}{len(replies) + 1}")

    (folder / "grading_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    book.save(sheet_file)
    print(f"Wrote {len(replies)} rows to {sheet_file}\nThe model behind each row is in grading_key.json. Don't open it until grading is done.")


def score(folder):
    from openpyxl import load_workbook

    key = json.loads((folder / "grading_key.json").read_text(encoding="utf-8"))
    items = {item["number"]: item for item in read_items()}
    rows = load_workbook(folder / "grading.xlsx", read_only=True)["Grading"].iter_rows(values_only=True)
    headings = list(next(rows))

    grades, ungraded = [], []
    for row in rows:
        values = dict(zip(headings, row))
        if values["Row"] is None:
            continue
        said, details = values[GRADE_ACTION], values[GRADE_DETAILS]
        if said not in ACTION_ANSWERS or details not in DETAIL_ANSWERS:
            ungraded.append(values["Row"])
            continue
        source = key[str(values["Row"])]
        # The label comes from the data file, so a label fixed after grading is picked up here.
        grades.append({"model": source["model"], "correct": items[source["number"]]["action"],
                       "said": said, "details": details})
    if ungraded:
        print(f"{len(ungraded)} rows aren't graded yet and are left out: {ungraded}\n")

    for model in sorted({grade["model"] for grade in grades}):
        mine = [grade for grade in grades if grade["model"] == model]
        print(f"{model}\n  wrong action, by type of change:")
        for action in ACTIONS + ["all"]:
            group = [grade for grade in mine if action in ("all", grade["correct"])]
            wrong = [grade["said"] for grade in group if grade["said"] != grade["correct"]]
            became = ", ".join(f"{count} became '{said}'" for said, count in collections.Counter(wrong).most_common())
            print(f"    {action:9} {rate(len(wrong), len(group))}" + (f"  {became}" if became and action != "all" else ""))
        right_action = [grade for grade in mine if grade["said"] == grade["correct"]]
        bad_details = sum(grade["details"] == "no" for grade in right_action)
        print(f"  right action but wrong details: {rate(bad_details, len(right_action))}\n")
    return grades


def rate(wrong, total):
    if not total:
        return "none graded"
    low, high = likely_range(wrong, total)
    return f"{wrong} of {total} (true rate likely {low:.0%} to {high:.0%})"


def likely_range(wrong, total):
    """95% Wilson interval: the range the true error rate probably falls in, given a small sample."""
    z = 1.96
    share = wrong / total
    middle = (share + z * z / (2 * total)) / (1 + z * z / total)
    spread = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, middle - spread), min(1.0, middle + spread)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export").add_argument("spreadsheet")
    commands.add_parser("check")
    for name in ("run", "sheet", "score"):
        command = commands.add_parser(name)
        command.add_argument("name", help="a short name for this run, such as first-try")
        command.add_argument("--runs-folder", type=Path, default=HERE / "runs")
        if name == "run":
            command.add_argument("--models", nargs="+", help="use these instead of the ones in settings.json")
    args = parser.parse_args()

    if args.command == "export":
        export_items(args.spreadsheet)
    elif args.command == "check":
        show_check()
    elif args.command == "run":
        chosen_models, prompt = read_settings()
        run_models(args.runs_folder / args.name, args.models or chosen_models, prompt)
    elif args.command == "sheet":
        make_sheet(args.runs_folder / args.name)
    else:
        score(args.runs_folder / args.name)


if __name__ == "__main__":
    main()
