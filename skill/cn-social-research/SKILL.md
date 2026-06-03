---
name: cn-social-research
description: Xiaohongshu-first background source-finding workflow for Chinese social media questions. Use when a user gives a short topic and wants Codex to search Xiaohongshu through a logged-in browser, collect and deduplicate candidate notes, inspect selected posts and comments, and return a source index with rough fact or viewpoint categories.
---

# Chinese Social Research

Use this skill to reduce the user's manual Xiaohongshu search burden. The primary deliverable is a useful, traceable note index. A polished essay is secondary.

Do read-only research. Do not like, save, comment, follow, publish, message, bypass captchas, or work around access controls. If Xiaohongshu asks for login, captcha, phone verification, or shows risk controls, stop and ask the user to handle it in the browser.

## Default Execution Path

Use a dedicated, logged-in Chrome profile with remote debugging enabled.

1. Use `scripts/xhs_playwright_search.js` to run one or more default-order searches on one reused page.
2. Review and deduplicate the search metadata before deciding which notes deserve deeper reading.
3. Use `scripts/xhs_playwright_read.js` with concurrency `2` to read selected notes in background pages.
4. Close each task page after reading.
5. Return a shortlist-first report with links and rough categories.

The vendored `vendor/XiaohongshuSkills` adapter remains available for launching Chrome, login/session support, and raw-CDP fallback. See `references/xhs-cdp-adapter.md` and `references/cdp-playwright-architecture.md`.

## Quick Start

Install the Node dependency once from the skill root:

```powershell
$env:npm_config_cache = ".npm-cache"
npm install
```

Search:

```powershell
node scripts/xhs_playwright_search.js `
  --topic "南京秣周东路附近租房" `
  --queries "秣周东路租房|秣周东路租房避雷" `
  --out "work\search-result.json" `
  --per-search 10
```

Read selected results:

```powershell
node scripts/xhs_playwright_read.js `
  --input "work\search-result.json" `
  --out "work\detail-result.json" `
  --mode comments `
  --limit 10 `
  --concurrency 2 `
  --comment-limit 20
```

## Workflow

### 1. Frame The Question

Turn the user's request into a small search brief:

- decision or question to answer
- location, year, role, stage, budget, or population when relevant
- time sensitivity
- likely ad, rumor, or outdated-information risk

Generate a few concrete user-language queries. Start with the user's wording, then add synonyms, negative terms, or lived-experience phrases only when needed.

### 2. Search Broadly, But Serially

Reuse one search page. Run default-order searches serially.

For each result, keep surface metadata:

- title
- author
- visible publication tag
- engagement counts
- source query and rank
- note ID, `xsec_token`, and openable URL

Do not automatically expand every query into 综合、热门、最新. One default search already returns many candidates, and repeated searches can be added quickly when coverage is weak.

### 3. Build A Candidate Pool

Deduplicate by note ID. Use metadata to make a rough priority judgment:

- directly relevant title
- repeated appearance across queries
- useful comment activity
- recency for time-sensitive topics
- strong experience, timeline, warning, or comparison signals
- promotional or private-message funnel risk

Treat this as triage, not truth assessment.

### 4. Read Selected Notes

Use one background page per note and concurrency `2`.

Modes:

- `light`: body, images, metadata, and the initial comment response sample
- `comments`: bounded parent-comment loading
- `comments-expand`: bounded comment loading plus limited reply expansion

Inspect:

- body text and image meaning
- author and visible dates
- comments, author replies, corrections, and disagreements
- first-hand versus second-hand claims
- ad or funnel signals

The reader passively captures structured comment responses produced by normal page behavior. Loaded comments are a sample, not a guaranteed complete set.

### 5. Classify Lightly

Group findings into:

- consensus
- fresh signal
- disputed
- anecdote
- ad-risk

Prefer calibrated language such as “这批帖子里常见的说法是” over universal claims.

### 6. Deliver A Source Index

Return:

1. useful notes with links
2. why each note is worth opening
3. rough fact or viewpoint categories
4. comment signals that change interpretation
5. disagreements, weak signals, and ad risk
6. exact search date and platform limitations

Mention logged-in personalization, recommendation bias, inaccessible deleted or private notes, and possible page-structure changes.

## Fallbacks

Use the following order:

1. Playwright connected to the logged-in dedicated Chrome session
2. vendored raw-CDP adapter for read-only fallback
3. Chrome, browser, or computer-use tools for visual inspection
4. assisted mode, where the user supplies screenshots, links, or copied text

Do not present generic web search results as Xiaohongshu research.

## References

- `references/cdp-playwright-architecture.md`
- `references/xhs-cdp-adapter.md`
- `references/xiaohongshu.md`
- `references/evidence-rubric.md`
- `references/report-template.md`
