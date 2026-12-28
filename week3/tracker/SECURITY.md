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

## Audit of 2026-12-28

Done with temporary fictional databases.

Confirmed:
- SQL uses `?` placeholders; only fixed text is added to statements.
- No unsafe HTML or script insertion was found, and no code that connects out.
- Every route that changes data refuses a request without the token, and
  unknown host names are refused. Hostile input caused no server errors.
- No database, export or `.env` file appears in Git history (by file name).
- Bulk deletion, restoring and single changes are transactions.

Fixed: three command-line crashes (a huge ID, year 0000, a week beyond the
calendar), an unreadable message for a damaged database, and missing ignore
rules for backups, spreadsheets, archives, logs and build folders.

Still open:
- **Python 3.10 reached the end of its support in October 2026**, and ships
  OpenSSL 1.1.1t and SQLite 3.40.1. The app makes no encrypted connections,
  but the Python version should be upgraded before packaging.
- **Libraries:** Pillow 12.3.0 has published vulnerabilities (used only for
  the command-line chart, on the app's own data); so do the installed pip and
  setuptools. Flask and the other web libraries had none listed.
- Any program or other Windows account on this computer can use the web
  version while it is running.
- The terminal running the web version shows addresses, including search words.
- There is no automatic backup and no database version number.

Encryption and sign-in: **turn on Windows device encryption** if your computer
offers it; it protects a lost or stolen computer at no cost. Encrypting the
database inside the app would need a new library and a password that, if lost,
loses the data. A password without encryption would not protect the file.
Neither is recommended now, and neither is added without approval.

## The desktop window

- It serves only its own window: a new secret each launch is traded once for a
  cookie, and other programs are refused. The secret is never in an address.
- The window keeps no history or cache after closing. The log holds error types
  and code locations (and a failing page's path), not error messages, search
  words or expense details.
- The installed folder uses python.org's signed runtime, checked against its
  published SHA-256, and looks for code only inside itself.
- Its program folder is writable by your Windows account, so other software
  running as you could change it.
- The unsigned `.exe` is blocked by Smart App Control; protections stay on.
- Demonstration and everyday data are separate files. Earlier expenses are not
  moved without approval.

## Before sharing the app more widely

Using the app from another device or over the internet needs a separate
security review first, covering at least sign-in, encrypted connections, a
production web server and protection of the database.

## Future imports and integrations

Not built. See the Security and Financial Privacy milestone in `tasks.md`.

Any automatic banking connection must use an official, authorised, read-only
data sharing mechanism. Before anything is built, the exact permissions and
what they mean for privacy are presented to the owner for approval.
