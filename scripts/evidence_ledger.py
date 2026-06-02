import argparse
import json
from datetime import datetime
from pathlib import Path


def load(path: Path) -> dict:
    if not path.exists():
        return {"created_at": datetime.now().isoformat(timespec="seconds"), "candidates": [], "evidence": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--platform", default="小红书")
    parser.add_argument("--query", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--url", default="")
    parser.add_argument("--author", default="")
    parser.add_argument("--date", default="")
    parser.add_argument("--notes", default="")
    parser.add_argument("--screenshot", default="")


def main() -> None:
    parser = argparse.ArgumentParser(description="Maintain a Chinese social research evidence ledger.")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("--out", required=True)
    init.add_argument("--topic", default="")

    cand = sub.add_parser("add-candidate")
    cand.add_argument("--ledger", required=True)
    add_common(cand)
    cand.add_argument("--priority", choices=["high", "medium", "low"], default="medium")
    cand.add_argument("--reason", required=True)

    ev = sub.add_parser("add-evidence")
    ev.add_argument("--ledger", required=True)
    add_common(ev)
    ev.add_argument("--claim", required=True)
    ev.add_argument("--excerpt", default="")
    ev.add_argument("--comment-signal", default="")
    ev.add_argument("--claim-status", default="anecdote")
    ev.add_argument("--relevance", type=int, default=3)
    ev.add_argument("--freshness", type=int, default=3)
    ev.add_argument("--credibility", type=int, default=3)
    ev.add_argument("--ad-risk", choices=["low", "medium", "high"], default="medium")

    args = parser.parse_args()

    if args.command == "init":
        out = Path(args.out)
        data = load(out)
        data["topic"] = args.topic
        save(out, data)
        print(f"initialized {out}")
        return

    ledger = Path(args.ledger)
    data = load(ledger)

    if args.command == "add-candidate":
        data.setdefault("candidates", []).append({
            "id": f"C{len(data.get('candidates', [])) + 1}",
            "platform": args.platform,
            "query": args.query,
            "title": args.title,
            "url": args.url,
            "author": args.author,
            "date": args.date,
            "priority": args.priority,
            "reason": args.reason,
            "notes": args.notes,
            "screenshot": args.screenshot,
        })
    elif args.command == "add-evidence":
        data.setdefault("evidence", []).append({
            "id": len(data.get("evidence", [])) + 1,
            "platform": args.platform,
            "query": args.query,
            "title": args.title,
            "url": args.url,
            "author": args.author,
            "date": args.date,
            "claim": args.claim,
            "excerpt": args.excerpt,
            "comment_signal": args.comment_signal,
            "claim_status": args.claim_status,
            "relevance": max(1, min(5, args.relevance)),
            "freshness": max(1, min(5, args.freshness)),
            "credibility": max(1, min(5, args.credibility)),
            "ad_risk": args.ad_risk,
            "notes": args.notes,
            "screenshot": args.screenshot,
        })

    save(ledger, data)
    print(f"updated {ledger}")


if __name__ == "__main__":
    main()
