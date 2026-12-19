// resultsScreen.js: the score at the end of a quiz.
// Grades and a review of each answer arrive in Milestone 6; the full answer
// history is already kept in the quiz for them.

import { formatPercentage, getScore, restartQuiz } from "../quizEngine.js";
import { getSession, updateQuiz } from "../studySession.js";

const $ = (selector) => document.querySelector(selector);

const resultsSection = $('[data-screen="results"]');
const resultsEmpty = $("#results-empty");
const emptyTitle = $("#results-empty-title");
const emptyMessage = $("#results-empty-message");
const emptyLink = $("#results-empty-link");
const resultsArea = $("#results-area");
const message = $("#results-message");
const percentage = $("#results-percentage");
const total = $("#results-total");
const correct = $("#results-correct");
const incorrect = $("#results-incorrect");
const retryButton = $("#retry-quiz-button");

export function initialiseResultsScreen() {
  retryButton.addEventListener("click", () => {
    const { quiz } = getSession();
    if (quiz?.status === "complete") {
      // The same questions again, in a new order with the options shuffled.
      updateQuiz(restartQuiz(quiz));
      window.location.hash = "#quiz";
    }
  });
  document.addEventListener("flashcardschanged", () => {
    if (!resultsSection.hidden) {
      render();
    }
  });
}

// Called by main.js each time the screen is opened.
export function showResultsScreen() {
  render();
}

function render() {
  const { quiz } = getSession();

  if (!quiz) {
    showEmpty("No results yet", "Finish a quiz to see your score here.", { href: "#setup", text: "Set up a quiz" });
    return;
  }
  if (quiz.status !== "complete") {
    showEmpty("Quiz still in progress", "Answer the remaining questions to see your score.", { href: "#quiz", text: "Continue quiz" });
    return;
  }

  const score = getScore(quiz);
  resultsEmpty.hidden = true;
  resultsArea.hidden = false;
  total.textContent = score.total;
  correct.textContent = score.correct;
  incorrect.textContent = score.incorrect;
  percentage.textContent = formatPercentage(score.percentage);
  message.textContent = describeResult(score);
}

// A short message about the finished quiz. Grades (HD, D, C, P, N) come in Milestone 6.
export function describeResult({ correct, total }) {
  if (correct === total) {
    return `Quiz complete. Perfect score: you answered all ${total === 1 ? "1 question" : `${total} questions`} correctly!`;
  }
  if (correct === 0) {
    return `Quiz complete. No correct answers this time. Study the flashcards, then try again.`;
  }
  return `Quiz complete. You answered ${correct} of ${total} questions correctly.`;
}

function showEmpty(title, text, link) {
  resultsArea.hidden = true;
  resultsEmpty.hidden = false;
  emptyTitle.textContent = title;
  emptyMessage.textContent = text;
  emptyLink.href = link.href;
  emptyLink.textContent = link.text;
}
