# Financisto for iPhone and iPad

<img src="images/hero.png" width="100%" alt="Every account, every currency, in one place. Two iPhones rise from a dark leather cardholder in warm light, showing the Accounts screen with net worth and the Budgets screen.">

Financisto shows you what you have, where it goes, and how much is left to spend. Write down a coffee in seconds, snap a receipt, or say what you bought. You can even [ask Claude, ChatGPT or Gemini](#connect-claude-chatgpt-or-gemini-with-the-mcp-connector) about your spending. A little attention each day makes it easier to spend with care and save for what matters to you.

It is a rework of [**Financisto for Android**](https://github.com/dsolonenko/financisto), the open-source finance app by Denis Solonenko, and it opens your Android backups.

<a href="https://apps.apple.com/app/financisto/id6829963824"><img src="images/app-store-badge.svg" width="180" alt="Download on the App Store"></a>

Free to download. Needs iOS 26 or iPadOS 26, or later.

## Hand it the receipt

<img src="images/receipt.png" width="100%" alt="Illustration: a paper receipt from Corner Market for 31.00 is sorted into groceries 14.00, household 1.80 and gifts 15.20.">

Take a photo of a receipt, and Financisto fills in the shop, the date and the total, and sorts the items into your categories.

It reads bank statements too, as a PDF, a photo, or a CSV or QIF file. You check everything first, and nothing is saved until you say so.

## Or just say it

> "Twelve pounds for lunch, from my wallet."

Say it in your own words while you are still at the counter. Financisto fills in the transaction, and you check it and save.

## Connect Claude, ChatGPT or Gemini with the MCP connector

Financisto has its own MCP connector, so the AI assistant you already use can work with your accounts, transactions, budgets and reports. MCP is the common way to link AI apps with other services. You don't need to export files or copy numbers into a chat.

Ask about your spending:

> "How much did I spend on eating out this month, compared with last month?"

> "Am I on track with my grocery budget?"

Or have the assistant do the typing:

> "Add yesterday's taxi, 18 euros, from my euro account."

> "Here is a spreadsheet of my old expenses. Add them to Financisto."

### How to connect

1. In your assistant's settings, add a custom connector (some apps call it an MCP server) with this address:

   ```
   https://mcp.financisto.app/mcp
   ```

2. Sign in with the Apple or Google account you use in Financisto.
3. Choose what the assistant may do, then ask your first question.

In Claude Code, run this command, then type `/mcp` to sign in:

```
claude mcp add --transport http financisto https://mcp.financisto.app/mcp
```

It works with Claude, Claude Code, ChatGPT and the Gemini app for Mac. Other assistants that support MCP may work too.

### You stay in control

An assistant can only read your records unless you also allow it to add, edit, import and delete them. What it reads is shared with the company behind that assistant, so connect only the ones you trust.

## On all your devices, with nothing to set up

There is no Dropbox or Google Drive to connect. Sign in with Apple or Google, and your iPhone and iPad stay up to date with each other. You can keep adding transactions offline, and they sync when you are back online. On a new phone, sign in and your records are there.

Some features may depend on your account or plan. The app shows what is available to you.

## What you know from Android, and what changed

Every item on the [original feature list](https://github.com/dsolonenko/financisto#features) has its place here.

| Financisto for Android | On iPhone and iPad |
| :--- | :--- |
| Multiple accounts and currencies | Bank accounts, cards, cash, loans and more, each in its own currency, with your net worth at the top |
| Home currency and exchange rates | Totals in your home currency, with your own rates when you want them |
| Transfers with downloadable rates | Transfers between accounts, with market rates updated for you |
| Scheduled and recurring transactions | Rent and subscriptions enter themselves, and templates keep frequent purchases a tap away |
| Split transactions | One payment across several categories |
| Categories with custom attributes | Categories and subcategories arranged your way, with extra details you define |
| Recurring budgets | Budgets by category, project or account, once or repeating |
| Projects and payees | Projects, payees and locations, so you can see what a holiday really cost |
| Filtering and reporting | Bar and pie charts by category, payee, project, location or period; tap a number to see what is behind it |
| Dropbox and Google Drive backup | **New:** built-in sync between your devices |
| Automatic daily backups | **New:** changes sync as you make them, and you can save a backup file at any time |
| QIF and CSV import and export | Import from QIF and CSV, export to CSV |

The app speaks English and 19 more languages, and you can [help translate it](#help-translate-financisto).

### Bring your Android history with you

Backups from Financisto for Android are fully supported: your accounts, transactions, categories, budgets, payees and projects come with you.

1. On your Android phone, make a backup in Financisto.
2. Copy the `.backup` file to your iPhone or iPad, for example to the Files app.
3. In the new app, open **Settings**, tap **Import Backup** and choose the file.

> [!IMPORTANT]
> Importing a backup replaces the data already in your account, so do it before you add new transactions.

## Your money is your business

- Your records are never sold, shared for advertising, or used to profile you.
- There is no tracking. Usage data and crash reports are sent only if you agree.
- You can delete your account in the app, and the copy on our server goes with it.

The [Privacy Policy](https://financisto.app/privacy) has the details.

## Start your ledger

Download the app, sign in, then import your Android backup or add your first account.

<a href="https://apps.apple.com/app/financisto/id6829963824"><img src="images/app-store-badge.svg" width="180" alt="Download on the App Store"></a>

<details>
<summary>See the full screenshots</summary>
<br>
<img src="images/accounts.png" width="24%" alt="Accounts: net worth above a list of accounts in dollars, euros and pounds"> <img src="images/transactions.png" width="24%" alt="Transactions: coffee, transfers, rent and salary, each with a running balance"> <img src="images/budgets.png" width="24%" alt="Budgets: what is spent and what is left for fun, eating out and groceries"> <img src="images/report.png" width="24%" alt="Report by category: income and spending on home, food, shopping and travel">
</details>

Questions and ideas are welcome at [support@financisto.app](mailto:support@financisto.app), and there is more help on the [support page](https://financisto.app/support). With thanks to Denis Solonenko and everyone who contributed to the original Financisto.

## Help translate Financisto

The text of the app, in every language it ships, is in this repo. Anyone can correct a translation or add a language, and accepted changes go into the app. Most of the text starts as a machine draft, so you may well find mistakes. Please fix them.

You don't need to be a programmer: most fixes change one line, and you can make them in the GitHub web editor. [CONTRIBUTING.md](CONTRIBUTING.md) shows how.

| Path | What it is |
| :--- | :--- |
| [`source/`](source) | The English text, with notes for translators. Generated from the app, so don't edit it |
| [`translations/<language>/`](translations) | The translations, in files named like those in `source/` |
| [`glossary/<language>.json`](glossary) | Each language's style and finance terms |
| [`languages.json`](languages.json) | Each language's code, names and plural forms |
| [`tools/`](tools) | Python tools, run with [uv](https://docs.astral.sh/uv/) |

To check your change:

```bash
uv run tools/validate.py
```

### Licence

The [MIT licence](LICENSE) covers the app text and translations (`source/`, `translations/`, `glossary/`, `languages.json`), and the tools and their tests (`tools/`, `tests/`).

It doesn't cover the images in `images/`, the Financisto name and logo, or the app itself, whose code isn't here.

<sub>Apple, the Apple logo, iPhone and iPad are trademarks of Apple Inc. App Store is a service mark of Apple Inc.</sub>
