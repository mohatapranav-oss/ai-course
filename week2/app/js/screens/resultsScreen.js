// resultsScreen.js: the results dashboard and the question-by-question review.
// A standard quiz gets a grade; an unlimited quiz gets a streak and no grade.
//
// It only draws. The grade comes from grading.js, the answers from the quiz
// engine's answer history, the streak from unlimitedMode.js, and study changes from
// studyProgress.js.

import { getTopicFingerprint } from "../deckQuestions.js";
import { buildReview, filterReview, getIncorrectCardIds, gradeQuiz } from "../grading.js";
import { canSaveHighScores, getHighScore } from "../highScores.js";
import { formatPercentage, restartQuiz } from "../quizEngine.js";
import { reviseCards, showFullDeck } from "../studyProgress.js";
import { getSession, updateQuiz, updateStudy } from "../studySession.js";
import { getUnlimitedResult, isUnlimited, masteryMessage, restartUnlimitedQuiz } from "../unlimitedMode.js";
import { describePages } from "./flashcardPreview.js";
import { selectQuizMode } from "./quizSetupScreen.js";

const $ = (selector) => document.querySelector(selector);

const resultsSection = $('[data-screen="results"]');
const resultsEmpty = $("#results-empty");
const emptyTitle = $("#results-empty-title");
const emptyMessage = $("#results-empty-message");
const emptyLink = $("#results-empty-link");
const resultsArea = $("#results-area");
const resultsCard = $("#results-card");
const scoreRing = $("#score-ring");
const percentageText = $("#results-percentage");
const gradeCode = $("#results-grade-code");
const gradeName = $("#results-grade-name");
const message = $("#results-message");
const totalText = $("#results-total");
const correctText = $("#results-correct");
const incorrectText = $("#results-incorrect");
const scaleText = $("#grade-scale-text");
const gradeMarker = $("#grade-marker");
const retryButton = $("#retry-quiz-button");
const reviseButton = $("#revise-incorrect-button");
const fullDeckButton = $("#full-deck-study-button");
const filterButtons = [...document.querySelectorAll(".review-filters button")];
const reviewEmpty = $("#review-empty");
const reviewList = $("#review-list");
const unlimitedArea = $("#unlimited-results");
const unlimitedCard = $("#unlimited-card");
const unlimitedTitle = $("#unlimited-title");
const unlimitedText = $("#unlimited-text");
const scoreMessage = $("#unlimited-score-message");
const scoreNote = $("#unlimited-score-note");
const masteredStat = $("#unlimited-mastered-stat");
const masteredText = $("#unlimited-mastered");
const finalStreakText = $("#unlimited-final-streak");
const bestText = $("#unlimited-best");
const leftStat = $("#unlimited-left-stat");
const leftText = $("#unlimited-left");
const reviseMissedButton = $("#revise-missed-button");
const missedCard = $("#missed-card");
const missedQuestion = $("#missed-question");

const filterLabels = { all: "All", correct: "✓ Correct", incorrect: "✗ Incorrect" };
const emptyFilterMessages = {
  correct: "No questions were answered correctly in this quiz.",
  incorrect: "No questions were answered incorrectly. Well done!",
};

// Which answers the review shows. Display only, so it is not saved.
let currentFilter = "all";
// Identifies the quiz drawn last time, to reset the filter for a new result.
let drawnQuizKey = null;

export function initialiseResultsScreen() {
  for (const button of [retryButton, $("#retry-unlimited-button")]) {
    button.addEventListener("click", retry);
  }

  // Marks the flashcards behind wrong answers "Needs revision" and opens a revision
  // round of just those cards. Marks on other cards are kept.
  for (const button of [reviseButton, reviseMissedButton]) {
    button.addEventListener("click", reviseIncorrect);
  }

  // The whole deck, leaving any revision round. Marks and order are kept.
  for (const button of [fullDeckButton, $("#unlimited-study-button")]) {
    button.addEventListener("click", studyFullDeck);
  }

  $("#standard-quiz-button").addEventListener("click", () => {
    selectQuizMode("standard");
    window.location.hash = "#setup";
  });

  for (const button of filterButtons) {
    button.addEventListener("click", () => {
      currentFilter = button.dataset.filter;
      render();
    });
  }

  document.addEventListener("flashcardschanged", () => {
    if (!resultsSection.hidden) {
      render();
    }
  });
}

