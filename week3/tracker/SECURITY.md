# Security and financial privacy

This tracker observes and records spending. **It is not a payments
application and must never become one.**

## Permanent requirements

These apply to every change, and to anyone or anything working on the
project, including AI assistants.

1. Never request or store banking passwords, card numbers, CVVs, PINs or
   authentication codes.
2. Never request permission to start payments or move money.
3. Never access banking or Google accounts through browser automation or by
   collecting their passwords or session data (credential scraping).
4. Collect and store only what expense tracking needs.
5. Give every part of the app, and every integration, the least access that
   lets it do its job (the principle of least privilege).
6. Keep financial processing and storage on this computer wherever possible.
7. Never upload real financial data to AI services, GitHub, analytics
   platforms or any other outside service.
8. Never make the Flask application reachable from the internet, or from
   other devices, without a separate security review.

Changing any of these needs the owner's explicit approval.

## What the app stores

One SQLite file on this computer (`expenses.db`, or `demo_expenses.db` for
fictional demonstration data):

- for each expense: an ID, date, category, amount and optional description;
- for each week with a budget: the week's Monday and the budget.

There is no account, bank detail or balance. Descriptions are free text, so
never type passwords, card numbers or account numbers into them.

## Protections in place

- The web app listens on `127.0.0.1` only and accepts only that host name or
  `localhost`.
- Every change needs a secret token that only the app's own pages hold.
- Scripts, styles and fonts are stored in the project. The pages are not
  allowed to load anything from elsewhere, and there is no tracking.
- Descriptions are shown as plain text, and Flask's debugger is off.
- Git ignores database files and CSV files.
- Deleted expenses are removed for good after 5 days, and removed data is
  overwritten inside the database file (backups and copies are not affected).
- Demonstration mode opens only the demonstration database.

## Known limits

The app does not protect against these. Act on them yourself.

- **No sign-in.** Anyone using your computer account, or any program running
  on it, can read and change your expenses while the app is running. Stop it
  with Ctrl+C when you have finished, and lock your computer.
- **No encryption.** Anyone who can open the database file can read it. Use
  your operating system's device encryption if your computer offers it.
- **Browser history.** Search words and amounts are part of the page address,
  so your browser remembers them. If your browser syncs history to an online
  account, they are copied there. A browser profile without sync avoids this.
- **Cloud backup folders.** Keep the project outside OneDrive, Google Drive,
  Dropbox and similar folders, or the database will be uploaded.
- **AI assistants.** Do not ask one to open your real database or bank files,
  and do not paste their contents into a chat. Use demonstration data.
- **GitHub.** This repository is public. Ignore rules do not stop screenshots,
  copied text or forced additions, so check what you commit.
- **No automatic backup.** A deleted expense can be restored for 5 days only.
  Deleted expenses stay in the database file until then.

## Before sharing the app more widely

Using the app from another device or over the internet needs a separate
security review first, covering at least sign-in, encrypted connections, a
production web server and protection of the database.

## Future imports and integrations

Not built. See the Security and Financial Privacy milestone in `tasks.md`.

Any automatic banking connection must use an official, authorised, read-only
data sharing mechanism. Before anything is built, the exact permissions and
what they mean for privacy are presented to the owner for approval.
