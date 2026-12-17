# FlashQuiz

**Learn. Recall. Master.**

FlashQuiz is a web app that will turn study PDFs into flashcards and quizzes, entirely in the browser. It uses HTML, CSS and plain JavaScript, with no server or AI service.

## Status

Milestone 2 of 7: you can upload a PDF and see its text, page by page. Flashcards, study mode and quizzes are not built yet.

## Run it locally

From this folder (`week2/app`):

```powershell
python -m http.server 8000
```

Open <http://localhost:8000>. Press Ctrl+C in the terminal to stop the server.

Opening `index.html` by double-clicking will not work, because browsers block JavaScript modules loaded directly from disk.

## Files

| File | Purpose |
|---|---|
| `index.html` | The content of all five screens |
| `css/styles.css` | Colours, layout and responsive design |
| `js/main.js` | Starts the app and connects the modules |
| `js/navigation.js` | Shows one screen at a time |
| `js/config.js` | Upload limits |
| `js/pdfReader.js` | Checks a PDF and extracts its text |
| `js/screens/homeScreen.js` | Handles uploading and shows the outcome |
| `lib/pdfjs/` | PDF.js library and its licence |
| `tests/sample-pdfs/` | Sample files for testing uploads |

## Privacy

PDFs are read inside the browser and are not sent to a server. A Content Security Policy in `index.html` also tells the browser to block connections to other websites.

## Limitations

- Scanned pages, equations and diagrams cannot be read.
- Text in columns or tables may come out in the wrong order.
- Password-protected PDFs are not supported.
- The limits are 50 MB and 300 pages.

## Test files

| File in `tests/sample-pdfs` | Expected result |
|---|---|
| `normal-notes.pdf` | Text from all 3 pages |
| `partly-scanned.pdf` | Text from 2 of 3 pages |
| `scanned.pdf`, `blank-page.pdf` | Little or no readable text |
| `password-protected.pdf` | Password message (the password is `flashquiz`) |
| `corrupted.pdf` | Damaged file message |
| `renamed-text-file.pdf` | Not a valid PDF |
| `empty-file.pdf` | Empty file message |
| `not-a-pdf.txt` | Wrong file type |

## Third-party software

[PDF.js](https://github.com/mozilla/pdf.js) 6.5.438 by Mozilla (npm package `pdfjs-dist`, legacy build, unmodified), under the Apache License 2.0. See `lib/pdfjs/LICENSE`.