// ---------- Actions ----------

function retry() {
  const { quiz, flashcards } = getSession();
  if (quiz?.status === "complete") {
    // The same questions again, in a new order with the options shuffled.
    updateQuiz(isUnlimited(quiz) ? restartUnlimitedQuiz(quiz, getHighScore(getTopicFingerprint(flashcards))) : restartQuiz(quiz));
    window.location.hash = "#quiz";
  }
}

function reviseIncorrect() {
  const { quiz, study } = getSession();
  const cardIds = quiz?.status === "complete" ? getIncorrectCardIds(quiz) : [];
  if (study && cardIds.length > 0) {
    updateStudy(reviseCards(study, cardIds));
    window.location.hash = "#study";
  }
}

function studyFullDeck() {
  const { study } = getSession();
  if (study) {
    updateStudy(showFullDeck(study));
  }
  window.location.hash = "#study";
}

// Called by main.js each time the screen is opened.
export function showResultsScreen() {
  render();
}

// ---------- Drawing the screen ----------
// Questions and answers come from a PDF, so they are only ever set with textContent.

function render() {
  const { quiz, flashcards } = getSession();
  const unlimitedResult = getUnlimitedResult(quiz);
  if (unlimitedResult) {
    clearReview();
    resultsEmpty.hidden = true;
    resultsArea.hidden = true;
    unlimitedArea.hidden = false;
    renderUnlimited(unlimitedResult, getHighScore(getTopicFingerprint(flashcards)));
    return;
  }
  unlimitedArea.hidden = true;
  missedQuestion.replaceChildren();

  const result = gradeQuiz(quiz);

  // Only a finished quiz gets a grade. An unfinished one is never graded, and an
  // abandoned quiz is not kept at all (see studySession.js).
  if (!result) {
    if (quiz?.status === "active") {
      const text = isUnlimited(quiz)
        ? "Your streak is still going. Your result appears when it ends."
        : "Answer the remaining questions to see your grade.";
      showEmpty("Quiz still in progress", text, { href: "#quiz", text: "Continue quiz" });
    } else {
      showEmpty("No results yet", "Finish a quiz to see your grade here.", { href: "#setup", text: "Set up a quiz" });
    }
    return;
  }

  const quizKey = `${quiz.startedAt} ${quiz.attempt}`;
  if (drawnQuizKey !== quizKey) {
    drawnQuizKey = quizKey;
    currentFilter = "all";
  }

  resultsEmpty.hidden = true;
  resultsArea.hidden = false;
  renderSummary(result);
  renderReview(quiz);
}

function renderSummary(result) {
  const { grade, percentage, total, correct, incorrect } = result;
  resultsCard.dataset.grade = grade.code;
  percentageText.textContent = formatPercentage(percentage);
  gradeCode.textContent = grade.code;
  gradeName.textContent = grade.name;
  message.textContent = grade.message;
  totalText.textContent = total;
  correctText.textContent = correct;
  incorrectText.textContent = incorrect;

  // The ring and the marker on the grade scale are drawn by CSS from these values.
  // Setting a CSS variable from JavaScript is allowed by the Content Security Policy.
  scoreRing.style.setProperty("--score", String(percentage));
  gradeMarker.style.setProperty("--score", String(percentage));
  scaleText.textContent = `Your score of ${formatPercentage(percentage)} is in the ${grade.name} (${grade.code}) band.`;

  reviseButton.disabled = incorrect === 0;
  reviseButton.title = incorrect === 0 ? "Every answer was correct" : "";
}

