// confirmDialog.js: asks the user to confirm before something is lost.

const dialog = document.querySelector("#confirm-dialog");
const dialogTitle = document.querySelector("#confirm-title");
const dialogMessage = document.querySelector("#confirm-message");
const acceptButton = document.querySelector("#confirm-accept");
const cancelButton = document.querySelector("#confirm-cancel");

// Opens the dialogue and returns a promise: true if confirmed, otherwise false.
// The safe choice (cancelLabel) comes first, so it receives focus.
export function askToConfirm({ title, message, acceptLabel, cancelLabel = "Keep PDF" }) {
  dialogTitle.textContent = title;
  dialogMessage.textContent = message;
  acceptButton.textContent = acceptLabel;
  cancelButton.textContent = cancelLabel;

  return new Promise((resolve) => {
    // Forget the last answer. Pressing Escape then counts as "no".
    dialog.returnValue = "";
    acceptButton.onclick = () => dialog.close("accept");
    cancelButton.onclick = () => dialog.close("cancel");
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "accept"), { once: true });

    // showModal() also blocks the rest of the page and returns focus afterwards.
    dialog.showModal();
  });
}
