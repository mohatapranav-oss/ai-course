// quizSetupScreen.js: choosing the mode and length, and starting a quiz.

import { askToConfirm } from "../confirmDialog.js";
import { quizSettings } from "../config.js";
import { getQuestionBank, getTopicFingerprint } from "../deckQuestions.js";
import { canSaveHighScores, getHighScore } from "../highScores.js";
import { createQuiz, getScore } from "../quizEngine.js";
import { fitQuestionCount, parseQuestionCount } from "../quizLength.js";
import { getSession, updateQuiz } from "../studySession.js";
import { createUnlimitedQuiz, getStreak, isUnlimited } from "../unlimitedMode.js";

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
const lengthChoices = $("#length-choices");
const choiceGrid = $("#length-choice-grid");
const customChoice = $("#custom-choice");
const customArea = $("#custom-count-area");
const customInput = $("#custom-count");
const customError = $("#custom-count-error");
const limitMessage = $("#setup-limit-message");
const useMaxButton = $("#use-max-button");
const startButton = $("#start-quiz-button");
const unlimitedInfo = $("#unlimited-info");
const highScoreText = $("#setup-high-score");
const unlimitedRules = $("#setup-unlimited-rules");
const scoreNote = $("#setup-score-note");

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
    if (event.target.name === "quiz-mode") {
      hideError();
      renderMode();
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
    startStandardQuiz(getQuestionBank(getSession().flashcards).questions.length);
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

// Lets another screen choose the mode before opening this one.
export function selectQuizMode(mode) {
  form.elements["quiz-mode"].value = mode;
}

function isUnlimitedChosen() {
  return form.elements["quiz-mode"].value === "unlimited";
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
    resumeText.textContent = isUnlimited(quiz)
      ? `Unlimited Mode, with a current streak of ${getStreak(quiz)}. Starting a new quiz will end it.`
      : `You have answered ${answered} of ${total} questions. Starting a new quiz will end it.`;
  }
  renderMode();
}

// Unlimited Mode has no length to choose, so its rules and high score are shown instead.
function renderMode() {
  const unlimited = isUnlimitedChosen();
  lengthChoices.hidden = unlimited;
  unlimitedInfo.hidden = !unlimited;
  startButton.textContent = unlimited ? "Start Unlimited Mode" : "Start quiz";
  updateLimitMessage();
  if (!unlimited) {
    return;
  }
  const { flashcards } = getSession();
  const available = getQuestionBank(flashcards).questions.length;
  const best = getHighScore(getTopicFingerprint(flashcards));
  highScoreText.textContent = best === 0 ? "none yet" : `${best} of ${available}`;
  unlimitedRules.textContent =
    `Each correct answer adds one to your streak, and your first wrong answer ends the quiz. ` +
    `${available === 1 ? "The 1 available question is" : `All ${available} available questions are`} asked at most once, in a random order. ` +
    "Answer every one correctly to master the topic.";
  scoreNote.hidden = canSaveHighScores();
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
  if (chosen === "custom" || setupArea.hidden || isUnlimitedChosen()) {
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
  if (isUnlimitedChosen()) {
    startUnlimitedQuiz();
    return;
  }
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
  startStandardQuiz(count);
}

function startStandardQuiz(count) {
  // A quiz needs at least one question (the screen never offers fewer, but this
  // makes sure of it).
  if (count >= 1) {
    startQuiz((questions) => createQuiz(questions, count));
  }
}

function startUnlimitedQuiz() {
  startQuiz((questions, flashcards) => createUnlimitedQuiz(questions, getHighScore(getTopicFingerprint(flashcards))));
}

// "makeQuiz" is a function that creates the chosen kind of quiz. It is only called
// once the user has agreed to give up any quiz already under way.
async function startQuiz(makeQuiz) {
  const { flashcards, quiz } = getSession();
  if (getQuestionBank(flashcards).questions.length === 0) {
    return;
  }
  if (quiz?.status === "active") {
    const confirmed = await askToConfirm({
      title: "Start a new quiz?",
      message: isUnlimited(quiz)
        ? `Your current streak of ${getStreak(quiz)} will end. Your personal high score is kept.`
        : "The quiz you have not finished will end, and its answers will not be kept.",
      acceptLabel: "Start new quiz",
      cancelLabel: "Keep current quiz",
    });
    // The deck could have changed while the dialogue was open.
    if (!confirmed || getSession().flashcards !== flashcards) {
      return;
    }
  }
  updateQuiz(makeQuiz(getQuestionBank(flashcards).questions, flashcards));
  window.location.hash = "#quiz";
}
