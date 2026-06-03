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

function detailUrl(item) {
  return `https://www.xiaohongshu.com/explore/${encodeURIComponent(item.id)}?xsec_token=${encodeURIComponent(item.xsec_token)}&xsec_source=pc_search`;
}

function nowMs() {
  return Number(process.hrtime.bigint()) / 1e6;
}

async function waitForDetail(page, feedId) {
  await page.waitForFunction((id) => {
    const map = window.__INITIAL_STATE__ && window.__INITIAL_STATE__.note && window.__INITIAL_STATE__.note.noteDetailMap;
    return !!(map && (map[id] || Object.keys(map).length === 1));
  }, feedId, { timeout: 15000 });
}

async function extractDetail(page, feedId) {
  return page.evaluate((id) => {
    const map = window.__INITIAL_STATE__ && window.__INITIAL_STATE__.note && window.__INITIAL_STATE__.note.noteDetailMap;
    if (!map) return null;
    return map[id] || (Object.keys(map).length === 1 ? map[Object.keys(map)[0]] : null);
  }, feedId);
}

async function commentState(page) {
  return page.evaluate(() => {
    const visible = (node) =>
      node instanceof HTMLElement &&
      node.offsetParent !== null &&
      node.getBoundingClientRect().width > 6 &&
      node.getBoundingClientRect().height > 6;
    const parents = Array.from(document.querySelectorAll(".parent-comment, [class*='parent-comment']")).filter(visible);
    const end = Array.from(document.querySelectorAll(".end-container, [class*='end-container']")).some(
      (node) => visible(node) && /THE\s*END/i.test(node.textContent || ""),
    );
    return { parents: parents.length, end };
  });
}

async function scrollComments(page, delta) {
  await page.evaluate((amount) => {
    const root = document.querySelector(".comments-container");
    if (root instanceof HTMLElement) root.scrollIntoView({ behavior: "instant", block: "start" });
    const parents = document.querySelectorAll(".parent-comment, [class*='parent-comment']");
    const last = parents[parents.length - 1];
    if (last instanceof HTMLElement) last.scrollIntoView({ behavior: "instant", block: "center" });
    const target =
      document.querySelector(".note-scroller") ||
      document.querySelector(".interaction-container") ||
      root ||
      document.documentElement;
    target.dispatchEvent(new WheelEvent("wheel", { deltaY: amount, bubbles: true, cancelable: true }));
    window.scrollBy(0, amount);
  }, delta);
}

async function expandReplies(page, replyLimit = 5, maxClicks = 6) {
  return page.evaluate(({ replyLimit, maxClicks }) => {
    const visible = (node) =>
      node instanceof HTMLElement &&
      node.offsetParent !== null &&
      node.getBoundingClientRect().width > 6 &&
      node.getBoundingClientRect().height > 6;
    const root = document.querySelector(".comments-container") || document.body;
    const nodes = root.querySelectorAll(".show-more, [class*='show-more'], button, [role='button'], span, div, a");
    const seen = new Set();
    let clicked = 0;
    let skipped = 0;
    for (const node of nodes) {
      if (clicked >= maxClicks) break;
      if (!visible(node)) continue;
      const text = (node.textContent || "").replace(/\s+/g, " ").trim();
      if (!text.includes("回复") || !(text.includes("展开") || text.includes("更多") || text.includes("查看"))) continue;
      const match = text.match(/展开\s*(\d+)\s*条回复/);
      if (match && Number.parseInt(match[1], 10) > replyLimit) {
        skipped += 1;
        continue;
      }
      const rect = node.getBoundingClientRect();
      const key = `${Math.round(rect.x)}:${Math.round(rect.y)}:${text}`;
      if (seen.has(key)) continue;
      seen.add(key);
      node.click();
      clicked += 1;
    }
    return { clicked, skipped };
  }, { replyLimit, maxClicks });
}

async function loadComments(page, target, expand) {
  let attempts = 0;
  let stagnant = 0;
  let lastParents = 0;
  let clicked = 0;
  let skipped = 0;
  while (attempts < Math.max(10, target * 2)) {
    attempts += 1;
    const state = await commentState(page);
    if (state.end || state.parents >= target) break;
    if (expand && attempts % 2 === 1) {
      const result = await expandReplies(page);
      clicked += result.clicked;
      skipped += result.skipped;
      if (result.clicked) await page.waitForTimeout(500);
    }
    await scrollComments(page, stagnant >= 3 ? 1700 : 900);
    await page.waitForTimeout(350);
    const after = await commentState(page);
    if (after.parents > lastParents) {
      lastParents = after.parents;
      stagnant = 0;
    } else {
      stagnant += 1;
      if (stagnant >= 6) break;
    }
  }
  return { attempts, clicked, skipped, ...(await commentState(page)) };
}