function renderReview(quiz) {
  const review = buildReview(quiz);
  const counts = {
    all: review.length,
    correct: filterReview(review, "correct").length,
    incorrect: filterReview(review, "incorrect").length,
  };
  for (const button of filterButtons) {
    const filter = button.dataset.filter;
    button.textContent = `${filterLabels[filter]} (${counts[filter]})`;
    button.setAttribute("aria-pressed", String(filter === currentFilter));
  }

  const shown = filterReview(review, currentFilter);
  reviewList.replaceChildren(...shown.map((item) => createReviewItem(item)));
  reviewEmpty.hidden = shown.length > 0;
  reviewEmpty.textContent = shown.length > 0 ? "" : emptyFilterMessages[currentFilter];
}

function renderUnlimited(result, highScore) {
  const { streak, total, remaining, isMastered, missed } = result;
  unlimitedCard.dataset.outcome = isMastered ? "mastered" : "ended";
  unlimitedTitle.textContent = isMastered ? masteryMessage : `Your streak ended at ${streak}`;
  unlimitedText.textContent = isMastered
    ? `You answered ${total === 1 ? "the only available quiz question" : `all ${total} available quiz questions`} correctly in a row. ` +
      "This covers the questions FlashQuiz could make from this deck, which may not include every idea in the document."
    : streak === 0
      ? "The first answer was incorrect, so the quiz ended straight away. Revise the flashcard below and try again."
      : `You answered ${streak === 1 ? "1 question" : `${streak} questions`} correctly before your first mistake.`;

  scoreMessage.textContent = describeHighScore(result);
  scoreMessage.classList.toggle("is-new", result.isNewHighScore);
  scoreNote.hidden = canSaveHighScores();

  masteredText.textContent = total;
  finalStreakText.textContent = streak;
  bestText.textContent = highScore;
  leftText.textContent = remaining;
  masteredStat.hidden = !isMastered;
  leftStat.hidden = isMastered;

  reviseMissedButton.hidden = !missed;
  missedCard.hidden = !missed;
  missedQuestion.replaceChildren(...(missed ? [createReviewItem(missed, "div")] : []));
}

function describeHighScore({ streak, isNewHighScore, highScoreAtStart }) {
  if (isNewHighScore) {
    return highScoreAtStart === 0
      ? `★ New personal high score: ${streak}. This is your first for this topic.`
      : `★ New personal high score: ${streak}. Your previous best was ${highScoreAtStart}.`;
  }
  if (highScoreAtStart === 0) {
    return "No new high score this time.";
  }
  return streak === highScoreAtStart
    ? `No new high score this time. You equalled your best of ${highScoreAtStart}.`
    : `No new high score this time. Your best is still ${highScoreAtStart}.`;
}

function createReviewItem(item, tagName = "li") {
  const entry = document.createElement(tagName);
  entry.className = `review-item ${item.isCorrect ? "is-correct" : "is-incorrect"}`;

  const status = document.createElement("p");
  status.className = "review-status";
  status.textContent = item.isCorrect ? "✓ Correct" : "✗ Incorrect";

  const question = document.createElement("h3");
  question.className = "review-question";
  question.textContent = `${item.number}. ${item.question}`;

  const answers = document.createElement("dl");
  answers.className = "review-answers";
  answers.append(...createPair("Your answer", item.selectedAnswer), ...createPair("Correct answer", item.correctAnswer));

  const source = document.createElement("details");
  source.className = "review-source";
  const summary = document.createElement("summary");
  summary.textContent = `Source text (${describePages(item)})`;
  const sourceText = document.createElement("p");
  sourceText.className = "source-text";
  sourceText.textContent = item.sourceText;
  source.append(summary, sourceText);

  entry.append(status, question, answers, source);
  return entry;
}

function createPair(label, value) {
  const term = document.createElement("dt");
  term.textContent = label;
  const description = document.createElement("dd");
  description.textContent = value;
  return [term, description];
}

// Removes the last standard quiz's review, so no old question stays in the page.
function clearReview() {
  drawnQuizKey = null;
  reviewList.replaceChildren();
}

function showEmpty(title, text, link) {
  clearReview();
  resultsArea.hidden = true;
  resultsEmpty.hidden = false;
  emptyTitle.textContent = title;
  emptyMessage.textContent = text;
  emptyLink.href = link.href;
  emptyLink.textContent = link.text;
}
