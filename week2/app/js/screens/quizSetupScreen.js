// quizSetupScreen.js: choosing the quiz length and starting a quiz.

import { askToConfirm } from "../confirmDialog.js";
import { quizSettings } from "../config.js";
import { createQuestionBank } from "../questionBank.js";
import { createQuiz, getScore } from "../quizEngine.js";
import { fitQuestionCount, parseQuestionCount } from "../quizLength.js";
import { getSession, updateQuiz } from "../studySession.js";

const $ = (selector) => document.querySelector(selector);

const setupSection = $('[data-screen="setup"]');
const deckName = $("#setup-deck-name");
const setupEmpty = $("#setup-empty");
const emptyTitle = $("#setup-empty-title");
const emptyMessage = $("#setup-empty-message");
const emptyLink = $("#setup-empty-link");
const setupArea = $("#setup-area");
const resumeCard = $("#setup-resume");
const resumeText = $("#setup-resume-text");
const availableCount = $("#setup-available-count");
const availableText = $("#setup-available-text");
const excludedDetails = $("#setup-excluded");
const excludedSummary = $("#setup-excluded-summary");
const excludedList = $("#setup-excluded-list");
const form = $("#setup-form");
const choiceGrid = $("#length-choice-grid");
const customChoice = $("#custom-choice");
const customArea = $("#custom-count-area");
const customInput = $("#custom-count");
const customError = $("#custom-count-error");
const limitMessage = $("#setup-limit-message");
const useMaxButton = $("#use-max-button");

// Question banks already worked out, one per deck. A WeakMap forgets a deck's bank
// automatically once the deck itself is no longer used.
const banks = new WeakMap();

export function getQuestionBank(flashcards) {
  if (!banks.has(flashcards)) {
    banks.set(flashcards, createQuestionBank(flashcards));
  }
  return banks.get(flashcards);
}

export function initialiseQuizSetup() {
  // One choice for each preset length, added before "Custom".
  for (const count of quizSettings.questionCountChoices) {
    const label = document.createElement("label");
    label.className = "choice";
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "question-count";
    input.value = String(count);
    input.checked = count === quizSettings.questionCountChoices[0];
    const text = document.createElement("span");
    text.className = "choice-label";
    text.textContent = String(count);
    label.append(input, text);
    choiceGrid.insertBefore(label, customChoice);
  }

  form.addEventListener("change", (event) => {
    if (event.target.name === "question-count") {
      customArea.hidden = event.target.value !== "custom";
      hideError();
      updateLimitMessage();
    }
  });
  customInput.addEventListener("input", () => {
    hideError();
    hideLimitMessage();
  });
  form.addEventListener("submit", (event) => {
    // The form is never sent anywhere: JavaScript handles it instead.
    event.preventDefault();
    startFromForm();
  });
  useMaxButton.addEventListener("click", () => {
    startQuiz(getQuestionBank(getSession().flashcards).questions.length);
  });

  // New cards can arrive while this screen is open.
  document.addEventListener("flashcardschanged", () => {
    if (!setupSection.hidden) {
      render();
    }
  });
}

// Called by main.js each time the screen is opened.
export function showQuizSetup() {
  render();
}

// ---------- Drawing the screen ----------

