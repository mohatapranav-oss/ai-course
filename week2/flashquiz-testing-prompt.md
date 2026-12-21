# Claude Code prompt: test the limits of FlashQuiz

**Before you start**

1. Commit your current FlashQuiz work, so Git can restore it if needed.
2. Optional: add the edit-blocking rule from section 7.6 of [the research report](flashquiz-testing-research.md).
3. Plug in the laptop and close heavy programs.
4. Open Claude Code in `C:\Users\mohat\ai-course` and paste everything below the line.

To save your Pro allowance, you can reply "stop after stage 3" and continue another day. Results are saved as it goes.

---

Act as an experienced software QA engineer. Test my web app FlashQuiz to find its practical limits, what breaks it, and how gracefully it fails. This task is **testing only**. Do not fix anything.

## Context

- The app is in `week2/app`: static HTML, CSS and vanilla JavaScript, with PDF.js. It has no backend and no AI API.
- Limits are in `week2/app/js/config.js` (50 MB and 300 pages when this was written).
- Unit tests run with `npm test` in `week2/app`.
- Background and method: `week2/flashquiz-testing-research.md`. Treat its findings as hypotheses to check.
- My laptop runs Windows 11 with PowerShell and has 24 GB of RAM, Chrome and Edge. Use `npm.cmd` and `npx.cmd`, because the script policy may block `npm` and `npx`.
- I am a first-year engineering student. Write the report in plain English.

## Rules

1. **Do not change anything in `week2/app`**, including its tests, sample files and `package.json`. Put all your work in `week2/flashquiz-qa`.
2. Before starting, save a SHA-256 hash of every file in `week2/app` to `results/app-hashes-before.json`. Compare again at the end and report the result.
3. **Never hide a failure.** Do not weaken or skip a check, raise a time limit, add retries, or change an expected result to make a test pass. Do not use the Playwright healer agent. If a test itself is wrong, fix it and record what changed and why.
4. Decide the expected result **before** running each test.
5. Report only values you measured. Label estimates as estimates. If something was not tested, say so.
6. Use only synthetic PDFs that you generate, plus copies of `week2/app/tests/sample-pdfs`. Do not search for, open or use my personal files.
7. Everything stays local. No cloud services, API keys, paid tools or telemetry. Do not change security settings or the PowerShell execution policy.
8. Do not commit, push or open a pull request.
9. Ask me before installing anything other than `@playwright/test` and `@playwright/cli`.

## Safety limits

Build these into the test code. Do not rely on noticing problems yourself.

- One browser and one test at a time (`workers: 1`, `retries: 0`).
- Stop any single processing run at 200 seconds. Record it as a timeout.
- Every 500 ms, check memory. Close the test browser if its processes together use more than 4 GB, or if free system memory falls below 3 GB. Do not start a run with less than 5 GB free.
- Enforce these limits from outside the page. A frozen page cannot answer `page.evaluate`, so a check that waits for the page will hang too.
- Stop increasing a series at its first timeout, crash or memory stop. Do not try a larger size.
- Keep generated files under 1 GB in total.
- Close only browsers and servers that you started, by process ID. Never close all Chrome processes: I may be using Chrome.
- Split the tests into groups that each take under 10 minutes, and save results after every run so nothing is lost.

## Stage 1: Inspect

1. Read the README, `config.js`, `pdfReader.js`, the flashcard pipeline, `questionBank.js`, the storage modules and the screens.
2. Look for existing browser tests or test tools and reuse them. The research found only Node unit tests; check whether this is still true.
3. Run the existing unit tests and record the result.
4. Record the Git commit, uncommitted changes, and Windows, Node and Chrome versions.
5. Write `test-plan.md` with test IDs, expected results and a rough running time. Show me a short summary, then continue without waiting.

## Stage 2: Set up