function collectComments(payloads) {
  const parents = new Map();
  for (const payload of payloads) {
    const comments = payload && payload.data && Array.isArray(payload.data.comments) ? payload.data.comments : [];
    for (const comment of comments) {
      if (comment && comment.id) parents.set(comment.id, comment);
    }
  }
  return Array.from(parents.values());
}

async function readOne(context, item, options) {
  const page = await context.newPage();
  const started = nowMs();
  const responsePromises = [];
  page.on("response", (response) => {
    if (/\/api\/sns\/web\/v2\/comment\/(page|sub\/page)/.test(response.url())) {
      responsePromises.push(response.json().catch(() => null));
    }
  });
  try {
    await page.goto(detailUrl(item), { waitUntil: "domcontentloaded", timeout: 30000 });
    await waitForDetail(page, item.id);
    let commentLoading = null;
    if (options.mode === "light") {
      await page.waitForTimeout(1200);
    } else {
      commentLoading = await loadComments(page, options.commentLimit, options.mode === "comments-expand");
      await page.waitForTimeout(300);
    }
    const detail = await extractDetail(page, item.id);
    const payloads = (await Promise.all(responsePromises)).filter(Boolean);
    const comments = collectComments(payloads);
    const note = (detail && detail.note) || {};
    return {
      id: item.id,
      url: item.url || detailUrl(item),
      status: note.noteId === item.id ? "readable" : "id_mismatch",
      elapsed_ms: Math.round(nowMs() - started),
      returned_id: note.noteId || "",
      title: note.title || item.title || "",
      desc: note.desc || "",
      note,
      comments,
      comment_loading: commentLoading,
      comment_response_count: payloads.length,
    };
  } catch (error) {
    return {
      id: item.id,
      url: item.url || detailUrl(item),
      status: "failed",
      elapsed_ms: Math.round(nowMs() - started),
      error: String(error && error.message ? error.message : error),
    };
  } finally {
    await page.close().catch(() => {});
  }
}

async function runQueue(context, items, options) {
  const results = new Array(items.length);
  let cursor = 0;
  async function worker() {
    while (true) {
      const index = cursor;
      cursor += 1;
      if (index >= items.length) return;
      results[index] = await readOne(context, items[index], options);
    }
  }
  await Promise.all(Array.from({ length: options.concurrency }, () => worker()));
  return results;
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args.input || !args.out) {
    throw new Error("Usage: node scripts/xhs_playwright_read.js --input broad-collect-result.json --out detail-result.json [--mode light|comments|comments-expand] [--limit 10] [--concurrency 2]");
  }
  const options = {
    endpoint: args.endpoint || "http://127.0.0.1:9222",
    mode: args.mode || "light",
    limit: Number.parseInt(args.limit || "10", 10),
    concurrency: Math.max(1, Number.parseInt(args.concurrency || "2", 10)),
    commentLimit: Math.max(1, Number.parseInt(args["comment-limit"] || "20", 10)),
  };
  const input = JSON.parse(fs.readFileSync(path.resolve(args.input), "utf8").replace(/^\uFEFF/, ""));
  const items = (input.items || input.candidates || []).filter((item) => item.id && item.xsec_token).slice(0, options.limit);
  const browser = await chromium.connectOverCDP(options.endpoint);
  const context = browser.contexts()[0];
  if (!context) throw new Error("No default browser context is available.");
  const initialPageCount = context.pages().length;
  const started = nowMs();
  const results = await runQueue(context, items, options);
  const output = {
    source: path.resolve(args.input),
    generated_at: new Date().toISOString(),
    mode: options.mode,
    concurrency: options.concurrency,
    comment_limit: options.commentLimit,
    total_elapsed_ms: Math.round(nowMs() - started),
    initial_page_count: initialPageCount,
    final_page_count: context.pages().length,
    requested_count: items.length,
    readable_count: results.filter((item) => item.status === "readable").length,
    results,
  };
  const outPath = path.resolve(args.out);
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, JSON.stringify(output, null, 2), "utf8");
  console.log(JSON.stringify({
    out: outPath,
    total_elapsed_ms: output.total_elapsed_ms,
    requested_count: output.requested_count,
    readable_count: output.readable_count,
    initial_page_count: output.initial_page_count,
    final_page_count: output.final_page_count,
  }));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