function render() {
  const { studyDocument, flashcards, quiz } = getSession();
  deckName.textContent = studyDocument ? (studyDocument.isSample ? "Sample deck" : `From ${studyDocument.fileName}`) : "";

  if (flashcards.length === 0) {
    showEmpty(
      "No flashcards yet",
      studyDocument
        ? "There are no flashcards for this document yet. Go back to the home page and click Generate flashcards."
        : "Upload a PDF and generate flashcards, or try the sample deck. Quiz questions are made from your flashcards.",
      { href: "#home", text: "Back to home" }
    );
    return;
  }

  const bank = getQuestionBank(flashcards);
  if (bank.questions.length === 0) {
    showEmpty(
      "No quiz questions available",
      `None of the ${describeCards(flashcards.length)} had three reliable wrong answers, so FlashQuiz cannot make a fair quiz from this deck. You can still study the flashcards.`,
      { href: "#study", text: "Study flashcards" }
    );
    return;
  }

  setupEmpty.hidden = true;
  setupArea.hidden = false;
  availableCount.textContent = bank.questions.length;
  availableText.textContent = `${bank.questions.length === 1 ? "quiz question" : "quiz questions"} available from ${describeCards(flashcards.length)}.`;

  excludedDetails.hidden = bank.excluded.length === 0;
  excludedSummary.textContent = `${describeCards(bank.excluded.length)} left out of quizzes. Why?`;
  excludedList.replaceChildren(
    ...bank.excluded.map(({ question, reason }) => {
      const item = document.createElement("li");
      item.textContent = `${question} ${reason}.`;
      return item;
    })
  );

  resumeCard.hidden = quiz?.status !== "active";
  if (quiz?.status === "active") {
    const { answered, total } = getScore(quiz);
    resumeText.textContent = `You have answered ${answered} of ${total} questions. Starting a new quiz will end it.`;
  }
  updateLimitMessage();
}

function showEmpty(title, message, link) {
  setupArea.hidden = true;
  setupEmpty.hidden = false;
  emptyTitle.textContent = title;
  emptyMessage.textContent = message;
  emptyLink.href = link.href;
  emptyLink.textContent = link.text;
}

function describeCards(count) {
  return count === 1 ? "1 flashcard" : `${count} flashcards`;
}

// ---------- The chosen length ----------

// Returns { count } or { error } for the current choice.
function readChosenCount() {
  const choice = form.elements["question-count"].value;
  return choice === "custom" ? parseQuestionCount(customInput.value) : { count: Number(choice) };
}

// When a preset asks for more questions than exist, say so straight away.
function updateLimitMessage() {
  const chosen = form.elements["question-count"].value;
  if (chosen === "custom" || setupArea.hidden) {
    hideLimitMessage();
    return;
  }
  showLimitIfNeeded(Number(chosen));
}

// Returns true (and explains) when fewer questions exist than were requested.
function showLimitIfNeeded(requested) {
  const available = getQuestionBank(getSession().flashcards).questions.length;
  const { isLimited } = fitQuestionCount(requested, available);
  if (!isLimited) {
    hideLimitMessage();
    return false;
  }
  limitMessage.textContent =
    `This deck has ${available === 1 ? "only 1 quiz question" : `only ${available} quiz questions`}, so a ${requested}-question quiz is not possible. ` +
    "Each question is used at most once in a quiz.";
  limitMessage.hidden = false;
  useMaxButton.textContent = available === 1 ? "Start with 1 question" : `Start with all ${available} questions`;
  useMaxButton.hidden = false;
  return true;
}

function hideLimitMessage() {
  limitMessage.hidden = true;
  useMaxButton.hidden = true;
}

function showError(message) {
  customError.textContent = message;
  customError.hidden = false;
  customInput.setAttribute("aria-invalid", "true");
  customInput.focus();
}

function hideError() {
  customError.hidden = true;
  customInput.removeAttribute("aria-invalid");
}

// ---------- Starting ----------

function startFromForm() {
  const { count, error } = readChosenCount();
  if (error) {
    showError(error);
    return;
  }
  hideError();
  if (showLimitIfNeeded(count)) {
    useMaxButton.focus();
    return;
  }
  startQuiz(count);
}

async function startQuiz(count) {
  const { flashcards, quiz } = getSession();
  // A quiz needs at least one question (the screen never offers fewer, but this
  // makes sure of it).
  if (!(count >= 1) || getQuestionBank(flashcards).questions.length === 0) {
    return;
  }
  if (quiz?.status === "active") {
    const confirmed = await askToConfirm({
      title: "Start a new quiz?",
      message: "The quiz you have not finished will end, and its answers will not be kept.",
      acceptLabel: "Start new quiz",
      cancelLabel: "Keep current quiz",
    });
    // The deck could have changed while the dialogue was open.
    if (!confirmed || getSession().flashcards !== flashcards) {
      return;
    }
  }
  const bank = getQuestionBank(flashcards);
  updateQuiz(createQuiz(bank.questions, count));
  window.location.hash = "#quiz";
}
