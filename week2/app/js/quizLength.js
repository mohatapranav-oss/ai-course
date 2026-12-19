// quizLength.js: checks the number of questions the user asks for.

// Reads the "Custom" box. Returns { count } for a valid whole number, or { error }
// with a message explaining what is wrong. Only digits are accepted, so "1e3",
// "+5", "5.0" and " " are all rejected rather than guessed at.
export function parseQuestionCount(text) {
  const value = String(text ?? "").trim();
  if (value === "") {
    return { error: "Enter the number of questions you want." };
  }
  if (/^-\s*\d/.test(value)) {
    return { error: "The number of questions cannot be negative." };
  }
  if (/^\d*[.,]\d+$/.test(value)) {
    return { error: "Enter a whole number, without decimals." };
  }
  if (!/^\d+$/.test(value)) {
    return { error: "Enter the number using digits only, for example 15." };
  }
  const count = Number(value);
  if (count === 0) {
    return { error: "Choose at least 1 question." };
  }
  return { count };
}

// Compares a valid request with the questions available.
// Returns { count, isLimited }: isLimited is true when fewer questions exist than
// were asked for, so the screen can explain and offer the maximum instead.
export function fitQuestionCount(requested, available) {
  return requested > available ? { count: available, isLimited: true } : { count: requested, isLimited: false };
}
