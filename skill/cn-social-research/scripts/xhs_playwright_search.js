const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright-core");

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i += 1) {
    const key = argv[i];
    if (!key.startsWith("--")) continue;
    const value = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[++i] : "true";
    args[key.slice(2)] = value;
  }
  return args;
}

function nowMs() {
  return Number(process.hrtime.bigint()) / 1e6;
}

function searchUrl(keyword) {
  return `https://www.xiaohongshu.com/search_result?keyword=${encodeURIComponent(keyword)}&source=web_explore_feed`;
}

function noteUrl(id, token) {
  return `https://www.xiaohongshu.com/explore/${encodeURIComponent(id)}?xsec_token=${encodeURIComponent(token)}&xsec_source=pc_search`;
}

function countValue(value) {
  const text = String(value || "").trim();
  const match = text.match(/\d+(?:\.\d+)?/);
  if (!match) return 0;
  return Math.round(Number.parseFloat(match[0]) * (text.endsWith("万") ? 10000 : 1));
}

async function extractFeeds(page) {
  return page.evaluate(() => {
    const holder = window.__INITIAL_STATE__ && window.__INITIAL_STATE__.search && window.__INITIAL_STATE__.search.feeds;
    const feeds = holder && (holder.value !== undefined ? holder.value : holder._value);
    return Array.isArray(feeds) ? feeds : [];
  });
}

function simplify(feed, query, rank) {
  if (!feed || feed.modelType !== "note") return null;
  const card = feed.noteCard || {};
  const id = feed.id || "";
  const token = feed.xsecToken || "";
  const title = card.displayTitle || "";
  if (!id || !token || !title) return null;
  const user = card.user || {};
  const interact = card.interactInfo || {};
  const publishedTag = (card.cornerTagInfo || []).find((item) => item.type === "publish_time");
  return {
    id,
    xsec_token: token,
    url: noteUrl(id, token),
    title,
    author: user.nickname || user.nickName || "",
    published: publishedTag ? publishedTag.text || "" : "",
    liked_count: countValue(interact.likedCount),
    collected_count: countValue(interact.collectedCount),
    comment_count: countValue(interact.commentCount),
    query,
    rank,
  };
}

async function searchOne(page, query, perSearch) {
  const started = nowMs();
  await page.goto(searchUrl(query), { waitUntil: "domcontentloaded", timeout: 30000 });
  await page.waitForFunction(() => {
    const holder = window.__INITIAL_STATE__ && window.__INITIAL_STATE__.search && window.__INITIAL_STATE__.search.feeds;
    const feeds = holder && (holder.value !== undefined ? holder.value : holder._value);
    return Array.isArray(feeds) && feeds.length > 0;
  }, null, { timeout: 15000 });
  const feeds = await extractFeeds(page);
  const notes = [];
  for (let i = 0; i < feeds.length; i += 1) {
    const item = simplify(feeds[i], query, i + 1);
    if (item) notes.push(item);
    if (notes.length >= perSearch) break;
  }
  return {
    run: {
      query,
      elapsed_ms: Math.round(nowMs() - started),
      returned_feeds: feeds.length,
      note_feeds: feeds.filter((feed) => feed.modelType === "note").length,
      kept: notes.length,
    },
    notes,
  };
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args.topic || !args.out) {
    throw new Error("Usage: node scripts/xhs_playwright_search.js --topic <topic> --out <result.json> [--queries \"query 1|query 2\"] [--per-search 10]");
  }
  const endpoint = args.endpoint || "http://127.0.0.1:9222";
  const perSearch = Math.max(1, Number.parseInt(args["per-search"] || "10", 10));
  const queries = (args.queries ? args.queries.split("|") : [args.topic]).map((item) => item.trim()).filter(Boolean);
  const browser = await chromium.connectOverCDP(endpoint);
  const context = browser.contexts()[0];
  if (!context) throw new Error("No default browser context is available.");
  const initialPageCount = context.pages().length;
  const page = context.pages()[0] || (await context.newPage());
  const started = nowMs();
  const runs = [];
  const rawItems = [];
  for (const query of queries) {
    const result = await searchOne(page, query, perSearch);
    runs.push(result.run);
    rawItems.push(...result.notes);
  }
  const dedup = new Map();
  for (const item of rawItems) {
    if (!dedup.has(item.id)) dedup.set(item.id, { ...item, seen_in: [] });
    dedup.get(item.id).seen_in.push({ query: item.query, rank: item.rank });
  }
  const items = Array.from(dedup.values()).sort(
    (a, b) => b.seen_in.length - a.seen_in.length || b.comment_count - a.comment_count || b.liked_count - a.liked_count,
  );
  const output = {
    topic: args.topic,
    queries,
    per_search: perSearch,
    total_elapsed_ms: Math.round(nowMs() - started),
    initial_page_count: initialPageCount,
    final_page_count: context.pages().length,
    runs,
    raw_kept_count: rawItems.length,
    unique_count: items.length,
    duplicate_count: rawItems.length - items.length,
    items,
  };
  const outPath = path.resolve(args.out);
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, JSON.stringify(output, null, 2), "utf8");
  console.log(JSON.stringify({
    out: outPath,
    total_elapsed_ms: output.total_elapsed_ms,
    raw_kept_count: output.raw_kept_count,
    unique_count: output.unique_count,
    initial_page_count: output.initial_page_count,
    final_page_count: output.final_page_count,
  }));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