1. If needed, create `week2/flashquiz-qa` with `@playwright/test`. Use installed Chrome (`channel: "chrome"`), so no browser download is needed. Set the HTML and JSON reporters.
2. Use Playwright's `webServer` to serve `../app` on `127.0.0.1` at an unused port. Do not reuse a server already running there.
3. Add a `.gitignore` for `node_modules`, reports and generated PDFs.
4. Write a generator that makes PDFs from HTML using Playwright's `page.pdf()`. Use a fixed random seed. Confirm each file's real page count and size after making it, and save these in a manifest. If this cannot make a needed file, explain and ask before adding a library.
5. Prove the setup with one smoke test: `normal-notes.pdf` should give the flashcard count stated in the app's README.

## Stage 3: Performance and stress

Change one factor at a time, from small to large:

- **A. Pages:** 1, 10, 25, 50, 100, 150, 200, 250, 300, at about 300 words per page.
- **B. Density:** 100, 300, 600 and 1,000 words per page, at 50 pages.
- **C. File size:** 1, 10, 25, 45 and 49.9 MB, using images, at 20 pages with the same text.
- **D. Cards:** PDFs aiming for 100, 250, 500, 1,000, 1,500 and 2,000 cards. Record the actual numbers.
- **E. Formatting:** plain, two columns, tables, repeated headers and footers, and mixed fonts, at 50 pages.
- **F. Repetition:** upload, generate and remove one 50-page PDF 20 times in one tab. Force garbage collection before each memory reading. Report the trend, not just first and last.

Use varied, realistic sentences. Include ordinary sentences that should not become cards. State how close the text is to a worst case.

**Measure from outside the app**, using `addInitScript` with a `MutationObserver`, and `performance.now()` in the page:

| Stage | From | To |
|---|---|---|
| Loading | File input receives the file | `#upload-progress` first gets a value |
| Extraction | First progress value | `#upload-status` says the PDF is ready |
| Generation | `#generate-button` clicked | `#generate-status` shows the result |
| Question making | Address changes to `#setup` | `#setup-area` or `#setup-empty` is shown and painted |
| Total | Sum of the four stages, without the test's own pauses | |

The progress bar first gets a value after page 1 has been read, so "loading" includes page 1. Say this in the report.

Also record:

- Longest freeze, using a 100 ms timer and long tasks. Start these before the file is chosen.
- Peak memory of the whole test browser. Report JavaScript heap separately; it does not include the PDF.js worker.
- Peak and average CPU from `SystemInfo.getProcessInfo` in a browser-level CDP session. State what 100% means.
- Number of cards, rejected cards and quiz questions.
- Console errors, uncaught errors, failed requests and crashes.

Method:

- Run each size **three times, each in a fresh browser**. Report the median and worst. For runs that already take over 60 seconds, still do three unless a safety limit stopped the series.
- Keep tracing, video and screenshots **off** during timed runs, because they slow the browser.
- Repeat one medium PDF in Edge, and one in Chrome with the CPU slowed four times.
- Check one stage time against a separate method, so we know the timers are right.

**Past the page limit:** first confirm that 301 and 500 pages are refused with a clear message. Then use `page.route` to give the test browser a copy of `config.js` with a higher `maxPageCount`, and test 400 and 500 pages under the same safety limits. The real file must not change. Report these separately as **experimental**.

**Pass rules**, using the worst of three runs:

- Total: 120 s or less is preferred; over 120 and up to 180 s is acceptable; more is a fail.
- Longest freeze: under 1 s is good; 1 to 5 s is degraded; over 5 s is a fail.

## Stage 4: Boundaries and failures

**Files:** 0 bytes; blank page; cut-off PDF; password-protected; renamed text file; scanned or image-only; partly scanned; equations and symbols; accented, Greek, Chinese and right-to-left text; unusual fonts; one 5,000-word paragraph; two columns; repeated headers and footers; just under and over 50 MB; 299, 300 and 301 pages; two files at once; a very long file name; a file name containing HTML.

**Fuzzing:** make 100 damaged copies of a small valid PDF by changing random bytes. Use a recorded seed and a 15-second limit each. Any crash, hang or unexplained error is a finding.

