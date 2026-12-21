# Testing the limits of FlashQuiz: research and plan

Written 21 December 2026. Tool versions, licences and prices were checked that day and will change.

**How to read the evidence labels**

- **Measured**: I ran it on your laptop.
- **Read in code**: I found it by reading FlashQuiz, but have not seen it happen in a browser.
- **Documented**: stated in the tool's own documentation or repository.
- **Not verified**: I could not confirm it.

## 1. Summary

1. **Use Playwright Test, run by Claude Code.** Claude Code decides what to try and writes the tests. Playwright controls the browser and takes the measurements. This is free, runs locally, and uses your existing Claude Pro plan with no API key.
2. **Yes, Claude Code can be the testing agent.** Most "AI testing agents" are a language model plus a browser automation library. You already have the model part.
3. **FlashQuiz's first bottleneck is probably not the PDF.** It is quiz question making. Doubling the deck makes this step take about four times as long, and it runs without pausing, so the tab should freeze (section 2).
4. **FlashQuiz rejects PDFs over 300 pages or 50 MB by design.** A 500-page test therefore checks the error message, unless the limit is lifted for the test only (section 5.3).
5. **I found no browser tests in the repository.** The 207 unit tests are there and all pass (measured). No file mentions Playwright, Puppeteer, Selenium or Cypress. If your browser regression tests were done by Claude Code in earlier sessions, they were not saved as repeatable tests.

The prompt for Claude Code is in [flashquiz-testing-prompt.md](flashquiz-testing-prompt.md).

## 2. What I found in FlashQuiz first

### 2.1 Early measurements

I ran FlashQuiz's real cleaning, generation, validation and question code in Node.js on synthetic text. No PDF or browser was involved.

| Cards in deck | Clean + generate + validate | Make quiz questions |
|---|---|---|
| 200 | 0.04 s | 0.17 s |
| 600 | 0.1 s | 0.9 s (median of 3; worst 1.0 s) |
| 1,000 | 0.2 s | 2.4 s (median of 3; worst 3.1 s) |
| 2,000 | 0.3 s | 10 s (one run) |
| 4,000 | 0.6 s | 39 s (one run) |
| 6,000 | not recorded | stopped by my 55 s limit |

**Limits of these numbers**

- The 200, 2,000 and 4,000 rows are single runs made while other probes were running, so they may be slow.
- The text was built to produce many cards of a similar kind, which is close to the worst case.
- They do not include PDF extraction or drawing the page.

They show the shape of the problem, not your final limits.

**Why it happens (read in code):** for each card, `rankCardCandidates` in `questionBank.js` checks every other card. 1,000 cards means about 1,000,000 checks. This is called *quadratic* growth, or O(n²).

**When it happens (read in code):** the questions are made when Quiz setup opens, not when flashcards are generated. They are kept in memory only, so they are made again after a refresh. The work never pauses, so buttons should not respond until it ends.

**What it may mean for real PDFs:** your `lecture-notes.pdf` gives 22 cards from 4 pages. At that density, 300 pages gives about 1,650 cards, or very roughly 7 seconds of freezing. This is an estimate to test, not a result.

### 2.2 Other suspects to test (read in code)

| Suspect | Why |
|---|---|
| Cancelling late in generation may not work | The generator pauses regularly, but cleaning and validation do not |
| Large decks make the home screen heavy | Every card and every page preview is added to the page at once |
| There is no processing timeout | A very slow PDF continues until the user cancels |
| Going offline before the first upload | PDF.js loads at the first upload, not with the page |
| Full storage loses the saved session | If one save fails, the saved deck, progress and quiz are all removed. The code does this deliberately, and the study and quiz screens have a warning for it |

### 2.3 What already looks strong

There are specific messages for wrong file types and for empty, damaged, password-protected and scanned PDFs. Text from PDFs is never inserted as HTML. A Content Security Policy blocks connections to other sites. Saved data is checked before use.

## 3. Available tools

### 3.1 Real AI agents and conventional frameworks

