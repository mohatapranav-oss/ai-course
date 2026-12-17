// config.js: values that control the app, kept together so they are easy to change.

export const pdfLimits = {
  maxFileSizeMb: 50,
  maxPageCount: 300,
  // Below this many letters and numbers, there is too little text to study from.
  // Scanned pages are pictures of text, so they usually contain none at all.
  minReadableCharacters: 50,
};
