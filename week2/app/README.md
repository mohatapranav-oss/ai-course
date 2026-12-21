# FlashQuiz

**Learn. Recall. Master.**

FlashQuiz is a web app that turns study PDFs into flashcards and quizzes, entirely in the browser. It uses HTML, CSS and plain JavaScript, with no server or AI service.

## Status

Milestone 7: you can upload a PDF, generate flashcards from it automatically, study them one at a time, take a multiple-choice quiz made from them, and get a graded result with a question-by-question review. In Unlimited Mode you build a streak until your first mistake, with a saved high score for each topic. A 24-card sample deck can be opened without a PDF.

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

**After refreshing the page**, the deck, the current card, the marks, the shuffled order and the revision round are restored. They are kept in `sessionStorage`, which belongs to the current browser tab and is emptied when the tab closes. Only the cards and the PDF's name and page count are kept. The PDF file and its extracted text are not, so a restored PDF deck cannot be generated again until the PDF is uploaded again. Removing, replacing or regenerating clears the stored deck. If the browser blocks storage, or it is full, studying still works, but a refresh starts again. `localStorage` is used only for Unlimited Mode high scores.

## Quizzes

1. **Quiz setup** shows how many quiz questions the deck has, and which flashcards were left out and why.
2. Choose 10, 20, 30 or 50 questions, or a custom number (a whole number from 1 upwards). If the deck has fewer questions than you ask for, FlashQuiz says so and offers all of them instead. For Unlimited Mode, see below.
3. Each question has four options. Choose one (click it, or press 1 to 4), then select **Submit answer**. The options then lock, and the result is shown in words and symbols as well as colour, with the source sentence and its PDF page.
4. After the last question, **Results** shows your percentage, grade and message, the number of questions, correct and incorrect answers, and where your score sits on the grade scale. You can retry the same questions in a new order, revise the flashcards you got wrong, set up a new quiz, study the whole deck, or go home.

### Grades

Percentage = (correct answers ÷ total questions) × 100, unrounded, decides the grade. It is displayed with at most two decimal places, cut off rather than rounded, so the number shown never crosses into a higher grade: 79.99% is shown as "79.99%" and is a Distinction, and 2 out of 3 is shown as "66.66%".

| Percentage | Grade | Message |
|---|---|---|
| 80 and above | High Distinction (HD) | Congratulations! You have passed the quiz with a High Distinction |
| 70 to below 80 | Distinction (D) | Congratulations! You have passed the quiz with a Distinction |
| 60 to below 70 | Credit (C) | Congratulations! You have passed the quiz with a Credit |
| 50 to below 60 | Pass (P) | Congratulations! You have passed the quiz |
| Below 50 | Fail (N) | You have failed the quiz. Keep practising and try again! |

Only a finished quiz is graded. An unfinished quiz shows "Quiz still in progress", and a quiz you quit is not kept.

### Question review

Under the grade, every question is listed in the order asked: the question, your answer, the correct answer, whether you were right, and the source sentence with its PDF page. You can show all questions, only correct ones, or only incorrect ones. **Revise incorrect answers** marks the flashcards behind your wrong answers "Needs revision" and opens a study round of just those cards; your other study marks are kept.

Results are kept after a refresh. The review filter goes back to "All" after a refresh, because it is a display choice. Starting a new quiz or retrying replaces the result, and removing, replacing or regenerating the deck clears it.

Quitting a quiz asks first. A quiz in progress, including every submitted answer, is kept in `sessionStorage`, so a refresh continues where you were and an answered question stays answered. Removing, replacing or regenerating the deck clears the quiz.

### Unlimited Mode

Choose **Unlimited Mode** in Quiz setup. Every available question is asked at most once, in a random order. Each correct answer adds one to your streak, and the first wrong answer ends the quiz. There is no percentage or grade.

- **Results** show your final streak, your personal high score, whether it is new, and the question you missed with both answers and its source. You can retry, revise that flashcard, study the deck, set up a standard quiz, or go home.
- **Mastery:** answering every available question correctly shows "Congratulations! You have mastered this topic". This covers the questions FlashQuiz could make, not necessarily everything in the PDF.
- **Refreshing** keeps the question order, streak and answers. An answer is saved the moment it is submitted, so a refresh cannot undo it.

**High scores** are saved in `localStorage`, so they last after the browser is closed. A score is saved as soon as your streak passes the old one.

- Each topic is recognised by a *fingerprint*: a short code calculated from its questions and answers. Renaming a PDF keeps its high score, and two different PDFs with the same name have separate ones. The sample deck has its own.
- Only the fingerprint, the best streak and the number of questions are saved. The PDF, its text and its name are not.
- Removing or replacing a PDF keeps its high score. Clearing the browser's site data deletes them all.
- If the browser blocks storage, FlashQuiz says so and keeps the high score until the page is closed or refreshed. Damaged data is ignored.
- If a future version of FlashQuiz makes different questions from the same PDF, that PDF starts with a new high score.

