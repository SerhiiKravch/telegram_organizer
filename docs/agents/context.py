"""Print a small issue brief or list unclaimed dependency-ready issues."""

import argparse
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_issues(backlog: str) -> dict:
    issues = {}
    for block in re.split(r"(?m)^## ", backlog):
        for section in re.split(r"(?m)^### ", block)[1:]:
            title, detail = section.strip().split("\n", 1)
            key = title.split()[0]
            if not re.fullmatch(r"TO-\d{3}", key):
                continue
            if key in issues:
                raise ValueError(f"Duplicate issue {key}")
            metadata = detail.strip().splitlines()[0]
            status, _, prerequisites = metadata.split(" · ")
            if status not in {"Open", "In progress", "Blocked", "Done"}:
                raise ValueError(f"Check status for {key}")
            if not re.fullmatch(
                r"Depends on (M0\.5|TO-\d{3}(, TO-\d{3})*)", prerequisites
            ):
                raise ValueError(f"Check dependencies for {key}")
            issues[key] = (
                status,
                prerequisites.removeprefix("Depends on ").split(", "),
                section.strip(),
            )
    return issues


def routes(table: str) -> dict:
    result = {}
    for line in table.splitlines():
        if line.startswith("| TO-"):
            span, sections, adrs = (cell.strip() for cell in line.split("|")[1:4])
            nums = [int(x) for x in re.findall(r"TO-(\d+)", span)]
            for number in range(nums[0], nums[-1] + 1):
                key = f"TO-{number:03}"
                if key in result:
                    raise ValueError(f"Overlapping routes for {key}")
                result[key] = f"{sections}. ADRs {adrs}"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("issue", nargs="?")
    mode.add_argument("--ready", action="store_true")
    args = parser.parse_args()
    backlog = (HERE.parent / "BACKLOG.md").read_text(encoding="utf-8")
    issues = read_issues(backlog)
    sources = routes((HERE / "CONTEXT_MAP.md").read_text(encoding="utf-8"))
    if issues.keys() != sources.keys():
        parser.error(f"Check context map for {issues.keys() ^ sources.keys()}")
    try:
        registry = (HERE / "TASK_REGISTRY.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        registry = ""  # Fresh checkouts have no local claims.
    claimed = set(re.findall(r"(?m)^\|\s*(TO-\d{3})\s*\|", registry))
    done = {key for key, (state, _, _) in issues.items() if state == "Done"}
    if "## M0.5 · AI development workflow · Done" in backlog:
        done.add("M0.5")
    if args.ready:
        print("Unclaimed candidates only. Check milestone authorization before work.")
        for key, (state, deps, body) in issues.items():
            if state == "Open" and key not in claimed and done.issuperset(deps):
                print(body.splitlines()[0])
        return
    if args.issue not in issues:
        parser.error("Use an existing TO-NNN issue ID")
    _, deps, body = issues[args.issue]
    print(body)
    print("\nIncomplete prerequisites:", ", ".join(sorted(set(deps) - done)) or "none")
    print("Claimed:", "yes" if args.issue in claimed else "no")
    print("Read selectively:", sources[args.issue])
    for key in [args.issue, *deps]:
        for folder in ["handoffs", "summaries/tasks", "summaries/milestones"]:
            path = HERE / folder / f"{key}.md"
            if path.is_file():
                print("Verify freshness:", path.relative_to(HERE.parent.parent))


if __name__ == "__main__":
    main()
