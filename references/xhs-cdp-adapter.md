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
python scripts/cdp_publish.py --reuse-existing-tab search-feeds --keyword "华为 暑期实习 泡池子" --sort-by 最新 --note-type 图文
python scripts/cdp_publish.py get-feed-detail --feed-id <id> --xsec-token <token> --xsec-source pc_search --load-all-comments --limit 20 --click-more-replies --reply-limit 5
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