| | Conventional framework | AI testing agent |
|---|---|---|
| Who decides the next step? | You, in code | A language model, while running |
| Same steps every time? | Yes | No |
| Good for | Measurement, regression tests | Exploring, finding surprises |
| Weakness | Only checks what you thought of | Can miss bugs or report false ones |
| Examples | Playwright, Selenium, Puppeteer, Cypress | Explorbot, browser-use, Claude Code with a browser tool |

An MCP server such as Playwright MCP is neither. It is a connector that lets a model use a browser. **Never let an AI agent estimate timings.** Its thinking time would be included. Use scripts to measure.

### 3.2 Four groups by cost and access

**1. Work without any AI model**
Playwright Test, Selenium, Puppeteer, Cypress, WebdriverIO, Lighthouse, k6, fast-check, gremlins.js.

**2. Claude Code can operate with your Claude Pro plan**
Playwright Test, Playwright CLI, Playwright MCP, Playwright Test Agents, Chrome DevTools MCP, Selenium MCP (community project), agent-browser, and Claude Code's own Chrome integration.

**3. Need separate model access**

| Tool | What it needs |
|---|---|
| Shortest | Anthropic API key |
| Explorbot | API key. Its FAQ says a chat subscription will not work |
| Stagehand | Model API key for its AI features |
| browser-use | Model access. Its default setup also uses its paid cloud browser |
| Midscene | API key, **or a ChatGPT subscription** (documented). I did not check plan limits |

**4. Need paid services or a cloud account**
Browserbase and Browser Use Cloud are hosted services. Cypress's AI command, `cy.prompt`, needs a Cypress Cloud account or record key; I did not confirm its price. The normal Cypress app does not need this.

### 3.3 Your subscriptions

