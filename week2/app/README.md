# FlashQuiz

**Learn. Recall. Master.**

FlashQuiz is a web app that will turn study PDFs into flashcards and quizzes, entirely in the browser. It uses HTML, CSS and plain JavaScript, with no server or AI service.

## Status

Milestone 4: you can upload a PDF, generate flashcards from it automatically, and study them one at a time: flip each card, mark it Understood or Needs revision, shuffle, and review only the cards that need revision. A 24-card sample deck can be opened without a PDF. Quizzes are not built yet.

## Studying

| Action | How |
|---|---|
| Flip a card | Click or tap it, or press Space |
| Previous or next card | The buttons, or the left and right arrow keys |
| Mark a card | Understood, Needs revision, or Not yet reviewed to clear the mark |
| Revise | "Review cards needing revision" shows only those cards; "Back to full deck" returns |
| Shuffle | Mixes the cards; marks are kept |
| Return to first card | Goes back to card 1, keeping marks and order |
| Restart study session | After confirming, clears every mark and the shuffled order |
| Preview all cards | Every card on one page, with its mark |

A summary appears once every card has a mark.

**After refreshing the page**, the deck, the current card, the marks, the shuffled order and the revision round are restored. They are kept in `sessionStorage`, which belongs to the current browser tab and is emptied when the tab closes. Only the cards and the PDF's name and page count are kept. The PDF file and its extracted text are not, so a restored PDF deck cannot be generated again until the PDF is uploaded again. Removing, replacing or regenerating clears the stored deck. If the browser blocks storage, or it is full, studying still works, but a refresh starts again. `localStorage` is not used; it is reserved for quiz high scores.

## Run it locally

From this folder (`week2/app`):

```powershell
python -m http.server 8000
```

Open <http://localhost:8000>. Press Ctrl+C in the terminal to stop the server.

Opening `index.html` by double-clicking will not work, because browsers block JavaScript modules loaded directly from disk.

## How flashcards are made

```text
PDF → pdfReader → textCleaner → generator → cardValidator → flashcards
```

1. **`pdfReader.js`** extracts each page's text, plus each line's position and font size.
2. **`textCleaner.js`** removes page numbers and repeated headers and footers, rejoins broken lines and hyphenated words, finds headings and paragraphs from the PDF's own layout, skips reference lists, and splits the text into sentences with their page numbers.
3. **`generators/ruleBasedGenerator.js`** matches sentence patterns, such as "X is defined as Y", "X stands for Y" or "The SI unit of X is Y", and copies the answer from the sentence.
4. **`cardValidator.js`** rejects cards that are vague, incomplete, circular, unsupported by the PDF, equation-based, possibly damaged or duplicated, then scores the rest.

The generator is chosen on one line of `flashcardPipeline.js`, so a different generator could replace it. The cleaner and validator would still check its cards.

**Quality score:** each card starts at 100 (or lower for less reliable patterns) and loses points for warning signs, such as a long answer. Cards below `minimumQualityScore` in `js/config.js` (60) are left out. The score is a heuristic. It is not the probability that an answer is correct.

## Files

| File | Purpose |
|---|---|
| `index.html` | The content of all five screens |
| `css/styles.css` | Colours, layout and responsive design |
| `js/main.js` | Starts the app and connects the modules |
| `js/navigation.js` | Shows one screen at a time |
| `js/config.js` | Upload limits and flashcard settings |
| `js/pdfReader.js` | Checks a PDF and extracts its text and line layout |
| `js/textCleaner.js` | Cleans extracted text and splits it into sentences |
| `js/generators/ruleBasedGenerator.js` | Makes candidate flashcards from sentence patterns |
| `js/cardValidator.js` | Checks, scores and de-duplicates cards from any generator |
| `js/flashcardPipeline.js` | Connects cleaner, generator and validator |
| `js/textUtils.js` | Small text helpers shared by those modules |
| `js/sampleDeck.js` | 24 ready-made sample cards (original text) |
| `js/studySession.js` | Holds the current document, flashcards and study progress |
| `js/studyProgress.js` | Study rules: moving, flipping, marking, shuffling, revising, restarting |
| `js/savedSession.js` | Saves and restores the session in `sessionStorage` |
| `js/confirmDialog.js` | Asks for confirmation before progress is lost |
| `js/screens/homeScreen.js` | Uploading, replacing and removing a PDF; opening the sample deck |
| `js/screens/flashcardPreview.js` | The Generate button, progress bar and card list |
| `js/screens/studyScreen.js` | The study screen: drawing it and responding to clicks and keys |
| `lib/pdfjs/` | PDF.js library and its licence |
| `tests/` | Automated tests, and sample files |

## Automated tests

`npm test` runs the tests in `tests/`. It needs Node.js but installs nothing. PDF.js prints a few warnings about drawing pages when run in Node; they do not affect the tests.

## Privacy

PDFs are read and turned into flashcards inside the browser and are not sent to a server. Flashcards kept for a refresh stay in the browser tab's own storage. A Content Security Policy in `index.html` also tells the browser to block connections to other websites.

## Limitations

- Only text-based PDFs are supported. Scanned pages, equations and diagrams cannot be read.
- Flashcards come from fixed sentence patterns. Ideas written in other ways, or explained over several sentences, are missed. Slides with short bullet points give few or no cards.
- A card can be accurate but unclear out of context, and an unusual sentence can still match a pattern wrongly. Check cards against your notes.
- Superscripts are often lost when text is extracted (10⁸ becomes 108). Cards showing likely damage are rejected, but not every case can be detected.
- Text in columns or tables may come out in the wrong order.
- English only. Password-protected PDFs are not supported. The limits are 50 MB and 300 pages.

## Test files

| File in `tests/sample-pdfs` | Expected result |
|---|---|
| `normal-notes.pdf` | Text from all 3 pages; 8 flashcards |
| `lecture-notes.pdf` | 4 pages with headers, footers, a sentence across pages, equations, damaged superscripts, duplicates and references; 22 flashcards, 5 left out |
| `bullet-slides.pdf` | Short bullets only; no flashcards, with an explanation |
| `partly-scanned.pdf` | Text from 2 of 3 pages; 5 flashcards |
| `scanned.pdf`, `blank-page.pdf` | Little or no readable text |
| `password-protected.pdf` | Password message (the password is `flashquiz`) |
| `corrupted.pdf` | Damaged file message |
| `renamed-text-file.pdf` | Not a valid PDF |
| `empty-file.pdf` | Empty file message |
| `not-a-pdf.txt` | Wrong file type |

All sample text was written for this project.

## Third-party software

[PDF.js](https://github.com/mozilla/pdf.js) 6.5.438 by Mozilla (npm package `pdfjs-dist`, legacy build, unmodified), under the Apache License 2.0. See `lib/pdfjs/LICENSE`.