**Actions and timing:**

- Upload the same PDF twice and compare the cards.
- Cancel at the start, middle and end of extraction. Check that no late result appears.
- Replace and remove the document during extraction and during generation.
- Click Generate, Submit, Next and Start quiz many times quickly.
- Refresh during a quiz, both before and after submitting an answer, in both quiz modes.
- Use Back and Forward, and open `#quiz`, `#results` and an unknown address directly.
- Custom quiz length: blank, spaces, 0, -1, 1.5, 1e3, +5, text, full-width digits, 1, the maximum, the maximum plus 1, and a 400-digit number.

**Storage:** sessionStorage and localStorage each full, blocked and corrupted (invalid JSON, wrong version, wrong types, missing fields, impossible quiz position). Use two tabs with different decks, and two tabs setting high scores for the same deck.

**Connection:** go offline before the first upload, during processing, and after everything has loaded. Reconnect and try again without refreshing.

**Screens:** 320, 375 and 768 pixels wide. Check for sideways scrolling, hidden buttons and clipped text on every screen.

For each failure, judge whether it is **graceful**: a clear message, a next step, nothing lost silently, and recovery without a refresh.

## Stage 5: Exploratory testing

Spend at most 40 browser actions exploring as a curious, impatient student would. Use Playwright CLI if it is installed, or short Playwright scripts. Follow anything surprising from earlier stages. Keep a short log. Turn each bug you find into a repeatable test.

## Stage 6: Flashcard and question quality

1. Create a PDF with 50 known facts on known pages, plus misleading sentences and repeated facts. Save the answer key **before** running the app. Write the facts naturally. Do not design them around the generator's patterns, or coverage will look better than it is.
2. Measure automatically: facts covered, wrong pages, cards that disagree with the answer key, duplicates, percentage eligible for quizzes, and wrong options that are actually correct.
3. Save 50 random cards and their quiz options, spread across categories, to `results/human-review.csv`. Include the source text and empty columns for: correct, clear alone, worth learning, and options believable. Leave out the quality score.
4. You may add your own opinion in a **separate** file, labelled as AI opinion. Do not count it as measured accuracy.

## Stage 7: Confirm and report

Reproduce every bug at least twice from a clean start. If you cannot, label it "not reproduced". Check that each bug belongs to FlashQuiz and not to the test. Give causes as confirmed or suspected, with file and line.

Leave tests for confirmed bugs **failing**. Do not mark them as expected failures.

Write `week2/flashquiz-qa/REPORT.md`:

1. **Summary** in under 200 words: the practical limits, the worst problem, and what works well.
2. **Recommended limits:** maximum file size, pages, flashcards and processing timeout. For each, give the evidence, a safety margin, and which limit is reached first. If the evidence is weak, say so.
3. **Environment and method.**
4. **Performance results:** a table with median and worst for every stage, freeze, memory, CPU, cards and questions. Separate the experimental results.
5. **All tests performed:** ID, expected result, actual result, and pass, fail or not run.
6. **Bugs:** severity, reproduction steps, expected and actual results, evidence, how often it happens, and cause.
7. **Quality results**, with what still needs human review.
8. **Known limitations** of the app and of this testing.
9. **Prioritised recommendations**, with expected benefit and rough difficulty. Describe the fixes only.
10. **How to run the tests again**, with exact PowerShell commands.
11. **App unchanged:** the result of comparing the file hashes.

Severity:

- **Critical:** crash, lost work, or wrong grades or answers marked correct.
- **High:** a main feature fails or the page freezes for over 5 seconds with an allowed PDF.
- **Medium:** a problem with a workaround, or a confusing message.
- **Low:** cosmetic.

Save raw results as JSON or CSV in `results/`. Every number in the report must be traceable to them.

When finished, give me a short summary and stop. **Do not start fixing bugs.** I will choose what to fix in a separate session.
