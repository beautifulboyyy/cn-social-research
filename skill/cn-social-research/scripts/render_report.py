import argparse
import json
from datetime import date
from pathlib import Path


def md_escape(value) -> str:
    return str(value or "").replace("\n", " ").strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a starter Markdown report from an evidence ledger.")
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--topic", default="")
    args = parser.parse_args()

    ledger_path = Path(args.ledger)
    data = json.loads(ledger_path.read_text(encoding="utf-8"))
    topic = args.topic or data.get("topic") or "待填写主题"
    evidence = data.get("evidence", [])
    queries = sorted({item.get("query", "") for item in evidence if item.get("query")})

    lines = [
        f"# 小红书找帖结果：{topic}",
        "",
        f"检索日期：{date.today().isoformat()}",
        "检索范围：小红书，用户登录会话",
        f"检索关键词：{', '.join(queries) if queries else '待填写'}",
        "",
        "## 值得你打开看的帖子",
        "",
    ]

    if evidence:
        for item in evidence:
            url = md_escape(item.get("url"))
            title = md_escape(item.get("title"))
            source = f"[{title}]({url})" if url else title
            lines.extend([
                f"[{item.get('id')}] {source}｜{md_escape(item.get('author'))}｜{md_escape(item.get('date'))}",
                f"为什么值得看：{md_escape(item.get('notes')) or '待填写'}",
                f"大概信息：{md_escape(item.get('claim'))}",
                f"评论信号：{md_escape(item.get('comment_signal'))}",
                f"风险：广告/引流风险 {item.get('ad_risk')}",
                "",
            ])
    else:
        lines.append("- 暂无证据。")

    lines += [
        "",
        "## 粗略分类",
        "",
        "- 进池/泡池状态反馈：待填写。",
        "- 等待时长/被捞信号：待填写。",
        "- HR/主管面/offer 节奏：待填写。",
        "- 情绪和不确定：待填写。",
        "",
        "## 分歧与不确定",
        "",
        "- 待填写。",
        "",
        "## 广告/引流风险",
        "",
    ]

    ad_items = [item for item in evidence if item.get("ad_risk") in {"medium", "high"}]
    if ad_items:
        for item in ad_items:
            lines.append(f"- [{item.get('id')}] {md_escape(item.get('title'))}: 广告风险 {item.get('ad_risk')}")
    else:
        lines.append("- 暂未记录明显广告/引流风险。")

    lines += [
        "",
        "## 下一步怎么自己细看",
        "",
        "- 优先打开高相关、近期、评论信息量大的帖子。",
        "- 对广告/引流风险高的帖子保持谨慎。",
        "- 如果还要继续搜，基于本轮高频词扩展下一轮关键词。",
        "",
        "## 全部候选索引",
        "",
    ]

    for item in evidence:
        url = md_escape(item.get("url"))
        title = md_escape(item.get("title"))
        source = f"[{title}]({url})" if url else title
        lines.extend([
            f"[{item.get('id')}] {md_escape(item.get('platform'))}｜{source}｜{md_escape(item.get('author'))}｜{md_escape(item.get('date'))}",
            f"证据：{md_escape(item.get('claim'))}",
            f"摘录/释义：{md_escape(item.get('excerpt'))}",
            f"评论信号：{md_escape(item.get('comment_signal'))}",
            f"评分：相关性 {item.get('relevance')}/5，新鲜度 {item.get('freshness')}/5，可信度 {item.get('credibility')}/5，广告风险 {item.get('ad_risk')}",
            "",
        ])

    lines += [
        "## 限制",
        "",
        "- 搜索结果受登录账号、推荐算法、检索日期和可见页面影响。",
        "- 未访问到的私密、删除、折叠、风控限制内容不纳入结论。",
        "- 小红书内容偏经验型，结论应优先看多源重复信号。",
    ]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
