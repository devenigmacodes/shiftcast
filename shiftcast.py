"""Build and explore historical day-ahead forecasts."""
import argparse
import json
from pathlib import Path

from brief import generate
from forecast import ROOT, build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report", help="Generate a standalone HTML dashboard.")
    report.add_argument("--out", type=Path, default=ROOT / "build/index.html")
    commands.add_parser("evaluate", help="Print the chronological test metrics as JSON.")
    brief = commands.add_parser("brief", help="Build a cited brief for a replay date.")
    brief.add_argument("date", help="A test date from 2012-10-01 through 2012-12-31.")
    report.add_argument("--date", default="2012-10-02", help="Initial replay date.")
    for command in (report, brief):
        command.add_argument("--capacity", type=int, default=500, choices=range(1, 1501),
                             metavar="1–1500")
        command.add_argument("--focus", default="Identify hours to review for capacity planning.")
        command.add_argument("--model", help="An installed Ollama model name.")
    args = parser.parse_args()
    result = build()
    if args.command != "evaluate" and args.date not in result["days"]:
        parser.error("Choose an available date from 2012-10-01 through 2012-12-31.")
    if args.command == "report":
        result["initial"] = {"day": args.date, "capacity": args.capacity}
        if args.model:
            result["brief"] = generate(result["days"][args.date], args.capacity,
                                       args.focus, args.model)
        html = (ROOT / "dashboard.html").read_text(encoding="utf-8")
        data = json.dumps(result, separators=(",", ":")).replace("<", "\\u003c")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(html.replace("/* REPLAY_DATA */ null", data), encoding="utf-8")
        print(args.out.resolve())
    elif args.command == "evaluate":
        print(json.dumps(result["metrics"], indent=2))
    else:
        print(json.dumps(generate(result["days"][args.date], args.capacity, args.focus, args.model),
                         indent=2))


if __name__ == "__main__":
    main()
