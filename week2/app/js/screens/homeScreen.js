// homeScreen.js: handles uploading on the home screen and shows the outcome.

import { countReadableCharacters, PdfReadError, readPdf } from "../pdfReader.js";

// The elements this screen uses, found once by their id in index.html.
const uploadArea = document.querySelector("#upload-area");
const fileInput = document.querySelector("#file-input");
const chooseButton = document.querySelector("#choose-button");
const uploadStatus = document.querySelector("#upload-status");
const uploadProgress = document.querySelector("#upload-progress");
const uploadError = document.querySelector("#upload-error");
const documentDetails = document.querySelector("#document-details");
const textPreview = document.querySelector("#text-preview");
const previewPages = document.querySelector("#preview-pages");

let isReading = false;

// onDocumentChange(studyDocument) tells main.js about the new document.
// It receives null when the previous document has been cleared.
export function initialiseHomeScreen(onDocumentChange) {
  // The real file input is hidden because browsers limit how it can be styled.
  chooseButton.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", () => {
    const files = Array.from(fileInput.files);
    // Without this reset, choosing the same file twice would not fire "change".
    fileInput.value = "";
    handleFiles(files, onDocumentChange);
  });

  initialiseDragAndDrop(onDocumentChange);
}

function initialiseDragAndDrop(onDocumentChange) {
  // Browsers normally open a dropped file in place of the website.
  // Cancelling that everywhere protects users who miss the upload area.
  window.addEventListener("dragover", (event) => event.preventDefault());
  window.addEventListener("drop", (event) => event.preventDefault());

  uploadArea.addEventListener("dragover", () => {
    uploadArea.classList.toggle("is-dragging", !isReading);
  });

  uploadArea.addEventListener("dragleave", (event) => {
    // Ignore moves between items inside the area, which would cause flickering.
    if (!uploadArea.contains(event.relatedTarget)) {
      uploadArea.classList.remove("is-dragging");
    }
  });

  uploadArea.addEventListener("drop", (event) => {
    uploadArea.classList.remove("is-dragging");
    handleFiles(Array.from(event.dataTransfer.files), onDocumentChange);
  });
}

async function handleFiles(files, onDocumentChange) {
  // No files means the user cancelled, or dropped something that is not a file.
  if (isReading || files.length === 0) {
    return;
  }

  // Clear the old document first, so its text never appears beside a new error.
  onDocumentChange(null);
  clearDocument();

  if (files.length > 1) {
    showError("Please upload one PDF at a time.");
    return;
  }

  showReading(files[0].name);

  try {
    const studyDocument = await readPdf(files[0], showPageProgress);
    showDocument(studyDocument);
    onDocumentChange(studyDocument);
  } catch (error) {
    // Unexpected problems are logged for developers and kept simple for users.
    if (!(error instanceof PdfReadError) || error.cause) {
      console.error(error);
    }
    showError(error instanceof PdfReadError ? error.message : "Something went wrong. Please try again.");
  } finally {
    setReading(false);
  }
}

// ---------- Updating the page ----------
// textContent is used throughout, never innerHTML. It treats text from a PDF
// as plain characters, so a malicious file cannot add code to the page.

function setReading(reading) {
  isReading = reading;
  chooseButton.disabled = reading;
  uploadProgress.hidden = !reading;
  uploadArea.setAttribute("aria-busy", String(reading));
}

function showReading(fileName) {
  setReading(true);
  uploadProgress.removeAttribute("value"); // No value shows a "working" animation.
  uploadStatus.textContent = `Reading ${fileName}…`;
}

function clearDocument() {
  uploadError.hidden = true;
  documentDetails.hidden = true;
  textPreview.hidden = true;
  previewPages.replaceChildren();
}

function showPageProgress(pagesRead, pageCount) {
  uploadProgress.max = pageCount;
  uploadProgress.value = pagesRead;
}

function showError(message) {
  uploadStatus.textContent = "";
  uploadError.textContent = message;
  uploadError.hidden = false;
}

function showDocument(studyDocument) {
  const { fileName, pageCount, pages } = studyDocument;
  const unreadablePageCount = pages.filter((page) => countReadableCharacters(page.text) === 0).length;

  document.querySelector("#detail-file-name").textContent = fileName;
  document.querySelector("#detail-page-count").textContent = pageCount;
  document.querySelector("#detail-status").textContent =
    unreadablePageCount === 0
      ? "Text extracted from every page"
      : `Text extracted from ${pageCount - unreadablePageCount} of ${pageCount} pages. The rest are blank or images.`;

  uploadStatus.textContent = "Your PDF is ready.";
  documentDetails.hidden = false;

  previewPages.replaceChildren(...pages.map(createPagePreview));
  textPreview.hidden = false;
}

// Builds one expandable block. <details> opens and closes without any JavaScript.
function createPagePreview({ pageNumber, text }) {
  const details = document.createElement("details");
  details.open = pageNumber === 1;

  const summary = document.createElement("summary");
  summary.textContent = `PDF page ${pageNumber}`;

  const pageText = document.createElement("p");
  pageText.className = "page-text";
  pageText.textContent = text || "No readable text on this page.";

  details.append(summary, pageText);
  return details;
}
