// pdfReader.js: checks a PDF file and extracts its text, page by page.
// It knows nothing about the web page. It takes a file and returns data.

import { pdfLimits } from "./config.js";

// Addresses are worked out from this file's location, so they also work on GitHub Pages.
const pdfLibraryUrl = new URL("../lib/pdfjs/pdf.min.mjs", import.meta.url).href;
const pdfWorkerUrl = new URL("../lib/pdfjs/pdf.worker.min.mjs", import.meta.url).href;

// An error whose message is written for the user. Any other error is a surprise,
// so we can tell the two apart and never show confusing technical text.
export class PdfReadError extends Error {}

// Reads a PDF and returns:
//   { title, fileName, pageCount, pages: [{ pageNumber, text, lines }] }
// onProgress(pagesRead, pageCount) is called after each page.
// signal comes from an AbortController and lets the caller stop the work early.
export async function readPdf(file, { onProgress, signal }) {
  checkFileDetails(file);
  const fileBytes = await readFileBytes(file);
  checkPdfSignature(fileBytes);

  const pdfLibrary = await loadPdfLibrary();
  signal.throwIfAborted(); // Do not start PDF.js if the user has already cancelled.

  // "data" hands PDF.js bytes already in memory, so nothing is uploaded.
  const loadingTask = pdfLibrary.getDocument({ data: fileBytes });

  try {
    // Whichever finishes first wins: reading the document, or the user cancelling.
    const { pageCount, pages } = await Promise.race([
      extractDocument(loadingTask, onProgress),
      rejectWhenAborted(signal),
    ]);

    return {
      title: file.name.replace(/\.pdf$/i, ""),
      fileName: file.name,
      pageCount,
      pages,
    };
  } catch (error) {
    throw signal.aborted ? signal.reason : describePdfError(error, pdfLibrary);
  } finally {
    // "finally" runs on success, failure and cancelling, so PDF.js always stops
    // its worker and releases memory.
    // A problem while cleaning up should not hide the real result.
    await loadingTask.destroy().catch(() => {});
  }
}

// Counts letters and numbers in any language, ignoring spaces and punctuation.
export function countReadableCharacters(text) {
  return (text.match(/[\p{L}\p{N}]/gu) ?? []).length;
}

// ---------- Checks ----------

function checkFileDetails(file) {
  const looksLikePdf = /\.pdf$/i.test(file.name) || file.type === "application/pdf";

  if (!looksLikePdf) {
    throw new PdfReadError(`"${file.name}" is not a PDF. Please choose a file ending in .pdf.`);
  }
  if (file.size === 0) {
    throw new PdfReadError("This file is empty. Please choose another PDF.");
  }
  if (file.size > pdfLimits.maxFileSizeMb * 1024 * 1024) {
    throw new PdfReadError(`This file is too large. The limit is ${pdfLimits.maxFileSizeMb} MB.`);
  }
}

// Renaming a file to .pdf does not make it a PDF. Real ones contain "%PDF-"
// near the start, so we look for it in the first 1024 bytes.
function checkPdfSignature(fileBytes) {
  const fileStart = String.fromCharCode(...fileBytes.subarray(0, 1024));

  if (!fileStart.includes("%PDF-")) {
    throw new PdfReadError("This file is named as a PDF, but its contents are not a valid PDF.");
  }
}

function checkPageCount(pageCount) {
  if (pageCount > pdfLimits.maxPageCount) {
    throw new PdfReadError(
      `This PDF has ${pageCount} pages. The limit is ${pdfLimits.maxPageCount}, so try one chapter at a time.`
    );
  }
}

function checkReadableText(pages) {
  const allText = pages.map((page) => page.text).join("");

  if (countReadableCharacters(allText) < pdfLimits.minReadableCharacters) {
    throw new PdfReadError(
      "This PDF has little or no readable text. It may be blank, or a scan, which is a picture of the page. Try a PDF whose text you can select."
    );
  }
}

// ---------- Reading ----------

