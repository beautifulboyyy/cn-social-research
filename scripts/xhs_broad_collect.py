import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote


SORT_MAP = {
    "综合": "综合",
    "热门": "最多点赞",
    "最新": "最新",
}


def run_cmd(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str, float]:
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
    return proc.returncode, proc.stdout + proc.stderr, time.time() - started


def parse_marker_json(output: str, marker: str) -> dict:
    if marker not in output:
        return {}
    raw = output.split(marker, 1)[1].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def parse_count(value) -> int:
    if value is None:
        return 0
    text = str(value).strip()
    multiplier = 1
    if text.endswith("万"):
        multiplier = 10000
        text = text[:-1]
    match = re.search(r"\d+(?:\.\d+)?", text)
    return int(float(match.group(0)) * multiplier) if match else 0


def note_url(feed_id: str, xsec_token: str) -> str:
    return (
        f"https://www.xiaohongshu.com/explore/{quote(feed_id, safe='')}"
        f"?xsec_token={quote(xsec_token, safe='')}&xsec_source=pc_search"
    )


def simplify_feed(feed: dict, query: str, sort_label: str, rank: int) -> dict | None:
    if feed.get("modelType") != "note":
        return None
    card = feed.get("noteCard") or {}
    title = card.get("displayTitle") or ""
    feed_id = feed.get("id") or ""
    xsec_token = feed.get("xsecToken") or ""
    if not title or not feed_id or not xsec_token:
        return None
    user = card.get("user") or {}
    interact = card.get("interactInfo") or {}
    published = ""
    for item in card.get("cornerTagInfo") or []:
        if item.get("type") == "publish_time":
            published = item.get("text") or ""
            break
    return {
        "id": feed_id,
        "xsec_token": xsec_token,
        "url": note_url(feed_id, xsec_token),
        "title": title,
        "author": user.get("nickname") or user.get("nickName") or "",
        "published": published,
        "liked_count": parse_count(interact.get("likedCount")),
        "collected_count": parse_count(interact.get("collectedCount")),
        "comment_count": parse_count(interact.get("commentCount")),
        "query": query,
        "sort": sort_label,
        "rank": rank,
    }


def classify_item(item: dict, topic: str) -> str:
    title = item["title"]
    topic_text = f"{topic} {title}"

    if any(x in title for x in ("避雷", "黑中介", "骗子", "踩雷", "注意", "受够", "垄断", "坑", "别租", "失败", "凉经", "避坑")):
        return "避坑/风险"
    if any(x in title for x in ("求租", "找房", "想租", "求助", "求问", "蹲")):
        return "求助/需求交流"
    if any(x in title for x in ("转租", "急转", "直租", "出租", "合租", "整租", "已租", "个人房源", "房东")):
        return "房源/交易线索"
    if any(x in title for x in ("timeline", "面经", "开奖", "OC", "offer", "入池", "泡出来", "已offer", "已OC")):
        return "时间线/结果反馈"
    if any(x in title for x in ("攻略", "经验", "新手", "毕业生", "总结", "保姆级", "流程", "清单")):
        return "经验/攻略"
    if any(x in title for x in ("测评", "值得买吗", "推荐", "对比", "真实评价", "使用感受")):
        return "评价/测评"
    if any(x in title for x in ("地铁", "通勤", "附近", "周边", "路线", "位置")) or any(x in topic_text for x in ("租房", "附近")):
        return "区域/通勤参考"
    if any(x in title for x in ("进群", "进裙", "私信", "拉群", "群已满")):
        return "交流群/引流"
    return "其他相关"


