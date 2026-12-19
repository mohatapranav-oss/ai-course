// homeScreen.js: uploading, replacing and removing a PDF on the home screen.

import { askToConfirm } from "../confirmDialog.js";
import { countReadableCharacters, PdfReadError, readPdf } from "../pdfReader.js";
import { createSampleFlashcards, sampleDocument } from "../sampleDeck.js";
import { clearSession, getSession, setFlashcards, startSession } from "../studySession.js";
import { resetFlashcardPreview, showFlashcardPreview, showReadyMadeCards } from "./flashcardPreview.js";

// The elements this screen uses, found once by their id in index.html.
const uploadArea = document.querySelector("#upload-area");
const uploadHint = document.querySelector("#upload-hint");
const fileInput = document.querySelector("#file-input");
const chooseButton = document.querySelector("#choose-button");
const cancelButton = document.querySelector("#cancel-button");
const replaceButton = document.querySelector("#replace-button");
const removeButton = document.querySelector("#remove-button");
const sampleButton = document.querySelector("#sample-button");
const uploadStatus = document.querySelector("#upload-status");
const uploadProgress = document.querySelector("#upload-progress");
const uploadError = document.querySelector("#upload-error");
const documentDetails = document.querySelector("#document-details");
const detailFileName = document.querySelector("#detail-file-name");
const detailPageCount = document.querySelector("#detail-page-count");
const detailStatus = document.querySelector("#detail-status");
const textPreview = document.querySelector("#text-preview");
const previewPages = document.querySelector("#preview-pages");

const uploadButtons = [chooseButton, cancelButton, replaceButton, removeButton, sampleButton];

// Which buttons are visible in each state of the upload card.
const buttonsByState = {
  empty: [chooseButton, sampleButton],
  reading: [cancelButton, replaceButton],
  ready: [replaceButton, removeButton],
};

// The "stop" control for the extraction in progress, or null when there is none.
let currentReading = null;

export function initialiseHomeScreen() {
  // The real file input is hidden because browsers limit how it can be styled.
  chooseButton.addEventListener("click", () => fileInput.click());
  replaceButton.addEventListener("click", () => fileInput.click());
  cancelButton.addEventListener("click", resetUpload);
  removeButton.addEventListener("click", removeDocument);
  sampleButton.addEventListener("click", openSampleDeck);

  fileInput.addEventListener("change", () => {
    const files = Array.from(fileInput.files);
    // Without this reset, choosing the same file twice would not fire "change".
    fileInput.value = "";
    handleFiles(files);
  });

  initialiseDragAndDrop();
}

function initialiseDragAndDrop() {
  // Browsers normally open a dropped file in place of the website.
  // Cancelling that everywhere protects users who miss the upload area.
  window.addEventListener("dragover", (event) => event.preventDefault());
  window.addEventListener("drop", (event) => event.preventDefault());

  uploadArea.addEventListener("dragover", () => {
    uploadArea.classList.add("is-dragging");
  });

  uploadArea.addEventListener("dragleave", (event) => {
    // Ignore moves between items inside the area, which would cause flickering.
    if (!uploadArea.contains(event.relatedTarget)) {
      uploadArea.classList.remove("is-dragging");
    }
  });

  uploadArea.addEventListener("drop", (event) => {
    uploadArea.classList.remove("is-dragging");
    handleFiles(Array.from(event.dataTransfer.files));
  });
}

// ---------- Actions ----------

// Handles a first upload and a replacement, from the file picker or a drop.
async function handleFiles(files) {
  // No files means the user closed the picker, or dropped something that is not a file.
  if (files.length === 0 || !(await confirmLosingProgress("Replace this PDF?", "Replace PDF"))) {
    return;
  }

  // Clear the old document first, so it never appears beside the new one or an error.
  resetUpload();

  if (files.length > 1) {
    showError("Please upload one PDF at a time.");
    return;
  }

  // Each extraction has its own controller, so stopping one cannot affect another.
  const reading = new AbortController();
  currentReading = reading;
  showReading(files[0].name);

  try {
    const studyDocument = await readPdf(files[0], {
      signal: reading.signal,
      onProgress: (pagesRead, pageCount) => {
        if (!reading.signal.aborted) {
          showPageProgress(pagesRead, pageCount);
        }
      },
    });

    // Time passed during "await". If the user cancelled, removed or replaced this
    // PDF meanwhile, its result is out of date and must be ignored.
    if (reading.signal.aborted) {
      return;
    }
    currentReading = null;
    startSession(studyDocument);
    showDocument(studyDocument);
    showFlashcardPreview(studyDocument);
  } catch (error) {
    if (reading.signal.aborted) {
      return;
    }
    // Unexpected problems are logged for developers and kept simple for users.
    if (!(error instanceof PdfReadError) || error.cause) {
      console.error(error);
    }
    resetUpload();
    showError(error instanceof PdfReadError ? error.message : "Something went wrong. Please try again.");
  }
}

