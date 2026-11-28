<h1 align="center">EndpointFinder</h1>

<p align="center">
  Scans a website's JavaScript for exposed API keys, tokens, credentials and endpoints.
</p>

<p align="center">
  <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/Python-326C98?style=flat-square&amp;logo=python&amp;logoColor=white"></a>
  <a href="https://requests.readthedocs.io/"><img alt="Requests" src="https://img.shields.io/badge/Requests-2C2D72?style=flat-square"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-555555?style=flat-square"></a>
</p>

<p align="center">
  <a href="#what-it-is">What it is</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#usage">Run it</a> ·
  <a href="#keyword-lists">Keyword lists</a> ·
  <a href="#known-limitations">Limitations</a>
</p>

---

## What it is

Front-end JavaScript is delivered to every visitor, so any secret bundled into it is effectively public. EndpointFinder automates the first step of checking for that: given a URL, it finds every `.js` file the page references, downloads each one, and searches it for 78 keywords associated with secrets (`api_key`, `client_secret`, `aws_secret_access_key`, `DATABASE_URL`, `-----BEGIN PRIVATE KEY-----`, and so on). Each hit is printed with its file, position and surrounding code, with the match underlined.

> **Authorized use only.** Run this against sites you own or have written permission to test (your own projects, a bug bounty programme's in-scope assets, a CTF). It only sends ordinary GET requests for files any browser would download, but scanning someone else's site for secrets without permission can still violate terms of service or the law.

### Threat model

- **Defends against:** credentials and internal endpoints accidentally shipped in client-side bundles, such as a hard-coded API key, a database URL left in a config object, or a private key pasted into a build.
- **Assumes:** the secrets are present in plain text in JavaScript the page links to directly.
- **Does not cover:** scripts loaded dynamically at runtime, minified code that splits a key across variables, server-side secrets, or verifying whether a found key is live. A hit means "a human should look at this," not "this is a leak."

## How it works

```
URL ──► get_js()  ──► list of .js URLs ──► check_js() ──► matches ──► foundKeys() ──► report
        fetch page     regex "…\.js"       fetch each      regex over    drop ignore-list
        HTML           resolve ../ paths   file            keysList.txt  hits, format output
```

1. **Discover scripts.** `get_js()` downloads the page and pulls every double-quoted string ending in `.js` out of the source with the regex `"([^"]*\.js)"`. Paths containing `../` are resolved against the page URL with `urllib.parse.urljoin`.
2. **Build one pattern.** `check_js()` reads `keysList.txt`, escapes each keyword with `re.escape`, and joins them into a single case-insensitive alternation, `(?i)(api_key|apikey|secret|…)`. That scans each file once instead of once per keyword.
3. **Locate each match.** For every hit it records the line number (newlines counted before the match), the character index, and 40 characters of context on each side of the match. A fixed window keeps the output readable for minified bundles, which are often one enormous line.
4. **Filter noise.** `foundKeys()` drops any hit whose context contains a phrase from `ignoreKeysList.txt`, such as form markup (`type="password"`) and placeholder text that mention a secret without containing one.
5. **Report.** Line numbers are shown for multi-line files and character indexes for single-line minified files. The match is underlined with ANSI escape codes.

Network errors on individual files are caught (`requests.RequestException`) so one dead script doesn't stop the scan, and each script request has a 10-second timeout.

## Usage

Requires Python 3.8+.

```bash
git clone https://github.com/mig-ael/EndpointFinder.git
cd EndpointFinder
pip install -r requirements.txt
python main.py
```

Run it from inside the repository folder, since the keyword lists are opened by relative path. The scanner prompts for a URL and adds `https://` if no scheme is given:

```
URL to Scan: example.com
.js Files Found: 4

1: [URL] https://example.com/static/js/main.js
   [Match] api_key
   [Line #] 212
   [Context] ...const config = { api_key: "..." ...
```

*(Illustrative output; the format matches the program, the values do not come from a real site.)*

## Keyword lists

Both lists are plain text, one entry per line. Lines starting with `#` are ignored.

| File | Purpose | Entries |
|---|---|---|
| `keysList.txt` | Terms that suggest a secret: generic (`password`, `secret`, `bearer`), cloud (`aws_access_key_id`, `service_account`), databases (`mongo_uri`, `postgresql`), and services (`stripe_secret`, `sendgrid`, `twilio`, `github_token`) | 78 |
| `ignoreKeysList.txt` | Phrases that mark a hit as a known false positive: HTML form attributes (`type="password"`, `placeholder="email"`), UI labels, and placeholder or example markers | 63 |

Edit either file to tune the scan for a particular stack.

## Development history

| Version | Date | What changed |
|---|---|---|
| v1 | Jul 2025 | First working scanner |
| v2 | Nov 2025 | Rewrite: crawls every linked `.js` file, resolves `../` parent paths, single compiled keyword pattern, ignore list, line/index reporting, underlined match in context |

## Known limitations

- **Only `../` relative paths are resolved.** Scripts referenced as `/static/app.js` or `app.js` are not joined to the page URL, so they fail to fetch and print `[!] Error fetching`.
- **Only double-quoted script paths are found.** Single-quoted strings and scripts injected at runtime are missed. A real HTML parser (BeautifulSoup) plus a headless browser would catch both.
- **No matches crashes the report.** The last line of `foundKeys()` references the loop variable after the loop, which raises `NameError` when nothing was found.
- **A failed page load crashes the scan.** On a non-200 response `get_js()` returns `None`, which `check_js()` then tries to iterate. The initial page request also has no timeout or error handling, so an unreachable site hangs or raises.
- **`http://` input is mangled.** The scheme check only looks for `https://`, so `http://site.com` becomes `https://http://site.com`.
- **Substring matching is noisy.** `pwd` or `secret` will match ordinary variable names. That is what the ignore list is for, but expect to review results by hand.

## Roadmap

- Resolve every relative path with `urljoin`, and parse `<script src>` properly
- Handle empty results and failed page loads cleanly
- Regex patterns for known key formats (`AKIA…` for AWS, `sk_live_…` for Stripe, `ghp_…` for GitHub) to cut false positives
- Rank results by likelihood of being a real secret
- Command-line flags for context length, line numbers and showing ignored hits
- Let users add or remove keywords without editing the files

## License

[MIT](LICENSE)