async function readFileBytes(file) {
  try {
    return new Uint8Array(await file.arrayBuffer());
  } catch {
    throw new PdfReadError("The file could not be opened. It may have been moved or deleted.");
  }
}

// Loads PDF.js the first time it is needed, which keeps the first page visit fast.
async function loadPdfLibrary() {
  try {
    const pdfLibrary = await import(pdfLibraryUrl);
    pdfLibrary.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;
    return pdfLibrary;
  } catch {
    throw new PdfReadError("The PDF reader could not be loaded. Check your connection, refresh the page and try again.");
  }
}

async function extractDocument(loadingTask, onProgress) {
  const pdfDocument = await loadingTask.promise;
  checkPageCount(pdfDocument.numPages);

  const pages = await extractPages(pdfDocument, onProgress);
  checkReadableText(pages);

  return { pageCount: pdfDocument.numPages, pages };
}

// A promise that never succeeds. It only fails, at the moment the user cancels.
function rejectWhenAborted(signal) {
  return new Promise((resolve, reject) => {
    signal.addEventListener("abort", () => reject(signal.reason), { once: true });
  });
}

async function extractPages(pdfDocument, onProgress) {
  const pages = [];

  // PDF.js counts pages from 1, not 0, so this is the page's position in the PDF.
  for (let pageNumber = 1; pageNumber <= pdfDocument.numPages; pageNumber++) {
    const page = await pdfDocument.getPage(pageNumber);
    const textContent = await page.getTextContent();

    pages.push({
      pageNumber,
      text: joinTextItems(textContent.items),
      lines: groupIntoLines(textContent.items),
    });
    page.cleanup();
    onProgress(pageNumber, pdfDocument.numPages);
  }

  return pages;
}

// PDF.js returns a page as many small pieces of text. "str" holds the characters,
// and "hasEOL" (end of line) says whether a new line follows the piece.
function joinTextItems(items) {
  return items
    .map((item) => item.str + (item.hasEOL ? "\n" : ""))
    .join("")
    .trim();
}

// The same pieces grouped into lines, keeping each line's layout:
//   { text, y, fontSize }
// "y" is the line's height above the bottom of the page, and fontSize is its
// largest letter height. textCleaner.js uses them to find paragraphs and headings.
// The "text" above is left untouched, so the original extraction is never lost.
function groupIntoLines(items) {
  const lines = [];
  let line = null;

  const finishLine = () => {
    if (line && line.text.trim()) {
      lines.push({ text: line.text.trim(), y: roundToTenth(line.y), fontSize: roundToTenth(line.fontSize) });
    }
    line = null;
  };

  for (const item of items) {
    // transform is PDF.js's position matrix; its sixth number is the vertical position.
    const y = item.transform?.[5] ?? 0;
    const size = Math.abs(item.height || item.transform?.[3] || 0);

    if (item.str.trim()) {
      // A big vertical jump means a new line, even if PDF.js did not mark one.
      // Small jumps, such as superscripts, stay on the same line.
      if (line && Math.abs(line.y - y) > Math.max(line.fontSize, size) * 0.6) {
        finishLine();
      }
      line ??= { text: "", y, fontSize: 0 };
      line.fontSize = Math.max(line.fontSize, size);
    }
    if (line) {
      line.text += item.str;
    }
    if (item.hasEOL) {
      finishLine();
    }
  }
  finishLine();
  return lines;
}

function roundToTenth(value) {
  return Math.round(value * 10) / 10;
}

// Turns an error from PDF.js into one the user can understand.
function describePdfError(error, pdfLibrary) {
  if (error instanceof PdfReadError) {
    return error;
  }
  if (error instanceof pdfLibrary.PasswordException) {
    return new PdfReadError("This PDF is password-protected. Please upload a copy without a password.");
  }
  if (error instanceof pdfLibrary.InvalidPDFException) {
    return new PdfReadError("This PDF is damaged and cannot be read. Try downloading or exporting it again.");
  }
  // "cause" keeps the original error so a developer can still investigate it.
  return new PdfReadError("Something went wrong while reading this PDF. Please try another file.", { cause: error });
}
