import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote


def run_cmd(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    started = time.time()
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
    )
    elapsed = time.time() - started
    return proc.returncode, proc.stdout + proc.stderr + f"\n__elapsed_seconds__={elapsed:.2f}\n"


def parse_marker_json(output: str, marker: str) -> dict:
    if marker not in output:
        return {}
    raw = output.split(marker, 1)[1].strip()
    raw = raw.rsplit("__elapsed_seconds__=", 1)[0].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def note_url(feed_id: str, xsec_token: str) -> str:
    return (
        f"https://www.xiaohongshu.com/explore/{quote(feed_id, safe='')}"
        f"?xsec_token={quote(xsec_token, safe='')}&xsec_source=pc_search"
    )


def text_score(text: str, topic_terms: list[str]) -> int:
    text = text.lower()
    score = 0
    for term in topic_terms:
        if term and term.lower() in text:
            score += 4
    for term in ("泡", "池", "oc", "offer", "入池", "开奖", "timeline", "被捞", "主管面", "hr"):
        if term.lower() in text:
            score += 2
    return score


def simplify_feed(feed: dict, query: str, topic_terms: list[str]) -> dict | None:
    if feed.get("modelType") != "note":
        return None
    card = feed.get("noteCard") or {}
    title = card.get("displayTitle") or ""
    user = card.get("user") or {}
    interact = card.get("interactInfo") or {}
    corner = card.get("cornerTagInfo") or []
    published = ""
    for item in corner:
        if item.get("type") == "publish_time":
            published = item.get("text") or ""
            break
    comment_count = parse_count(interact.get("commentCount"))
    liked_count = parse_count(interact.get("likedCount"))
    collected_count = parse_count(interact.get("collectedCount"))
    score = text_score(title, topic_terms) + min(comment_count, 50) // 5 + min(liked_count, 50) // 10
    return {
        "id": feed.get("id") or "",
        "xsec_token": feed.get("xsecToken") or "",
        "query": query,
        "title": title,
        "author": user.get("nickname") or user.get("nickName") or "",
        "published": published,
        "comment_count": comment_count,
        "liked_count": liked_count,
        "collected_count": collected_count,
        "url": note_url(feed.get("id") or "", feed.get("xsecToken") or ""),
        "score": score,
        "status": "search_result",
    }


def parse_count(value) -> int:
    if value is None:
        return 0
    text = str(value).strip()
    if not text:
        return 0
    multiplier = 1
    if text.endswith("万"):
        multiplier = 10000
        text = text[:-1]
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return 0
    return int(float(match.group(0)) * multiplier)


def extract_detail(output: str) -> dict:
    data = parse_marker_json(output, "GET_FEED_DETAIL_RESULT:")
    detail = data.get("detail") or {}
    note = detail.get("note") or {}
    comments = (detail.get("comments") or {}).get("list") or []
    if not note.get("title") and not note.get("desc"):
        return {"readable": False, "reason": "empty_detail", "comments": []}
    return {
        "readable": True,
        "title": note.get("title") or "",
        "desc": note.get("desc") or "",
        "time": note.get("time"),
        "last_update_time": note.get("lastUpdateTime"),
        "interact": note.get("interactInfo") or {},
        "comments": [
            {
                "content": c.get("content") or "",
                "like_count": parse_count(c.get("likeCount")),
                "reply_count": parse_count(c.get("subCommentCount")),
                "replies": [
                    {
                        "content": sc.get("content") or "",
                        "author": (sc.get("userInfo") or {}).get("nickname") or "",
                    }
                    for sc in (c.get("subComments") or [])[:2]
                ],
            }
            for c in comments[:8]
        ],
    }


def classify(item: dict) -> str:
    text = f"{item.get('title','')} {item.get('desc','')}".lower()
    if any(term in text for term in ("进裙", "进群", "私信", "拉入", "群已满")):
        return "交流群/引流"
    if "timeline" in text or "面经" in text:
        return "timeline/面经"
    if "泡" in text and ("出来" in text or "offer" in text or "oc" in text):
        return "泡池后成功"
    if "多久" in text or "一个月" in text:
        return "等待时长"
    if "求问" in text or "求助" in text:
        return "求助/状态交流"
    return "相关帖子"


def risk_label(item: dict) -> str:
    text = f"{item.get('title','')} {item.get('desc','')}".lower()
    if any(term in text for term in ("进裙", "进群", "私信", "拉入", "群已满", "请进裙")):
        return "medium: 交流群/私信引流，正文价值一般，评论可能有信息"
    if any(term in text for term in ("资料", "领取", "课程", "咨询")):
        return "medium: 可能存在资料/课程引流"
    return "low"


