---
name: cn-social-research
description: Xiaohongshu-first background browsing and source-finding workflow for Chinese social media questions. Use when a user gives a short topic and wants Codex to search Xiaohongshu through the user's logged-in browser, scan recent posts, inspect comments, compare candidates, shortlist useful notes, and return a source index with rough fact/viewpoint categories for the user to open and inspect later.
---

# Chinese Social Research

Use this skill to run a Xiaohongshu-first background browsing workflow. The main job is not polished summarization; it is to reduce the user's manual search burden by finding, comparing, and shortlisting useful Xiaohongshu notes the user can inspect later.

Do read-only research. Do not like, save, comment, follow, publish, message, scrape at high volume, bypass captchas, or work around access controls. If Xiaohongshu asks for login, captcha, phone verification, or shows risk controls, stop and ask the user to handle it in the browser.

## Output Priority

Prioritize outputs in this order:

1. A shortlist of useful notes with links, why each note is worth opening, and what question it helps answer.
2. A rough classification of facts/viewpoints found across the shortlist.
3. Comment-section signals that change interpretation.
4. A brief conclusion only after the source index is solid.

Do not over-invest in essay-like synthesis when the source list is thin. A useful shortlist beats a polished but weak report.

## Quick Start

1. Confirm browser control is actually available for the user's logged-in Xiaohongshu session. Prefer a read-only CDP Xiaohongshu adapter when available.
2. Confirm the user is logged in to Xiaohongshu in the browser you will use.
3. Clarify the research scope only when missing scope would change the result: city, year, population, exam stage, budget, or decision goal.
4. Create a work folder for this task and initialize an evidence ledger:
   `python <skill>/scripts/evidence_ledger.py init --out evidence.json`
5. Build 6-12 Xiaohongshu-oriented queries from the user question.
6. For each query, scan the result page first. Do not deep-read everything.
7. Add promising notes to the candidate pool with `evidence_ledger.py add-candidate`.
8. Iterate queries until the candidate pool is good enough or new searches repeat prior findings.
9. Deep-read the best candidates, including body text, images, comments, author context, and visible dates.
10. Record evidence items with `evidence_ledger.py add-evidence`.
11. Return a shortlist-first report. Use `python <skill>/scripts/render_report.py --ledger evidence.json --out report.md` only as a starter, then rewrite it around the note index.

## Preflight

Before searching, verify the execution path:

- If a Xiaohongshu-specific CDP adapter is available, use it first for read-only search and detail extraction. See `references/xhs-cdp-adapter.md`.
- If a Chrome, browser, computer-use, or Playwright tool can operate the user's logged-in session but no adapter is available, use it for manual-style browsing.
- If only generic web search is available, do not present those results as Xiaohongshu research. Generic web search often misses or mis-ranks Xiaohongshu notes and may substitute other platforms.
- If no logged-in browser control is available, switch to assisted mode: ask the user to open Xiaohongshu, search the proposed query list, and provide screenshots, copied note links, or note text. Continue using the evidence ledger and report workflow on those materials.
- If the platform blocks access with login, captcha, verification, or risk controls, stop and ask the user to handle it manually.

Execution preference:

1. `xhs_cdp_adapter`: Chrome DevTools Protocol against a logged-in Chrome session; best for search result JSON, detail JSON, comments, repeatability.
2. `browser_or_chrome_plugin`: visual/manual browser control; best for checking whether result quality feels right, cover images, layout changes, screenshots.
3. `computer_use`: broad desktop fallback; use only when the browser/adapter path cannot access the needed page.
4. `assisted_mode`: user supplies screenshots, copied links, or text; use when no tool can operate the logged-in session.

## Workflow

### 1. Frame The Question

Rewrite the user's request into a research brief:

- decision the user wants to make
- target population or scenario
- time sensitivity
- location if relevant
- likely risk of ads, outdated information, or one-person anecdotes

For Xiaohongshu, prefer concrete, user-language queries over formal terms. Include synonyms, negative terms, and lived-experience phrases.

Examples:

- "国考申论资料" -> "国考 申论 资料", "26国考 申论 避雷", "申论 资料 别买", "国考 小白 申论", "粉笔 申论 真实评价"
- "杭州租房避坑" -> "杭州 租房 避坑", "杭州 整租 坑", "杭州 中介 避雷", "杭州 租房 通勤", "杭州 租房 真实体验"

