# Xiaohongshu CDP Adapter

Use this reference when a local Xiaohongshu automation adapter similar to `white0dew/XiaohongshuSkills` is available.

This skill vendors a copy at `vendor/XiaohongshuSkills`. Prefer that path unless the user explicitly wants to test a different adapter checkout.

## Why Prefer This Backend

A CDP adapter connects to Chrome through Chrome DevTools Protocol and uses the user's logged-in Xiaohongshu web session. It is more structured than generic visual browsing because it can extract page state such as search results and note details from `window.__INITIAL_STATE__`.

Prefer it for:

- login checks
- keyword search
- filter application
- extracting visible search result collections
- opening note details by `feed_id` and `xsec_token`
- loading comments in a bounded way

Do not use write or interaction commands for research: publishing, commenting, replying, liking, unliking, collecting, uncollecting, following, or messaging.

## Expected Commands

Common read-only commands:

```powershell
python scripts/chrome_launcher.py
python scripts/cdp_publish.py check-login
python scripts/cdp_publish.py --reuse-existing-tab search-feeds --keyword "华为 暑期实习 泡池子" --skip-recommendations
python scripts/cdp_publish.py --close-created-tab get-feed-detail --feed-id <id> --xsec-token <token> --xsec-source pc_search
python scripts/cdp_publish.py --close-created-tab get-feed-detail --feed-id <id> --xsec-token <token> --xsec-source pc_search --load-all-comments --limit 20 --click-more-replies --reply-limit 5
```

Keep global parameters before the subcommand, and subcommand parameters after it.

## How To Use For Progressive Research

1. Run `check-login`.
2. Run `search-feeds` for one query.
3. Save raw output for reproducibility.
4. Create candidates from the first 10-20 returned feeds, not from every result.
5. Use result fields such as title, id, xsecToken, author/user information, engagement counts, cover/image information, and note type when present.
6. Run another query only after judging whether the first result set is useful.
7. Deep-read selected candidates with `get-feed-detail`.
8. Use bounded comment loading first: 20 top/recent comments is usually enough for a first pass.

## Read Concurrency

The vendored adapter keeps the original global lock for write and interaction commands, but read-only commands do not use that publish lock.

Use concurrency selectively:

- Keep searches serial. In a two-query test, serial search took about 16.7 seconds while two concurrent searches took about 34.2 seconds, with both modes returning 22 feeds per query.
- Use the default Xiaohongshu result page during broad-search testing unless the user explicitly requests sort or type filters. In one comparison, default search took about 6.7 seconds while `综合 + 图文` filtering took about 9.2 seconds, with both modes returning 22 feeds and 20 note entries.
- Allow at most two concurrent lightweight `get-feed-detail` calls, each using its own tab and `--close-created-tab`. In a two-note test, total time fell from about 12.9 seconds to 7.4 seconds with matching note IDs, titles, body lengths, image counts, and parent-comment counts.
- Keep comment-enhanced reads serial when using the original raw-CDP multi-process command. In a two-note test, serial comment loading took about 16.0 seconds while concurrent loading took about 98.8 seconds, and one note loaded only 10 parent comments instead of 28.
- Prefer `scripts/xhs_playwright_read.js` for bounded parallel detail and comment reads. Its long-lived Playwright connection and state-driven page tasks have validated concurrency 2 without the raw-CDP regression.
- Do not use `--reuse-existing-tab` for concurrent tasks. Two tasks must never navigate or scroll the same tab.
- Validate that the returned `note.noteId` matches the requested `feed_id` before accepting a concurrent result.

CDP can operate background tabs. Each page target has its own WebSocket, so a task does not need to control the visually topmost tab. A test kept a non-Xiaohongshu page in the foreground while two background note tabs returned correct details. The dedicated Chrome launcher also disables common background timer and renderer throttling. Use one task per page, then close only the page created by that task.

## Playwright Reader

Install the optional Node dependency once from the skill root:

```powershell
$env:npm_config_cache = ".npm-cache"
npm install
```

Read candidates produced by `xhs_playwright_search.js`:

```powershell
node scripts/xhs_playwright_read.js `
  --input <search-result.json> `
  --out <detail-result.json> `
  --mode comments `
  --limit 10 `
  --concurrency 2 `
  --comment-limit 20
```

Modes:

- `light`: body, images, metadata, and the initial comment response sample.
- `comments`: scroll until a bounded parent-comment target is reached.
- `comments-expand`: also expand bounded reply groups.

The reader uses one background page per task, validates returned note IDs, passively collects comment response JSON generated by normal page behavior, and closes every task page.

Run serial default searches on one reused Playwright page:

```powershell
node scripts/xhs_playwright_search.js `
  --topic "南京秣周东路附近租房" `
  --queries "秣周东路租房|秣周东路租房避雷" `
  --out <search-result.json> `
  --per-search 10
```

The search output can be passed directly to `xhs_playwright_read.js`.

These measurements are implementation observations, not proof of Xiaohongshu rate limits. Background-tab throttling, browser resource contention, and page-state timing may all contribute. Stop concurrent testing if login, captcha, verification, or risk-control friction appears.

## Quality Checks

After the first query, judge result quality before continuing:

- Are results actually about the user's question?
- Are they recent enough for the topic?
- Are they mostly ads, referral posts, or generic job-search content?
- Are there enough comments to detect shared experience?
- Do recommended keywords suggest better follow-up queries?

If the first query is weak, iterate before deep-reading.

## Known Gaps

- `search-feeds` returns the page-extracted collection and may not expose a strict limit parameter.
- Recommendation keyword capture can fail with CDP response-body errors. Treat recommended keywords as optional; a recommendation failure should not block the main keyword search.
- In fast-search mode, navigate directly to the keyword search URL. Opening a blank `/search_result` page first can leave the visible search box as `undefined`.
- Search output quality depends on Xiaohongshu's logged-in personalization and current page implementation.
- Search result entries can be visible while their detail pages later return "当前笔记暂时无法浏览"; keep backup candidates.
- For notes selected from search results, use `xsec_source=pc_search` and URL-encode `xsec_token`. Using `pc_feed` can produce inaccessible/404-like detail pages.
- A detail command can technically succeed while returning an empty `note` object; verify that title/body fields exist before treating it as readable.
- Loading comments can be slow on some notes. Start with bounded comment loading and avoid deep-loading every candidate.
- `window.__INITIAL_STATE__` fields can change after Xiaohongshu updates the site.
- Cover images and image text may still need visual/OCR inspection outside the adapter.
- Video content is not reliably understood unless title, caption, OCR, subtitles, or comments contain the signal.