- **Claude Pro includes Claude Code, but not general API access.** API use is billed separately ([Anthropic support](https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan)).
- **Avoid setting `ANTHROPIC_API_KEY`.** Claude Code can use it instead of your plan, and you would pay API rates. It was not set in the session I checked.
- **Claude and Claude Code share the same usage limits.** Long exploring sessions use them quickly. Running a saved Playwright script yourself uses none.
- **ChatGPT Plus includes Codex** ([OpenAI help](https://help.openai.com/articles/11369540)). It could give a second opinion on your report. OpenAI's pages disagree on how mature its Windows support is.

### 3.4 Privacy

The browser tools here run locally. **However, anything Claude Code reads is sent to Anthropic**, including page text, screenshots and PDF contents. The same is true of any AI agent and its provider. So use only synthetic PDFs for agent testing. To test a private PDF, run a saved script yourself and do not show Claude the output.

Chrome DevTools MCP also sends usage statistics to Google by default. The command in section 7 turns that off.

## 4. Comparison

All of these are free to download. "Free" below means there is no separate fee for local use.

### 4.1 Licence, cost and access

| Tool | Developer | Open source? | Cost | API key? | Works with Claude Code? | MCP? |
|---|---|---|---|---|---|---|
| [Playwright Test](https://github.com/microsoft/playwright) 1.66.1 | Microsoft | Yes, Apache-2.0 | Free | No | Yes, by command line | Separate server |
| [Playwright CLI](https://github.com/microsoft/playwright-cli) 0.1.27 | Microsoft | Yes, Apache-2.0 | Free | No | Yes, made for coding agents | Not needed |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) 0.0.88 | Microsoft | Yes, Apache-2.0 | Free | No | Yes, documented | Yes |
| [Playwright Test Agents](https://playwright.dev/docs/test-agents) | Microsoft | Yes, Apache-2.0 | Free | No | Yes, `--loop=claude` | Uses it |
| [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp) 1.17.0 | Google | Yes, BSD-3-Clause | Free | No | Yes, documented | Yes |
| [Selenium](https://github.com/SeleniumHQ/selenium) 4.55.0 | Selenium project | Yes, Apache-2.0 | Free | No | Yes, by command line | [Community server](https://github.com/angiejones/mcp-selenium) |
| [Puppeteer](https://github.com/puppeteer/puppeteer) 26.3.0 | Google and contributors | Yes, Apache-2.0 | Free | No | Yes, by command line | Used inside Chrome DevTools MCP |
| [Cypress](https://github.com/cypress-io/cypress) 16.6.0 | Cypress.io | App: yes, MIT | App free | No for the app | Yes, by command line | Not verified |
| [agent-browser](https://github.com/vercel-labs/agent-browser) 0.45.1 | Vercel Labs | Yes, Apache-2.0 | Free | Not for Claude-driven commands (not verified) | Yes, has skills | Yes, has an `mcp` command |
| [Midscene](https://github.com/web-infra-dev/midscene) 1.20.1 | web-infra-dev | Yes, MIT | Model usage | Key or ChatGPT plan | Has skills | Not verified |
| [browser-use](https://github.com/browser-use/browser-use) | Browser Use | Yes, MIT | Model usage | Yes, by default | Has a CLI for agents | Not verified |
| [Stagehand](https://github.com/browserbase/stagehand) 4.5.0 | Browserbase | Yes, MIT | Model usage | Yes, for AI features | Yes | Hosted; needs a key |
| [Explorbot](https://github.com/testomatio/explorbot) 0.7.3 | Testomat.io | **No**: source-available, Elastic 2.0 | Model usage | Yes | As a terminal command | Not verified |
| [Shortest](https://github.com/antiwork/shortest) 0.4.9 | Antiwork | Yes, MIT | Model usage | Yes, Anthropic | Not its purpose | Not verified |

### 4.2 Abilities and fit

| Tool | AI built in? | Autonomous? | Windows | Browsers | Performance tests | Setup | Fit for FlashQuiz |
|---|---|---|---|---|---|---|---|
| Playwright Test | No | No; Claude adds this | Yes, Windows 11 | Chromium, Firefox, WebKit, your Chrome and Edge | Strong, using scripts | Easy | **Excellent** |
| Playwright CLI | No | Through Claude | Yes, with Node 20+ | Same family | Basic traces | Easy | **Excellent** for exploring |
| Playwright MCP | No | Through Claude | Yes | Chrome, Edge, Firefox, WebKit | Basic traces | Easy | Very good |
| Playwright Test Agents | Uses your model | Partly | Yes | As Playwright | No | Medium | Good, **without the healer** |
| Chrome DevTools MCP | No | Through Claude | Yes | Chrome officially | **Best for diagnosis**: traces and memory snapshots | Easy | Very good second tool |
| Selenium | No | No | Yes | Widest range | Limited | Medium | Works, no advantage here |
| Puppeteer | No | No | Yes | Chrome, Firefox | Strong for Chrome | Easy | Good, but no test runner |
| Cypress | Optional cloud AI | No | Yes | Chrome family, Firefox | Limited | Easy | Works, no advantage here |
| agent-browser | No | Through Claude | Yes, x64 | Chrome | Has a profiler | Easy | Good alternative |
| Midscene | Yes | Partly | Yes | Chromium | Not its purpose | Medium | Possible with ChatGPT Plus |
| browser-use | Yes | Yes | Yes, some limits | Chromium | Not its purpose | Medium | Poor: key and cloud defaults |
| Stagehand | Yes | Partly | Not verified | Chromium | Not its purpose | Medium | Poor: needs a key |
| Explorbot | Yes | **Yes** | Recommends WSL terminal | Playwright browsers | Not its purpose | Medium | Poor: needs a key |
| Shortest | Yes | Partly | Not verified | Playwright browsers | Not its purpose | Medium | Poor: needs a key |

"Setup", "Fit" and the ratings are my judgement. Browser entries for the AI libraries come from general knowledge and were not all re-checked.

**Tools I ruled out for other reasons**

- **Magnitude:** many articles list it as an AI testing tool, but its [repository](https://github.com/magnitudedev/magnitude) now describes an engine for running AI models locally.
- **k6:** simulates many users hitting a server. FlashQuiz has no server doing the work, so this would mostly test Python's file server.
- **Lighthouse:** useful for page loading and accessibility, but does not measure PDF processing.
- **gremlins.js:** random clicking. The repository's last push was in March 2023.

### 4.3 Top three

1. **Playwright Test, with Playwright CLI for exploring.** It covers uploads, timing, offline mode, several tabs, mobile sizes, console errors and HTML reports. It can use the Chrome and Edge you already have. Microsoft's own README recommends the CLI over MCP for coding agents because it uses less of the model's context.
2. **Chrome DevTools MCP.** Add it after a test finds something slow or a memory leak. It helps explain *why*.
3. **Playwright MCP.** An alternative to Playwright CLI. Choose it if you want to learn MCP or prefer Claude to keep one continuous browser session.

**Avoid the Playwright "healer" agent for this project.** Its documentation says it repairs failing tests until they pass, or skips them. You want failures reported, not hidden.

## 5. Performance and stress testing method

### 5.1 Change one thing at a time

File size alone is misleading. A 40 MB PDF of photos may have almost no text, while a 2 MB PDF may have 300 dense pages.

| Series | What changes | What stays the same |
|---|---|---|
| A. Pages | 1, 10, 25, 50, 100, 150, 200, 250, 300 | About 300 words per page |
| B. Text density | 100, 300, 600, 1,000 words per page | 50 pages |
| C. File size | 1, 10, 25, 45, 49.9 MB, using images | 20 pages, same text |
| D. Card count | Aim for 100, 250, 500, 1,000, 1,500, 2,000 cards | Page count as low as possible |
| E. Formatting | Plain, two columns, tables, headers and footers, mixed fonts | 50 pages |
| F. Repetition | The same 50-page PDF uploaded and removed 20 times | Everything |
| G. Limits | 299, 300, 301 and 500 pages; just under and over 50 MB | |

Run from small to large. **Stop a series** when a run passes 180 seconds, the tab crashes, or a memory limit is reached.

### 5.2 What to measure, and how

FlashQuiz has no built-in timers, and it must not be changed. All of these can be observed from outside.

| Measurement | Starts | Ends |
|---|---|---|
| PDF loading | File chosen | Page progress first appears |
| Text extraction | Page progress first appears | "Your PDF is ready" |
| Flashcard generation | Generate clicked | Card count or "no cards" message |
| Question making | Quiz setup opened | Setup form or its message appears |
| Total | Sum of the four stages | Leaves out the test's own pauses |

The progress bar first moves after page 1 has been read, so "loading" includes page 1. For a one-page PDF, only the two stages added together are meaningful.

Other measurements:

- **Responsiveness:** a small timer that should tick every 100 ms. The longest gap is how long the page was frozen. The browser's [Long Tasks API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceLongTaskTiming) also reports work over 50 ms.
- **Memory:** total memory of the test browser's processes, sampled every half second. Page memory (JavaScript heap) alone is not enough, because PDF.js works in a separate *worker*.
- **CPU:** the change in each browser process's CPU time, using Chrome's [`SystemInfo.getProcessInfo`](https://chromedevtools.github.io/devtools-protocol/tot/SystemInfo/). State whether 100% means one core or the whole processor.
- **Errors:** console errors, uncaught errors, failed requests and tab crashes.

Repeat each important test **three times, each in a fresh browser**, and report the **median and worst**. Three runs cannot support finer statistics, such as a 95th percentile. Plug the laptop in and close heavy programs.

### 5.3 Testing past 300 pages

First, confirm that 301 and 500 pages give the correct message.

Then, optionally, find the engine's true limit. Playwright can give the test browser a changed copy of `config.js` with a higher page limit. The real file is not touched. Report these results separately as **experimental**, because real users cannot do this.

### 5.4 Deciding the practical limit

| Result | Rule, using the worst of three runs |
|---|---|
| Preferred | Total of 120 s or less |
| Acceptable | Total over 120 s, up to 180 s |
| Fail | Over 180 s, a crash, or wrong output |

Judge responsiveness separately: longest freeze **under 1 s** is good, **1 to 5 s** is degraded, and **over 5 s** is a fail. A PDF could finish in 20 seconds and still fail because the tab froze for 10. The freeze limits are my suggestion.

Recommend a limit **below** the largest passing test, because your laptop is faster than many students' computers. Repeat one medium test with the CPU slowed four times to check.

## 6. Boundary, exploratory and quality testing

### 6.1 What should happen

| Test | Good result |
|---|---|
| Empty, corrupted or renamed file | Specific message; can upload again straight away |
| Password-protected | Says so |
| Scanned or image-only | Explains that there is no readable text |
| Equations, unusual fonts and encodings | No crash; damaged cards rejected, not shown |
| Long paragraphs, columns, headers and footers | Correct pages; no cards mixing two columns or made from headers |
| Same PDF uploaded twice | Same cards both times |
| Cancel during extraction | Stops promptly; no late results appear |
| Replace during extraction or generation | Only the new document's results appear |
| Refresh during a quiz | Same question, order and answers |
| Rapid clicking | One action, one answer counted |
| Custom length: blank, 0, -1, 1.5, 1e3, text, huge | Clear message, or limited to the questions available |
| Storage full or blocked | App still works and warns the user |
| Corrupted saved data | Ignored; page still loads |
| Several tabs | Separate decks; the higher high score is kept |
| Offline before first upload, and after | Clear message; works after reconnecting |
| 320 and 375 pixel wide screens | No sideways scrolling; everything reachable |

A failure is **graceful** if the message says what happened and what to do next, nothing is lost silently, and the user can continue without refreshing.

Your existing files in `tests/sample-pdfs` already cover several of these. Playwright can create the rest by turning test web pages into PDFs, so no extra PDF library is needed.

### 6.2 Flashcard and question quality

The best method is an **answer key**. Because the test PDFs are synthetic, you can write 50 known facts at known pages, then compare the output with them.

| Quality measure | Automated? | Method |
|---|---|---|
| Wrong source page | Yes | Compare with the answer key |
| Duplicate questions | Mostly | Exact and similar-word matching; a person checks near matches |
| Eligible for quizzes | Yes | Questions ÷ cards |
| Coverage of known facts | Yes, for synthetic PDFs | Facts found ÷ facts planted |
| Marked answer matches the source | Yes, for synthetic PDFs | Compare with the answer key |
| Wrong option is actually correct | Partly | The answer key finds some; a person decides |
| Accuracy on real notes | No | A person compares the card with its source |
| Relevance and usefulness | No | A person rates it |
| Ambiguous questions | Partly | Flag words such as "it" or "this"; a person decides |
| Quality of wrong options | Partly | Flag different lengths or units; a person rates |

**Human check:** pick 50 cards at random, spread across categories. For each, record: correct (yes/no), clear alone (yes/no), worth learning (1 to 3), and wrong options believable (1 to 3). Hide the quality score while rating. If 45 of 50 are correct, the result is 90%, but the likely true range is roughly 79% to 96%.

Claude can do a first pass, but treat this as a suggestion. An AI can be confidently wrong, so spot-check it yourself.

## 7. Installation on Windows

**Status of these commands:** they come from official documentation and match your installed programs. I did not install anything or run them.

**You already have:** Node.js 26.14.0, npm 11.21.3, Python 3.10.11, Claude Code 2.1.353, Git, Chrome and Edge. All tools below accept this Node version.

**Administrator permission:** not needed. Everything goes into your own folders.

> **If PowerShell says "running scripts is disabled on this system":** your laptop uses Windows' default script protection, which can block `npm` and `npx`. Do not turn it off. Type `npm.cmd` and `npx.cmd` instead, as below.

### 7.1 Install Playwright, outside the app folder

```powershell
cd C:\Users\mohat\ai-course\week2
```
```powershell
New-Item -ItemType Directory flashquiz-qa
```
```powershell
cd flashquiz-qa
```
```powershell
npm.cmd init -y
```
```powershell
npm.cmd install --save-dev @playwright/test @playwright/cli
```

You do not need `playwright install`, because the tests will use your installed Chrome. Keep the downloaded packages out of Git:

```powershell
Set-Content .gitignore "node_modules/`ntest-results/`nplaywright-report/`nfixtures/generated/" -Encoding ascii
```

Check it worked. Each command should print a version or help text:

```powershell
npx.cmd playwright --version
```
```powershell
npx.cmd playwright-cli --help
```

### 7.2 Add a first test

Create `playwright.config.mjs` in `flashquiz-qa`:

```js
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  workers: 1,            // one browser at a time keeps timings fair
  retries: 0,            // never hide a failure by trying again
  timeout: 240_000,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:8123",
    channel: "chrome",   // your installed Chrome; "msedge" for Edge
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  // Starts FlashQuiz before the tests and stops it afterwards.
  webServer: {
    command: "python -m http.server 8123 --bind 127.0.0.1 --directory ../app",
    url: "http://127.0.0.1:8123",
    reuseExistingServer: false,
  },
});
```

Create `tests/smoke.spec.mjs`:

```js
import path from "node:path";
import { expect, test } from "@playwright/test";

const samplePdf = path.join(import.meta.dirname, "../../app/tests/sample-pdfs/normal-notes.pdf");

test("a normal PDF gives 8 flashcards", async ({ page }) => {
  await page.goto("/");
  await page.setInputFiles("#file-input", samplePdf);
  await expect(page.locator("#upload-status")).toHaveText("Your PDF is ready.");
  await page.click("#generate-button");
  await expect(page.locator("#generate-status")).toContainText("8 flashcards made");
});
```

### 7.3 Run the tests and see the report

```powershell
npx.cmd playwright test
```

Add `--headed` to watch the browser. Then open the report, and press Ctrl+C when finished:

```powershell
npx.cmd playwright show-report
```

To use FlashQuiz by hand, run this from `week2\app` and open <http://localhost:8000>:

```powershell
python -m http.server 8000
```

### 7.4 Connect Claude Code

**For Playwright, no connection is needed.** Claude Code already runs terminal commands. MCP is optional.

Run these from `C:\Users\mohat\ai-course`. Playwright MCP, only if you prefer it to the CLI:

```powershell
claude mcp add playwright -- npx -y @playwright/mcp@0.0.88 --isolated --browser chrome
```

Chrome DevTools MCP, for diagnosing slow or leaking pages, with data sharing turned off:

```powershell
claude mcp add chrome-devtools -- npx -y chrome-devtools-mcp@1.17.0 --isolated --memory-debugging --no-usage-statistics --no-performance-crux
```

Check the connection, then start a new Claude Code session:

```powershell
claude mcp list
```

Version numbers are fixed so the tools do not change midway through your project. If a server fails to connect, remove it and add it again with `cmd /c npx` in place of `npx`. This is a common Windows workaround that the current Claude Code page does not mention.

### 7.5 Where things are stored

| Item | Location |
|---|---|
| Playwright and its settings | `week2\flashquiz-qa` |
| Reports | `week2\flashquiz-qa\playwright-report` |
| MCP servers added as above | `C:\Users\mohat\.claude.json` |
| MCP servers shared through Git (`--scope project`) | `.mcp.json` in the project |

### 7.6 Protect the app while testing

In `C:\Users\mohat\ai-course\.claude\settings.local.json`:

```json
{
  "permissions": {
    "deny": ["Edit(/week2/app/**)"]
  }
}
```

This stops Claude's file-editing tools from changing the app. A script could still get around it, so the prompt also compares file fingerprints before and after. **Commit your Milestone 7 work first:** it is currently uncommitted, so Git could not restore it. Remove the rule when you start fixing bugs.

### 7.7 Uninstall

```powershell
claude mcp remove playwright
```
```powershell
claude mcp remove chrome-devtools
```

Then delete the `flashquiz-qa` folder. **Copy out any reports and tests you want first.**

## 8. The Claude Code prompt

See [flashquiz-testing-prompt.md](flashquiz-testing-prompt.md). It works in stages, so you can stop between them if you near your Pro usage limit.

## 9. Concepts explained

**Unit testing.** Testing one small part alone, like testing one resistor before building a circuit. *FlashQuiz:* does `parseQuestionCount("-1")` give an error? Your 207 tests are mostly this kind.

**Integration testing.** Testing parts together. Two correct parts can still disagree about the data they share. *FlashQuiz:* does the cleaner's output work in the card generator?

**End-to-end testing.** Testing the whole system as a user would. *FlashQuiz:* upload a PDF, make cards, finish a quiz and see the grade.

**Regression testing.** Re-running old tests after a change, to check nothing that worked is now broken. It describes *why* you run a test, so any type can be a regression test.

**Performance testing.** Measuring speed and resource use. It is the general name; load and stress testing are types of it.

**Load testing.** Checking behaviour under the *expected* workload. For a website this often means many users. For FlashQuiz, each user's own computer does the work, so "load" means a realistically large PDF.

**Stress testing.** Going past the expected workload until something fails, to learn where and how. Like loading a beam until it bends. Failing with a clear message is a better result than freezing.

**Boundary value analysis.** Testing at the edges of a rule, where mistakes such as `>` instead of `>=` hide. *FlashQuiz:* the limit is 300 pages, so test 299, 300 and 301.

**Exploratory testing.** Investigating without a fixed script, using each result to choose the next step. Good at finding the unexpected. Turn each bug found into a repeatable test.

**Fuzz testing.** Feeding in large amounts of random or damaged input to look for crashes. *FlashQuiz:* change random bytes in a valid PDF 100 times. Record the random *seed*, so a failure can be repeated.

**Browser automation.** Code that controls a real browser: clicking, typing and uploading. Playwright does this. It follows instructions and does not think.

**Model Context Protocol (MCP).** An open standard that lets AI applications use outside tools and data. Its creators compare it to USB-C: one standard connection for many devices. Playwright MCP gives Claude browser actions such as "click" and "upload file". The model decides; the MCP server acts.

## 10. What I could not verify

- The installation commands and example test have not been run.
- The timings in section 2 are from Node.js, not a browser, and use artificial text.
- Entries marked "not verified" in section 4.
- How much of your Claude Pro allowance the full test will use. Anthropic's limits vary, so I give no estimate.
- Whether Midscene's ChatGPT login has special limits. Its older Codex method is marked deprecated.
- Chrome DevTools MCP asks for an "LTS" Node.js version in its README, while its package accepts Node 23 and above. Yours should work.

## 11. Sources

**Official documentation and repositories**

- Playwright: [installation](https://playwright.dev/docs/intro), [browsers](https://playwright.dev/docs/browsers), [web server](https://playwright.dev/docs/test-webserver), [test agents](https://playwright.dev/docs/test-agents), [repository](https://github.com/microsoft/playwright), [MCP](https://github.com/microsoft/playwright-mcp), [CLI](https://github.com/microsoft/playwright-cli)
- Chrome: [DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp), [DevTools Protocol](https://chromedevtools.github.io/devtools-protocol/tot/SystemInfo/)
- Claude Code: [MCP](https://code.claude.com/docs/en/mcp), [authentication](https://code.claude.com/docs/en/authentication), [permissions](https://code.claude.com/docs/en/permissions), [Chrome integration](https://code.claude.com/docs/en/chrome), [data usage](https://code.claude.com/docs/en/data-usage), [plan usage](https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan)
- OpenAI: [Codex with a ChatGPT plan](https://help.openai.com/articles/11369540), [Codex authentication](https://developers.openai.com/codex/auth)
- [Model Context Protocol introduction](https://modelcontextprotocol.io/docs/getting-started/intro)
- MDN: [Long Tasks](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceLongTaskTiming), [storage limits](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)
- Others: [Cypress `cy.prompt`](https://docs.cypress.io/api/commands/prompt), [Midscene ChatGPT login](https://midscenejs.com/chatgpt-subscription), [k6](https://github.com/grafana/k6), [Lighthouse](https://github.com/GoogleChrome/lighthouse), [gremlins.js](https://github.com/marmelab/gremlins.js), [fast-check](https://github.com/dubzzz/fast-check), [WebdriverIO](https://github.com/webdriverio/webdriverio)

Tool repositories are linked in the comparison table. Versions and licences came from the npm registry and GitHub on 21 December 2026.
