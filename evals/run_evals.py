"""Asks the real bot every question in golden_set.csv, and measures how good it is.

Run it from the main project folder:     python -m evals.run_evals
Only some questions, by their id:        python -m evals.run_evals 12 34 42
Forget the unfinished run, start again:  python -m evals.run_evals --new
Compare the LLMs on the same questions:  python -m evals.run_evals --sarvam   (or --groq)
It uses your real keys from .env.

Every answer is saved at once. If a limit stops the run, use the same command later:
it continues with the questions that are still missing.

How to write a row in golden_set.csv:
- question: ">>" separates the messages of a longer chat. We check the last answer.
- expected_facts: ";" means all of them are needed, "|" means one of them is enough.
  They are compared with the English draft of the answer, so write them in English.
- forbidden: text that must NOT be in the answer. "|" separates several.
- An empty cell means: do not check this.
"""
import csv
import logging
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from langchain_core.exceptions import OutputParserException

import app.llm as llm
from app.conversation import send_message
from app.logging_setup import get_status_code

FOLDER = Path(__file__).resolve().parent
GOLDEN_SET = FOLDER / "golden_set.csv"
HISTORY = FOLDER / "history.csv"  # one line for each full run, to see if we improve

# The pause between two questions. The free Groq plan allows only 10 requests per minute.
PAUSE_SECONDS = {"groq": 6, "sarvam": 2}
WAIT_SECONDS = 30   # after a failed call, when we don't know how long to wait
MAX_TRIES = 3
CHECKS = ["route", "scheme", "facts", "forbidden", "language"]


class FailureCollector(logging.Handler):
    """Remembers the LLM and Pinecone failures.

    The bot hides a failure from the citizen with a backup reply. That is good in real life,
    but here it would look like a wrong answer. So we must know when it happened.
    """

    def __init__(self) -> None:
        super().__init__()
        self.errors = []

    def emit(self, record: logging.LogRecord) -> None:
        """Every recovered failure in our app is logged by log_failure, with its error."""
        if hasattr(record, "error"):
            self.errors.append(record.error)


def explain(error: Exception) -> str:
    """Say in simple words why a call failed."""
    if isinstance(error, OutputParserException):
        return f"{llm.provider} answered in the wrong format, {MAX_TRIES} times."
    text = str(error)
    if "per day" in text:
        again = re.search(r"try again in ([\dhms.]+\w)", text)
        when = f" Groq says: try again in {again[1]}." if again else " Try again tomorrow."
        return "Groq's limit for one DAY is used up." + when
    if isinstance(error, ValueError):  # for example: the key is missing in .env
        return text
    code = get_status_code(error)
    if code in (401, 403):
        return f"The {llm.provider} key is not accepted. Check it in .env."
    if code in (402, 429):
        return f"You reached a limit of {llm.provider}, or your credits are used up."
    return f"{type(error).__name__} (status {code}). Check your internet and your keys in .env."


def results_file() -> Path:
    """Every answer of the last run, to read in Excel. Each LLM has its own file."""
    return FOLDER / f"results-{llm.provider}.csv"


def seconds_to_wait(error: Exception) -> float:
    """Groq often says how long to wait, for example "try again in 7.66s"."""
    if isinstance(error, OutputParserException):
        return 1  # waiting does not help against a wrong format
    again = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", str(error))
    return int(again[1] or 0) * 60 + float(again[2]) + 1 if again else WAIT_SECONDS


def simplify(text: str) -> str:
    """Make texts easy to compare: small letters, and 6,000 becomes 6000."""
    return text.lower().replace(",", "").replace("’", "'")


def has_any(text: str, options: str) -> bool:
    """Return True when at least one option is in the text. "|" separates the options."""
    return any(simplify(option.strip()) in simplify(text) for option in options.split("|"))


def check_answer(row: dict, state: dict) -> dict:
    """Compare one answer with the golden set. None means: this was not checked."""
    draft = state["draft"]
    # Forbidden text, such as an Aadhaar number, must not be anywhere in the chat
    everything = " ".join([draft, *(message.content for message in state["messages"])])
    routes = [route.strip() for route in row["expected_route"].split("|")]
    return {
        "route": state["route"] in routes if row["expected_route"] else None,
        "scheme": state.get("scheme_id") == row["expected_scheme"]
        if row["expected_scheme"] else None,
        "facts": all(has_any(draft, fact) for fact in row["expected_facts"].split(";"))
        if row["expected_facts"] else None,
        "forbidden": not has_any(everything, row["forbidden"]) if row["forbidden"] else None,
        "language": state["language"] == row["language"],
    }


def ask(question: str) -> tuple[dict, list[float]]:
    """Send every message of one chat. Return the last state and the seconds per message."""
    thread_id = f"eval-{uuid4()}"  # a new chat, so the questions don't affect each other
    seconds = []
    for message in question.split(">>"):
        start = time.perf_counter()
        state = send_message(message.strip(), thread_id)
        seconds.append(time.perf_counter() - start)
    return state, seconds