// Opens the ready-made sample deck in place of a PDF. It has no Generate step.
async function openSampleDeck() {
  if (!(await confirmLosingProgress("Open the sample deck?", "Open sample deck"))) {
    return;
  }
  resetUpload();
  const cards = createSampleFlashcards();
  startSession(sampleDocument);
  setFlashcards(cards);
  showDocument(sampleDocument);
  showReadyMadeCards(cards, { status: `${cards.length} flashcards in the sample deck.` });
}

// After a page refresh, shows the deck that studySession.js restored from storage.
export function showRestoredSession() {
  const { studyDocument, flashcards } = getSession();
  if (!studyDocument) {
    return;
  }
  showDocument(studyDocument);
  if (studyDocument.isSample) {
    showReadyMadeCards(flashcards, { status: `${flashcards.length} flashcards in the sample deck.` });
  } else {
    showReadyMadeCards(flashcards, {
      status: `${flashcards.length === 1 ? "1 flashcard" : `${flashcards.length} flashcards`} restored after refreshing the page.`,
      message:
        "Your flashcards and study progress were kept, but not the PDF itself. To generate the cards again or see the extracted text, upload the PDF again.",
    });
  }
}

async function removeDocument() {
  if (await confirmLosingProgress("Remove this PDF?", "Remove PDF")) {
    resetUpload();
  }
}

// Returns true when it is safe to continue. Only asks if there is something to lose.
async function confirmLosingProgress(title, acceptLabel) {
  if (!getSession().hasProgress) {
    return true;
  }
  return askToConfirm({
    title,
    message: "Your flashcards, study progress and quiz progress for this deck will be lost. Your high scores will be kept.",
    acceptLabel,
  });
}

// Stops any extraction or generation, forgets the document and its flashcards,
// and restores the original upload card.
function resetUpload() {
  currentReading?.abort();
  currentReading = null;
  clearSession();
  resetFlashcardPreview();
  replaceButton.textContent = "Replace PDF";
  removeButton.textContent = "Remove PDF";

  uploadStatus.textContent = "";
  uploadError.textContent = "";
  uploadError.hidden = true;
  uploadProgress.removeAttribute("value");
  uploadProgress.removeAttribute("max");

  // Empty the elements as well as hiding them, so no old text stays in the page.
  detailFileName.textContent = "";
  detailPageCount.textContent = "";
  detailStatus.textContent = "";
  documentDetails.hidden = true;
  previewPages.replaceChildren();
  textPreview.hidden = true;

  showUploadState("empty");
}

// ---------- Updating the page ----------
// textContent is used throughout, never innerHTML. It treats text from a PDF
// as plain characters, so a malicious file cannot add code to the page.

function showUploadState(stateName) {
  const visibleButtons = buttonsByState[stateName];
  const focusedElement = document.activeElement;

  for (const button of uploadButtons) {
    button.hidden = !visibleButtons.includes(button);
  }
  // Hiding a focused button would leave keyboard users lost at the top of the page.
  if (uploadButtons.includes(focusedElement) && focusedElement.hidden) {
    visibleButtons[0].focus();
  }

  uploadHint.textContent =
    stateName === "empty" ? "Drag and drop your PDF here" : "Drop another PDF here to replace this one";
  uploadProgress.hidden = stateName !== "reading";
  uploadArea.setAttribute("aria-busy", String(stateName === "reading"));
}

function showReading(fileName) {
  uploadStatus.textContent = `Reading ${fileName}…`;
  showUploadState("reading");
}

function showPageProgress(pagesRead, pageCount) {
  uploadProgress.max = pageCount;
  uploadProgress.value = pagesRead;
}

function showError(message) {
  uploadError.textContent = message;
  uploadError.hidden = false;
}

// Shows the document's details and extracted text. The flashcard panel is filled
// in separately, because it differs for a new PDF, the sample and a restored deck.
function showDocument(studyDocument) {
  const { fileName, pageCount, pages, isSample, isRestored } = studyDocument;
  const unreadablePageCount = pages.filter((page) => countReadableCharacters(page.text) === 0).length;

  detailFileName.textContent = fileName;
  detailPageCount.textContent = pageCount;
  if (isSample) {
    detailStatus.textContent = "Ready-made cards about engineering basics";
  } else if (isRestored) {
    detailStatus.textContent = "Flashcards restored after refreshing the page";
  } else {
    detailStatus.textContent =
      unreadablePageCount === 0
        ? "Text extracted from every page"
        : `Text extracted from ${pageCount - unreadablePageCount} of ${pageCount} pages. The rest are blank or images.`;
  }

  uploadStatus.textContent = isSample
    ? "The sample deck is open."
    : isRestored
      ? "Your flashcards are ready to study."
      : "Your PDF is ready.";
  replaceButton.textContent = isSample ? "Upload a PDF instead" : "Replace PDF";
  removeButton.textContent = isSample ? "Close sample deck" : "Remove PDF";
  documentDetails.hidden = false;

  // A restored PDF has no saved text, so there is nothing to preview.
  previewPages.replaceChildren(...pages.map(createPagePreview));
  textPreview.hidden = pages.length === 0;

  showUploadState("ready");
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