def priority_item(item: dict, topic: str) -> tuple[str, int]:
    title = item["title"]
    score = 0
    seen = len(item.get("seen_in", []))
    score += min(seen, 5) * 7
    score += min(item["comment_count"], 100) // 7
    score += min(item["liked_count"], 120) // 24
    if any(x in item.get("published", "") for x in ("分钟前", "小时前", "昨天", "天前")):
        score += 8

    topic_terms = [t for t in re.split(r"\s+", topic) if len(t) >= 2]
    score += sum(4 for t in topic_terms if t in title)

    if any(x in title for x in ("避雷", "黑中介", "骗子", "踩雷", "注意", "垄断", "坑", "泡出来", "已OC", "offer", "开奖")):
        score += 8
    if any(x in title for x in ("求租", "转租", "直租", "出租", "整租", "timeline", "面经")):
        score += 4
    if any(x in title for x in ("进群", "进裙", "私信", "拉群")):
        score -= 4

    if score >= 36:
        return "P1", score
    if score >= 23:
        return "P2", score
    return "P3", score


def main() -> None:
    parser = argparse.ArgumentParser(description="Broad Xiaohongshu search collection.")
    parser.add_argument(
        "--adapter-root",
        default="",
        help="Path to XiaohongshuSkills root. Defaults to this skill's vendored adapter.",
    )
    parser.add_argument("--topic", required=True)
    parser.add_argument("--queries", nargs="*", default=[])
    parser.add_argument("--out", required=True)
    parser.add_argument("--per-search", type=int, default=10)
    parser.add_argument("--sorts", nargs="*", default=["综合", "热门", "最新"])
    args = parser.parse_args()

    adapter = Path(args.adapter_root) if args.adapter_root else Path(__file__).resolve().parents[1] / "vendor" / "XiaohongshuSkills"
    if not (adapter / "scripts" / "cdp_publish.py").exists():
        raise SystemExit(f"Adapter not found: {adapter}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    queries = args.queries or [args.topic]
    sorts = [(label, SORT_MAP.get(label, label)) for label in args.sorts]
    started = time.time()
    raw_items: list[dict] = []
    runs: list[dict] = []

    for query in queries:
        for sort_label, sort_value in sorts:
            cmd = [
                sys.executable,
                "scripts/cdp_publish.py",
                "--reuse-existing-tab",
                "search-feeds",
                "--keyword",
                query,
                "--sort-by",
                sort_value,
                "--note-type",
                "图文",
                "--skip-recommendations",
            ]
            code, output, elapsed = run_cmd(cmd, adapter, timeout=90)
            safe = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff_-]+", "_", f"{query}_{sort_label}")[:80]
            (out / f"search-{safe}.txt").write_text(output, encoding="utf-8")
            data = parse_marker_json(output, "SEARCH_FEEDS_RESULT:") if code == 0 else {}
            feeds = data.get("feeds") or []
            note_count = 0
            for rank, feed in enumerate(feeds, start=1):
                item = simplify_feed(feed, query, sort_label, rank)
                if item:
                    note_count += 1
                    if note_count <= args.per_search:
                        raw_items.append(item)
            runs.append({
                "query": query,
                "sort": sort_label,
                "ok": code == 0,
                "elapsed_seconds": round(elapsed, 2),
                "returned_feeds": len(feeds),
                "note_feeds": note_count,
                "kept": min(note_count, args.per_search),
            })

    dedup: dict[str, dict] = {}
    for item in raw_items:
        if item["id"] not in dedup:
            dedup[item["id"]] = {**item, "seen_in": []}
        dedup[item["id"]]["seen_in"].append({
            "query": item["query"],
            "sort": item["sort"],
            "rank": item["rank"],
        })
    unique_items = sorted(
        dedup.values(),
        key=lambda x: (len(x["seen_in"]), x["comment_count"], x["liked_count"]),
        reverse=True,
    )
    for item in unique_items:
        item["category"] = classify_item(item, args.topic)
        priority, score = priority_item(item, args.topic)
        item["priority"] = priority
        item["priority_score"] = score

    result = {
        "topic": args.topic,
        "queries": queries,
        "sorts": args.sorts,
        "per_search": args.per_search,
        "total_elapsed_seconds": round(time.time() - started, 2),
        "runs": runs,
        "raw_kept_count": len(raw_items),
        "unique_count": len(unique_items),
        "duplicate_count": len(raw_items) - len(unique_items),
        "items": unique_items,
    }
    (out / "broad-collect-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    (out / "broad-collect-report.md").write_text(render_markdown(result), encoding="utf-8-sig")
    print(json.dumps({
        "out": str(out),
        "total_elapsed_seconds": result["total_elapsed_seconds"],
        "raw_kept_count": result["raw_kept_count"],
        "unique_count": result["unique_count"],
    }, ensure_ascii=False))


def render_markdown(result: dict) -> str:
    categories: dict[str, list[dict]] = {}
    for item in result["items"]:
        categories.setdefault(item.get("category", "其他相关"), []).append(item)

    lines = [
        f"# 小红书广覆盖采集：{result['topic']}",
        "",
        "## 指标",
        "",
        f"- 总时间：{result['total_elapsed_seconds']} 秒",
        f"- 检索词：{len(result['queries'])} 个",
        f"- 排序：{', '.join(result['sorts'])}",
        f"- 每组保留：{result['per_search']} 条",
        f"- 原始保留：{result['raw_kept_count']} 条",
        f"- 去重后：{result['unique_count']} 条",
        f"- 重复：{result['duplicate_count']} 条",
        "",
        "## 分类概览",
        "",
    ]
    for category, items in sorted(categories.items(), key=lambda kv: (sum(1 for x in kv[1] if x.get("priority") == "P1"), len(kv[1])), reverse=True):
        p1 = sum(1 for x in items if x.get("priority") == "P1")
        p2 = sum(1 for x in items if x.get("priority") == "P2")
        lines.append(f"- {category}：{len(items)} 条，P1 {p1}，P2 {p2}")

    lines.extend([
        "",
        "## 优先打开",
        "",
    ])
    priority_items = [item for item in result["items"] if item.get("priority") in ("P1", "P2")]
    for i, item in enumerate(sorted(priority_items, key=lambda x: (x.get("priority") == "P1", x.get("priority_score", 0), len(x["seen_in"]), x["comment_count"]), reverse=True)[:25], start=1):
        seen = "；".join(f"{s['query']}/{s['sort']}/#{s['rank']}" for s in item["seen_in"][:4])
        lines.extend([
            f"[{i}] {item.get('priority')} [{item['title']}]({item['url']})",
            f"- 分类：{item.get('category')}｜分数：{item.get('priority_score')}｜作者/时间：{item['author']}｜{item['published']}",
            f"- 互动：评 {item['comment_count']}，赞 {item['liked_count']}，藏 {item['collected_count']}｜出现 {len(item['seen_in'])} 次：{seen}",
            "",
        ])

    lines.extend([
        "## 每次检索",
        "",
    ])
    for run in result["runs"]:
        lines.append(
            f"- {run['query']}｜{run['sort']}：{run['elapsed_seconds']}s，"
            f"返回 {run['returned_feeds']}，笔记 {run['note_feeds']}，保留 {run['kept']}，"
            f"{'成功' if run['ok'] else '失败'}"
        )
    lines.extend(["", "## 去重后帖子索引", ""])
    for i, item in enumerate(result["items"], start=1):
        seen = "；".join(f"{s['query']}/{s['sort']}/#{s['rank']}" for s in item["seen_in"][:4])
        lines.extend([
            f"[{i}] [{item['title']}]({item['url']})",
            f"- 分类/优先级：{item.get('category')}｜{item.get('priority')} {item.get('priority_score')}",
            f"- 作者/时间：{item['author']}｜{item['published']}",
            f"- 互动：评 {item['comment_count']}，赞 {item['liked_count']}，藏 {item['collected_count']}",
            f"- 出现：{len(item['seen_in'])} 次｜{seen}",
            "",
        ])
    return "\n".join(lines)


if __name__ == "__main__":
    main()
