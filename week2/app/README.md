# FlashQuiz

**Learn. Recall. Master.**

FlashQuiz is a web app that will turn study PDFs into flashcards and quizzes, entirely in the browser. It uses HTML, CSS and plain JavaScript, with no server or AI service.

## Status

Milestone 1 of 7: the page design and navigation work. Uploading, studying and quizzes are not built yet.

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
