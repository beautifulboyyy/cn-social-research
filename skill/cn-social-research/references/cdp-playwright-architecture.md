# CDP And Playwright Architecture

Use this reference when improving browser control, page concurrency, or Xiaohongshu read performance.

## Official Findings

Chrome DevTools Protocol (CDP) is the browser's low-level instrumentation protocol. It exposes domains such as Target, Runtime, Network, Page, DOM, Storage, Performance, and Tracing.

Useful official references:

- Chrome DevTools Protocol overview: https://chromedevtools.github.io/devtools-protocol/
- CDP Target domain: https://chromedevtools.github.io/devtools-protocol/tot/Target/
- Chrome remote debugging security changes: https://developer.chrome.com/blog/remote-debugging-port
- Playwright pages: https://playwright.dev/docs/pages
- Playwright `connectOverCDP`: https://playwright.dev/docs/api/class-browsertype#browser-type-connect-over-cdp
- Playwright CDPSession: https://playwright.dev/docs/api/class-cdpsession
- Playwright auto-waiting: https://playwright.dev/docs/actionability
- Playwright network events: https://playwright.dev/docs/network

Important implications:

- CDP can discover, create, attach to, activate, and close independent page targets.
- A background page can be controlled without bringing it to the foreground.
- CDP tip-of-tree changes frequently and does not guarantee backward compatibility.
- Chrome 136 and later require remote debugging to use a non-default `--user-data-dir`. The current dedicated Xiaohongshu profile follows this recommendation.
- Playwright can attach to an existing Chromium browser with `connectOverCDP()` and access its default browser context.
- Playwright documents `connectOverCDP()` as lower fidelity than its native Playwright protocol connection.
- Playwright can still open a raw CDP session for a page when protocol-level access is needed.

## Recommended Hybrid Model

Do not choose between raw CDP and Playwright as if they were mutually exclusive.

Use Playwright as the page-task orchestration layer:

- maintain one long-lived connection instead of starting a new process for every command
- create and close pages
- treat each lightweight detail task as one page
- use page lifecycle events, timeouts, and cleanup
- use locators and auto-waiting for visual interactions such as filters and expanding comments
- use network response waiting when the relevant response can be identified reliably

Use raw CDP through Playwright `CDPSession` for Xiaohongshu-specific extraction:

- evaluate `window.__INITIAL_STATE__`
- inspect page targets and target IDs
- passively observe Network events
- retrieve protocol-only data when Playwright's page API is insufficient
- collect diagnostics with Performance or Tracing when a task becomes unexpectedly slow

## Task Lanes

### Search Lane

- Reuse one fixed search page.
- Run searches serially.
- Start with Xiaohongshu's default result order.
- Extract metadata from page state.
- Only apply filters when the default result set is weak or the user requests them.
- Prefer `scripts/xhs_playwright_search.js` when the Playwright dependency is installed.

### Lightweight Detail Lane

- Use a queue with maximum concurrency 2.
- Create one background page per note.
- Read body, images, interaction metadata, and the automatically available comment sample.
- Validate returned `noteId` against the requested `feed_id`.
- Close the page in a `finally` block.

### Comment Lane

- Use Playwright page-task concurrency 2 for bounded comment samples. A state-driven Playwright test loaded matching comment counts faster in parallel, unlike the original multi-process raw-CDP implementation.
- Use one page per note.
- Prefer Playwright locators and explicit state checks for scrolling and expanding replies.
- Passively collect the structured JSON responses produced by normal page behavior from `/api/sns/web/v2/comment/page` and `/api/sns/web/v2/comment/sub/page`.
- Treat loaded comments as a sample, not a guaranteed complete set.
- Stop after repeated stagnant loads. A fast partial sample is more useful than allowing one note to block the whole queue.
- Close the page in a `finally` block.

### Offline Lane

- Download images with bounded concurrency.
- Run OCR, visual understanding, classification, deduplication, and report generation without browser pages.

## Capabilities Worth Testing

1. A long-lived Playwright process connected to the existing CDP Chrome.
2. `context.newPage()` and `page.close()` as the lifecycle for read tasks.
3. `page.evaluate()` versus raw CDP `Runtime.evaluate()` for extracting initial state.
4. `page.waitForResponse()` and passive network events versus reading `window.__INITIAL_STATE__`.
5. Playwright locators versus custom mouse-coordinate JavaScript for comment expansion.
6. Per-task timeout, cancellation, and `finally` cleanup.
7. Performance diagnostics for slow comment loading.

## Validated Playwright Results

The prototype connected to the existing logged-in Chrome at `http://127.0.0.1:9222`.

- Serial searches on one reused page took about 1.9-2.3 seconds per keyword and returned 22 feeds / 20 notes.
- Two lightweight detail reads took about 1.3-2.4 seconds in parallel, depending on whether the initial comment response was awaited.
- Two bounded comment reads produced matching comment counts in about 2.4 seconds parallel versus 3.7 seconds serial.
- Two comment reads with reply expansion produced matching counts in about 3.0 seconds parallel versus 5.0 seconds serial.
- A five-note bounded comment run took about 8.2 seconds with concurrency 2 versus 12.4 seconds serial.
- Page count returned to its initial value after every run.

The initial comment response body contains structured comments, cursor, `has_more`, author-reply tags, reply counts, and partial subcomments. This makes passive response collection more reliable than extracting rendered comment text from the DOM.

## Guardrails

- Keep the dedicated Xiaohongshu Chrome profile separate from the user's normal Chrome profile.
- Do not use high concurrency merely because the browser supports many pages.
- Do not intercept or modify requests unless a specific read-only test requires it.
- Do not bypass login, captcha, verification, or risk controls.
- Stop when the platform shows access friction.
- Pin or record Chrome and adapter versions because CDP fields can change.