### How questions are made

`questionBank.js` turns each flashcard into a question. The card's answer is correct; three wrong answers ("distractors") come from:

- **Other flashcards** with the same kind of answer: definitions for definitions, names for names, and so on. The most similar ones are chosen first (same category, same first word, similar length, related words, nearby page).
- **Rules**, where wrong answers can be made safely:
  - **Numbers with a unit:** the value multiplied or divided ("230 V" becomes "23 V" or "460 V"). The factors vary, so the correct value is not always in the middle.
  - **SI units:** other SI units, from the same area of science first.
  - **Acronyms:** one word swapped for another with the same first letter ("Random Access Memory" becomes "Random Access Module").

A wrong answer is never used if it repeats or closely matches another option, belongs to a card about the same term or asking the same question, or appears in the question's own source sentence (where it might also be true). A card is left out of quizzes if three such answers cannot be found, if its question contains its answer, or if another card already asks the same question. In the sample deck, 21 of the 24 cards become questions.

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
| `js/config.js` | Upload limits, flashcard settings and quiz settings |
| `js/pdfReader.js` | Checks a PDF and extracts its text and line layout |
| `js/textCleaner.js` | Cleans extracted text and splits it into sentences |
| `js/generators/ruleBasedGenerator.js` | Makes candidate flashcards from sentence patterns |
| `js/cardValidator.js` | Checks, scores and de-duplicates cards from any generator |
| `js/flashcardPipeline.js` | Connects cleaner, generator and validator |
| `js/textUtils.js` | Small text helpers shared by those modules |
| `js/sampleDeck.js` | 24 ready-made sample cards (original text) |
| `js/studySession.js` | Holds the current document, flashcards, study progress and quiz |
| `js/studyProgress.js` | Study rules: moving, flipping, marking, shuffling, revising, restarting |
| `js/savedSession.js` | Saves and restores the deck, study progress and quiz in `sessionStorage` |
| `js/confirmDialog.js` | Asks for confirmation before progress is lost |
| `js/screens/homeScreen.js` | Uploading, replacing and removing a PDF; opening the sample deck |
| `js/screens/flashcardPreview.js` | The Generate button, progress bar and card list |
| `js/screens/studyScreen.js` | The study screen: drawing it and responding to clicks and keys |
| `js/questionBank.js` | Turns flashcards into multiple-choice questions with reliable wrong answers |
| `js/quizEngine.js` | Quiz rules: choosing and shuffling questions, answers, score, retry, quitting |
| `js/unlimitedMode.js` | Unlimited Mode rules: streak, mastery and results |
| `js/highScores.js` | Topic fingerprints, and high scores in `localStorage` |
| `js/deckQuestions.js` | The questions and fingerprint for the current deck |
| `js/quizLength.js` | Checks the number of questions requested |
| `js/screens/quizSetupScreen.js` | Choosing the mode and length, and starting a quiz |
| `js/screens/quizScreen.js` | One question at a time, with feedback |
| `js/grading.js` | Grades, grade messages and the question review |
| `js/screens/resultsScreen.js` | The results dashboard, question review and Unlimited Mode results |
| `lib/pdfjs/` | PDF.js library and its licence |
| `tests/` | Automated tests, and sample files |

## Automated tests

`npm test` runs the tests in `tests/`. It needs Node.js but installs nothing. PDF.js prints a few warnings about drawing pages when run in Node; they do not affect the tests.

## Privacy

PDFs are read and turned into flashcards inside the browser and are not sent to a server. Flashcards kept for a refresh stay in the browser tab's own storage. High scores are saved in the browser without any document text. A Content Security Policy in `index.html` also tells the browser to block connections to other websites.

## Limitations

- Only text-based PDFs are supported. Scanned pages, equations and diagrams cannot be read.
- Flashcards come from fixed sentence patterns. Ideas written in other ways, or explained over several sentences, are missed. Slides with short bullet points give few or no cards.
- A card can be accurate but unclear out of context, and an unusual sentence can still match a pattern wrongly. Check cards against your notes.
- Superscripts are often lost when text is extracted (10⁸ becomes 108). Cards showing likely damage are rejected, but not every case can be detected.
- Text in columns or tables may come out in the wrong order.
- English only. Password-protected PDFs are not supported. The limits are 50 MB and 300 pages.
- Quiz wrong answers are chosen by rules, not by understanding. They are checked to be different from the correct answer, but one may occasionally be easy to rule out. Cards whose answers are of a rare kind (for example a single law or a single "used for" fact) give no quiz question.

## Test files

| File in `tests/sample-pdfs` | Expected result |
|---|---|
| `normal-notes.pdf` | Text from all 3 pages; 8 flashcards, 6 quiz questions |
| `lecture-notes.pdf` | 4 pages with headers, footers, a sentence across pages, equations, damaged superscripts, duplicates and references; 22 flashcards, 5 left out; 17 quiz questions |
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