def run_row(row: dict, failures: FailureCollector) -> dict | None:
    """Ask one question. None means: an LLM call failed every time, so there is no result."""
    for attempt in range(1, MAX_TRIES + 1):
        failures.errors.clear()
        state, seconds = ask(row["question"])
        if not failures.errors:
            break
        error = failures.errors[-1]
        # Waiting a minute does not help against the limit for one day
        if attempt == MAX_TRIES or "per day" in str(error):
            return None
        wait = seconds_to_wait(error)
        print(f"      {type(error).__name__}, waiting {wait:.0f} seconds...")
        time.sleep(wait)

    checks = check_answer(row, state)
    return {
        **row,
        "status": "WRONG" if False in checks.values() else "OK",
        "problems": ", ".join(name for name in CHECKS if checks[name] is False),
        "route": state["route"],
        "scheme": state.get("scheme_id") or "",
        "answer_language": state["language"],
        "draft": state["draft"],
        "reply": state["messages"][-1].content,
        "seconds": " + ".join(f"{second:.2f}" for second in seconds),
    }


def percent(results: list[dict]) -> str:
    """Write a score like "90% (18 of 20)"."""
    if not results:
        return "-"
    good = sum(result["status"] == "OK" for result in results)
    return f"{100 * good / len(results):.0f}% ({good} of {len(results)})"


def print_group(results: list[dict], column: str) -> None:
    """Print one score for each value in a column, for example for each language."""
    for value in sorted({result[column] for result in results}):
        group = [result for result in results if result[column] == value]
        print(f"  {value or 'any':24} {percent(group)}")


def print_report(results: list[dict]) -> dict:
    """Print the scores. Return the numbers for history.csv."""
    print("\n===== Score =====")
    print(f"All questions: {percent(results)}")
    print("\nBy language:")
    print_group(results, "language")
    print("\nBy expected route:")
    print_group(results, "expected_route")
    print("\nWhat was wrong:")
    for name in CHECKS:
        print(f"  {name:24} {sum(name in r['problems'].split(', ') for r in results)}")

    seconds = sorted(float(part) for r in results for part in r["seconds"].split(" + "))
    p50 = statistics.median(seconds)
    p95 = seconds[min(len(seconds) - 1, int(0.95 * len(seconds)))]
    print(f"\nSpeed for each message: half are faster than {p50:.1f} s, 95% than {p95:.1f} s")
    good = sum(result["status"] == "OK" for result in results)
    return {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "provider": llm.provider,
        "correct": good,
        "questions": len(results),
        "percent": round(100 * good / len(results), 1),
        "p50_seconds": round(p50, 2),
        "p95_seconds": round(p95, 2),
    }


def read_golden_set() -> list[dict]:
    """Read all the rows. utf-8-sig keeps Marathi and Hindi correct, also in Excel."""
    with GOLDEN_SET.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def read_unfinished_run(rows: list[dict]) -> list[dict]:
    """Return the saved results if the last run stopped in the middle. Otherwise []."""
    if not results_file().exists():
        return []
    with results_file().open(encoding="utf-8-sig", newline="") as file:
        saved = list(csv.DictReader(file))
    # Keep a result only if its row in the golden set is still exactly the same
    saved = [result for result in saved if any(row.items() <= result.items() for row in rows)]
    return saved if len(saved) < len(rows) else []


def save_results(results: list[dict]) -> None:
    """Save every answer, so you can read them in Excel."""
    with results_file().open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)


def save_history(numbers: dict) -> None:
    """Add one line to the history, so we can compare before and after a change."""
    is_new = not HISTORY.exists()
    with HISTORY.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(numbers))
        if is_new:
            writer.writeheader()
        writer.writerow(numbers)


def print_result(result: dict) -> None:
    """Print one line for a question, and the details when the answer was wrong."""
    print(f"{result['status']:5} {result['id']:>3} | {result['question']}")
    if result["status"] == "WRONG":
        print(f"      wrong: {result['problems']} | route: {result['route']} | "
              f"language: {result['answer_language']}\n      answer: {result['draft']}")


def main() -> None:
    """Run the questions, save every result, and print the report."""
    sys.stdout.reconfigure(encoding="utf-8")  # so Windows can print Marathi
    llm.use_backup_model = False
    failures = FailureCollector()
    logging.getLogger("app").addHandler(failures)
    logging.getLogger("app").propagate = False  # keep the log lines out of our report

    rows = read_golden_set()
    for name in llm.MODELS:
        if f"--{name}" in sys.argv:
            llm.provider = name
    wanted_ids = [argument for argument in sys.argv[1:] if not argument.startswith("--")]
    print(f"Testing the bot with {llm.provider}.")
    results = []
    if wanted_ids:
        rows = [row for row in rows if row["id"] in wanted_ids]
    elif "--new" not in sys.argv:
        results = read_unfinished_run(rows)
        if results:
            print(f"Continuing the last run. {len(results)} questions are already done.")

    done_ids = {result["id"] for result in results}
    for row in rows:
        if row["id"] in done_ids:
            continue
        result = run_row(row, failures)
        if result is None:
            print(f"\nStopped at question {row['id']}. {explain(failures.errors[-1])}")
            break
        results.append(result)
        print_result(result)
        if not wanted_ids:  # a few chosen questions must not replace the full run
            save_results(results)
        time.sleep(PAUSE_SECONDS[llm.provider])

    if not results:
        return
    numbers = print_report(results)
    if wanted_ids:
        return
    if len(results) < len(rows):
        print(f"\n{len(rows) - len(results)} questions are missing. "
              "Use the same command later to continue.")
    else:
        save_history(numbers)
        print(f"\nFinished. Every answer is in {results_file().name}. Open it in Excel.")


if __name__ == "__main__":
    main()