### 2. Shallow Scan Search Results

After each search, scan the visible results before opening many notes. Capture only surface signals:

- title
- cover image gist
- author if visible
- visible engagement counts
- visible time if shown
- why it may be useful
- source query

Classify each visible result as:

- `high`: likely useful and worth deep-reading
- `medium`: possibly useful but not first priority
- `low`: weakly related, repetitive, promotional, or unclear

Add `high` and selected `medium` notes to the candidate pool. Keep candidate reasons short and specific.

### 3. Iterate Queries

Adjust the next queries based on what the first searches reveal:

- If results are too promotional, add "避雷", "真实评价", "别买", "踩坑", "后悔".
- If results are too broad, add city, year, role, school, stage, product model, or budget.
- If results are too fragmented, add "清单", "流程", "时间线", "复盘", "攻略".
- If a recurring product, institution, document, or method appears, search that exact term plus "评价" or "避雷".
- If results repeat, stop expanding that branch.

Stop scanning when one of these is true:

- 8-15 plausible candidates exist for a normal source-finding task.
- New queries mostly repeat known notes or claims.
- The main subtopics in the research brief have at least one candidate each.
- The platform shows login, captcha, verification, or risk-control friction.

### 4. Inspect Candidates

Open candidates in priority order. For each note, inspect:

- title, author, publication/edit time, URL
- body text
- image text or image meaning when relevant
- comments, especially high-like comments, author replies, and recent corrections
- ad or funnel signals: course sales, private message bait, group invite, coupon, "资料包", affiliate links
- whether the note gives first-hand experience, second-hand summary, or generic advice

Inspect enough to decide whether the note belongs in the user's shortlist. Do not need to extract every claim.

For each selected note, record:

- why the user may want to open it
- what kind of source it is: first-hand experience, question/status update, comment-heavy discussion, advice, rumor, ad/funnel, or weak/repetitive
- what rough fact or viewpoint it contributes
- whether comments support, correct, or contradict the post
- whether it is recent enough for the user's question

### 5. Optional Deeper Reading

Deep-read only the strongest or most ambiguous candidates. This is useful when:

- several notes disagree
- comments are more informative than the post body
- the title looks useful but may be an ad or rumor
- the user explicitly asks for a stronger summary

Record evidence as claims only when those claims affect the final shortlist or rough classification.

### 6. Classify Lightly

Do not treat one popular post as truth. Group findings into:

- consensus: repeated across independent notes/comments
- fresh signal: recent and plausible but not yet widely repeated
- disputed: conflicting claims or different contexts
- anecdote: useful story but weak generalizability
- ad-risk: likely promotional, engagement bait, or funnel content

State uncertainty plainly. Prefer "这批帖子里常见的说法是..." over universal claims.

## Sources And Evidence

Use `references/evidence-rubric.md` for scoring and `references/report-template.md` for the final report shape. Use `references/xiaohongshu.md` for platform-specific cues and pitfalls. Use `references/xhs-cdp-adapter.md` when an installed adapter resembles `white0dew/XiaohongshuSkills`.

Every important final claim should point to at least one source index such as `[1]`, and important recommendations should ideally use multiple independent sources.

Minimum source fields:

- platform
- query
- title
- author when visible
- date when visible
- URL or stable browser-accessible source reference
- excerpt or paraphrased evidence
- source index
- screenshot path when useful or when URL stability is weak

## Tooling

Use the browser/computer-use tools available in the current Codex environment for interactive Xiaohongshu browsing. Use scripts only for bookkeeping and report rendering.

Do not assume a public Xiaohongshu API exists. If an existing Xiaohongshu automation skill or tool is installed, use only its read-only operations: login check, search, feed detail, comments, screenshots. Ignore publishing, liking, favoriting, following, or commenting operations.

## Deliverable

Return a concise Chinese source-finding report with:

- shortlist first
- why each selected post is worth opening
- rough fact/viewpoint categories
- disagreements and weak signals
- ad/funnel risk notes
- source index with links and screenshots where available

Mention platform limitations: logged-in personalization, visible-result bias, recommendation algorithm bias, inaccessible deleted/private notes, and the exact search date.