def main() -> None:
    parser = argparse.ArgumentParser(description="Fast Xiaohongshu source-finding wrapper.")
    parser.add_argument(
        "--adapter-root",
        default="",
        help="Path to XiaohongshuSkills root. Defaults to this skill's vendored adapter.",
    )
    parser.add_argument("--topic", required=True)
    parser.add_argument("--queries", nargs="*", default=[])
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-candidates", type=int, default=10)
    parser.add_argument("--deep-read", type=int, default=8, help="Maximum detail attempts")
    parser.add_argument("--target-readable", type=int, default=5, help="Stop after this many readable notes")
    parser.add_argument("--comment-read", type=int, default=3)
    parser.add_argument("--comment-limit", type=int, default=8)
    args = parser.parse_args()

    adapter = Path(args.adapter_root) if args.adapter_root else Path(__file__).resolve().parents[1] / "vendor" / "XiaohongshuSkills"
    if not (adapter / "scripts" / "cdp_publish.py").exists():
        raise SystemExit(f"Adapter not found: {adapter}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    queries = args.queries or [args.topic]
    topic_terms = [part for part in re.split(r"\s+", args.topic) if part]
    all_candidates: list[dict] = []
    timings: list[dict] = []

    for i, query in enumerate(queries, start=1):
        cmd = [
            sys.executable,
            "scripts/cdp_publish.py",
            "--reuse-existing-tab",
            "search-feeds",
            "--keyword",
            query,
            "--sort-by",
            "最新",
            "--note-type",
            "图文",
            "--skip-recommendations",
        ]
        code, output = run_cmd(cmd, adapter, timeout=90)
        (out / f"search-{i:02d}.txt").write_text(output, encoding="utf-8")
        timings.append({"step": f"search:{query}", "ok": code == 0, "elapsed": elapsed_from_output(output)})
        if code != 0:
            continue
        data = parse_marker_json(output, "SEARCH_FEEDS_RESULT:")
        for feed in data.get("feeds", []):
            item = simplify_feed(feed, query, topic_terms)
            if item and item["id"] and item["xsec_token"]:
                all_candidates.append(item)

    dedup: dict[str, dict] = {}
    for item in all_candidates:
        old = dedup.get(item["id"])
        if not old or item["score"] > old["score"]:
            dedup[item["id"]] = item
    candidates = sorted(dedup.values(), key=lambda x: x["score"], reverse=True)[: args.max_candidates]

    attempts = 0
    readable_seen = 0
    for item in candidates:
        if attempts >= args.deep_read or readable_seen >= args.target_readable:
            break
        attempts += 1
        cmd = [
            sys.executable,
            "scripts/cdp_publish.py",
            "--reuse-existing-tab",
            "get-feed-detail",
            "--feed-id",
            item["id"],
            "--xsec-token",
            item["xsec_token"],
            "--xsec-source",
            "pc_search",
        ]
        if readable_seen < args.comment_read:
            cmd.extend(["--load-all-comments", "--limit", str(args.comment_limit), "--scroll-speed", "fast"])
        code, output = run_cmd(cmd, adapter, timeout=90)
        (out / f"detail-{attempts:02d}-{item['id']}.txt").write_text(output, encoding="utf-8")
        timings.append({"step": f"detail:{item['title'][:24]}", "ok": code == 0, "elapsed": elapsed_from_output(output)})
        if code != 0:
            item["status"] = "detail_failed"
            item["detail_error"] = output.splitlines()[-3:]
            continue
        detail = extract_detail(output)
        if not detail.get("readable"):
            item["status"] = detail.get("reason", "detail_unreadable")
            continue
        item.update(detail)
        item["status"] = "readable"
        item["category"] = classify(item)
        item["risk"] = risk_label(item)
        item["why_open"] = make_why(item)
        readable_seen += 1

    result = {
        "topic": args.topic,
        "queries": queries,
        "timings": timings,
        "candidates": candidates,
        "readable_count": sum(1 for item in candidates if item.get("status") == "readable"),
    }
    (out / "quick-find-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "quick-find-report.md").write_text(render_markdown(result), encoding="utf-8")
    print(json.dumps({"out": str(out), "readable_count": result["readable_count"], "candidates": len(candidates)}, ensure_ascii=False))


def elapsed_from_output(output: str) -> float | None:
    match = re.search(r"__elapsed_seconds__=(\d+(?:\.\d+)?)", output)
    return float(match.group(1)) if match else None


def make_why(item: dict) -> str:
    category = item.get("category") or "相关帖子"
    comments = item.get("comments") or []
    if category == "泡池后成功":
        return "可看泡池后拿到 OC/offer 的时间线和评论追问。"
    if category == "timeline/面经":
        return "可看完整投递、机考、面试、入池、offer 节奏。"
    if category == "交流群/引流":
        return "正文有交流群引流风险；主要价值在评论区的同批次状态反馈。"
    if comments:
        return "正文相关，评论区也有补充问题和作者回复。"
    return "标题和正文与主题相关，可作为候选参考。"


def render_markdown(result: dict) -> str:
    lines = [
        f"# 小红书快搜结果：{result['topic']}",
        "",
        f"关键词：{', '.join(result['queries'])}",
        "",
        "## 值得打开看的帖子",
        "",
    ]
    readable = [item for item in result["candidates"] if item.get("status") == "readable"]
    if not readable:
        lines.append("- 暂无成功深读的帖子。")
    for i, item in enumerate(readable, start=1):
        lines.extend([
            f"[{i}] [{item['title']}]({item['url']})",
            f"- 作者/时间：{item.get('author','')}｜{item.get('published','')}",
            f"- 类型：{item.get('category','相关帖子')}",
            f"- 为什么值得看：{item.get('why_open','')}",
            f"- 风险：{item.get('risk','low')}",
            f"- 正文要点：{(item.get('desc') or '')[:220].replace(chr(10), ' / ')}",
            f"- 互动：评论 {item.get('comment_count', 0)}，赞 {item.get('liked_count', 0)}，藏 {item.get('collected_count', 0)}",
        ])
        comments = item.get("comments") or []
        if comments:
            lines.append("- 评论信号：")
            for c in comments[:3]:
                lines.append(f"  - {c.get('content','')[:120].replace(chr(10), ' / ')}")
        lines.append("")

    lines.extend([
        "## 候选但未深读/不可读",
        "",
    ])
    for item in result["candidates"]:
        if item.get("status") == "readable":
            continue
        lines.append(f"- [{item.get('title')}]({item.get('url')})｜{item.get('published')}｜状态：{item.get('status')}")

    lines.extend([
        "",
        "## 耗时",
        "",
    ])
    for t in result.get("timings", []):
        lines.append(f"- {t['step']}：{t.get('elapsed')}s，{'成功' if t.get('ok') else '失败'}")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
