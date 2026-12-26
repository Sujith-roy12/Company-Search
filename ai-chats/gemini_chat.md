# Gemini Chat Export — FileSure Company Search

- **Source:** https://share.gemini.google/QGSwy63YgGZ4
- **Exported to:** `ai-chats/gemini-company-search-chat.md`

---

## User

*(Attached `companies.csv` and assignment brief screenshot)*

> i have a task where i have set of companies and i have to build a webapp for searching the company out of the dataset. there are chances where user can enter a typo or former company name or empty search...i was thinking to...

---

## Gemini

### 1. Problem Statement & Dataset Findings

The brief asks for a production-ready company search page—designed as if going live on **filesure.in** for CAs, lawyers, and business owners—over the 600 companies in `companies.csv`, hosted on a free platform. It must find companies by current name, former name, or CIN even with typos, filter by state and status, disambiguate lookalike companies, handle edge states (empty, no-match, and very long input), and look polished on both mobile and desktop.

Inspecting `companies.csv` (600 rows, 7 columns) reveals four quirks that directly shape the search algorithm and UI:

- **Heavy duplicate names:** 308 of the 600 rows share an exact `name` with at least one other row (across 132 unique names—for example, two separate *Aarohan Agro Private Limited* entries in Maharashtra and Telangana). Cards must surface `company_number`, `state`, `incorporated`, `status`, and `paid_up_capital_inr` so users can tell them apart immediately.
- **Inconsistent suffixes and punctuation:** Current `name` always uses `Private Limited` (506 rows) or `Limited` (94 rows), with 20 rows containing parentheses like `(India)`. Meanwhile, `old_name` (populated on 90 rows, empty on 510) mixes `Private Limited` (42) and `Pvt Ltd` (35). Users will routinely type `Pvt Ltd`, omit `India`, or skip parentheses.
- **Standardized 21-character CINs:** Every `company_number` is a 21-character string starting with `U` (e.g., `U63241UP2023PTC100000`). Users often search either the full CIN (with occasional digit swaps) or just the trailing 6 digits (`100000`).
- **Filter space & scale:** There are 10 states and 4 statuses (`Active`: 339, `Amalgamated`: 91, `Strike Off`: 85, `Under Liquidation`: 85). At only 600 rows, scoring every record in Python takes under 2–3 milliseconds, so you don't need complex indexing structures at the expense of search quality.

### 2. Evaluating Your Proposed Approaches

Neither a Trie nor raw Minimum Edit Distance alone is enough for this dataset, though edit distance is a core building block of the right solution:

| Approach | Strengths | Where It Breaks on This Dataset |
| :--- | :--- | :--- |
| **Trie (Prefix Tree)** | Fast exact prefix autocomplete (`"Blue..."`). | Fails on typos near the start (`"Blupeak"`), middle-word searches (`"Textiles"`), swapped words (`"Foods Everline"`), and partial CIN tails (`"100000"`). |
| **Raw Minimum Edit Distance (Levenshtein)** | Catches character typos (`"Vasundara"` → `"Vasundhra"`) and 1–2 digit CIN errors. | Heavily penalizes length differences (`"Bluepeak"` vs. `"Bluepeak Electricals Private Limited"` has distance 28), breaks on word-order swaps, and gets distorted by boilerplate (`"Pvt Ltd"` vs. `"Private Limited"`). |
| **Normalized Hybrid Fuzzy Search (`RapidFuzz`)** | Handles typos, abbreviations, word swaps, partial queries, old names, and CINs in < 3 ms. | Slightly more scoring logic to tune thresholds and tie-breaking, which is straightforward for 600 rows. |

### 3. Recommended Algorithm (Python)

Use a **Normalized Multi-Signal Hybrid Fuzzy Search** powered by Python's `rapidfuzz` library (C++-backed edit distance and token-set scoring):

1. **Domain-Specific Normalization** (applied to both the dataset at startup and incoming queries):
   1. Lowercase, strip punctuation/parentheses (`(India)` → `india`), and collapse extra spaces.
   2. Standardize abbreviations (`pvt` → `private`, `ltd` → `limited`) and also maintain a **core-name** version with legal boilerplate (`private`, `limited`, `india`) removed so brand and industry terms carry the weight.
2. **Multi-Field Scoring & Match Badges:**
   1. Score each company against `name`, `old_name` (when present), and `company_number`, keeping the highest-scoring field and tagging *why* it matched (so the UI can display a `"Formerly: Everline Foods Pvt Ltd"` or `"Matched CIN"` badge).
   2. **Names (`name` & `old_name`):** Combine exact/prefix boosts with `rapidfuzz.fuzz.token_set_ratio` (handles partial queries and swapped word order) and `rapidfuzz.fuzz.WRatio` / token-level Levenshtein (handles spelling mistakes like `"Sahyadria Helthcare"`).
   3. **CIN (`company_number`):** Use exact/substring match (catches last-6-digit lookups) plus **Damerau-Levenshtein** (catches single-character typos and adjacent digit transpositions like `100137` vs. `100173`).
   4. **Tie-breaking:** When two companies have identical names or scores, rank `Active` companies slightly above `Strike Off` / `Under Liquidation`, and current-name matches slightly above former-name matches.
3. **Smart Empty, Long & No-Match Handling:**
   1. Enforce a minimum confidence cutoff so random gibberish returns a clean empty state instead of weak matches, and truncate/sanitize excessively long inputs gracefully.
   2. If a query has 0 results because of active `state` / `status` filters, check unfiltered matches and prompt the user (`"No matches in Delhi — 2 matches found in other states. Clear filters?"`).
   3. If nothing clears the threshold, surface the closest 1–2 `"Did you mean…"` suggestions.

### 4. Hosting Note for Python

The prompt mentions free hosts like GitHub Pages, Vercel, or Netlify. GitHub Pages and Netlify only serve static frontend files (no Python runtime), whereas **Vercel** (via Python serverless functions) and **Render** run a **Python FastAPI backend** for free. Building a clean FastAPI + RapidFuzz backend serving a responsive HTML/CSS/JS frontend keeps everything in Python and deploys directly to Vercel or Render.

Ready to start building the FastAPI + RapidFuzz search app in Python?

---

## User

> fuzzy search uses edit distance , tri-gram and hamming distance ?

---

## Gemini

Fuzzy search isn't one single algorithm—it's an umbrella term for approximate string matching, and different libraries mix different algorithms under the hood. Here is how the three you mentioned fit in:

- **Edit Distance (Levenshtein / Indel / Damerau-Levenshtein) — Yes, the core of `RapidFuzz`.**
  - `RapidFuzz` doesn't use trigrams or Hamming distance by default; its scorers (`ratio`, `partial_ratio`, `token_set_ratio`, `WRatio`) are built on **Indel distance** (insertions and deletions, normalized to a 0–100 score) layered with word-token splitting and substring alignment.
  - It also includes **Levenshtein** (adds substitutions) and **Damerau-Levenshtein** (adds adjacent character transpositions like `100137` ↔ `100173`), which is ideal for CIN typos.
- **Trigrams (3-character n-grams) — Used in database/large-scale fuzzy search.**
  - Trigram search splits text into 3-letter chunks (`"agro"` → `"agr"`, `"gro"`) and measures chunk overlap (like PostgreSQL's `pg_trgm`).
  - It shines when you need an inverted index to filter millions of rows quickly. For 600 companies, you don't need a trigram index—direct token-aware edit distance in `RapidFuzz` runs in under 3 ms and handles short queries and word swaps more cleanly.
- **Hamming Distance — Rarely used for text search.**
  - Hamming distance only counts character mismatches at the same index, so it requires both strings to have the exact same length. One missing or extra letter shifts every remaining character and ruins the score.
  - It only makes sense for fixed-length codes (like your 21-character CINs), and even there, **Damerau-Levenshtein** is strictly better because it also tolerates a dropped digit or swapped pair of digits.

In short: for this 600-company dataset, token-aware edit distance (`RapidFuzz`) + Damerau-Levenshtein for CINs covers everything without needing trigrams or Hamming distance.

Shall we start building the Python FastAPI + RapidFuzz search app now?

---

## User

> yes i was thinking to start with cleaning the data by lowering the characters , handling spaces , special characters , then mapping private to pvt , limited to ltd is this how we should start?

---

## Gemini

Yes—that's the exact right place to start, as long as you follow **four small rules** so the cleaning doesn't introduce subtle search bugs:

1. **Keep the original columns untouched for display.** Never overwrite `name`, `old_name`, or `company_number` in place; store the cleaned strings in derived search fields in memory when the app loads the CSV.
2. **Run the exact same cleaner on the user's query at search time** (and cap very long queries, e.g., at 120 characters, to handle the brief's long-input edge case safely).
3. **Use word boundaries (`\b`) when mapping `private` → `pvt` and `limited` → `ltd`, and add a separate "core name" field.**
   1. Every single row in `companies.csv` contains `limited` (and 506 contain `private limited`). If a user types `"Bluepeak Pvt Ltd"`, scoring only the full normalized string gives *every* other `pvt ltd` company free similarity points on the boilerplate suffix.
   2. Keeping both a normalized full name (`"bluepeak trading pvt ltd"`) and a core name with legal noise stripped (`"bluepeak trading"`) ensures brand and sector words drive the ranking.
4. **Clean `company_number` separately.** For CINs, only strip spaces/hyphens and uppercase—don't run word-replacement rules on them.

Here is how clean that preprocessing step looks in Python:

```python
import re

STOP_TOKENS = {"pvt", "ltd", "private", "limited", "india"}

def normalize_name(text: str) -> str:
    if not text:
        return ""
    text = text.lower()[:120]
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9\s]", " ", text)  # strips parentheses, dots, hyphens
    text = re.sub(r"\bprivate\b", "pvt", text)
    text = re.sub(r"\blimited\b", "ltd", text)
    return re.sub(r"\s+", " ", text).strip()

def extract_core_name(normalized: str) -> str:
    tokens = [t for t in normalized.split() if t not in STOP_TOKENS]
    return " ".join(tokens) if tokens else normalized

def normalize_cin(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())[:30]
```

With those three functions, `"Indrayani Packaging (India) Private Limited"` becomes:

- **Normalized:** `"indrayani packaging india pvt ltd"`
- **Core:** `"indrayani packaging"`

And `"Everline Foods Pvt Ltd"` (`old_name`) normalizes cleanly to the exact same format.

Ready to build the search engine and test it on `companies.csv` next?

---

## User

> i have a folder backend and frontend and company.csv at root

---

## Gemini

I've created your Python backend files (`search_engine.py`, `main.py`, and `requirements.txt`) in Canvas, tailored to your `backend/`, `frontend/`, and root `company.csv` layout and verified against all 600 rows across typos, former names, partial/misspelled CINs, duplicate names, filter-blocked queries, gibberish, and long inputs.

Place `search_engine.py` and `main.py` inside `backend/`, and `requirements.txt` at the project root next to `company.csv`, then run from the project root:

```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

You can test the API right away at http://127.0.0.1:8000/docs or http://127.0.0.1:8000/api/search?q=Everlin+Fods.

---

## User

> def _damerau_levenshtein_distance what is this?

---

## Gemini

`_damerau_levenshtein_distance` is a small upgrade to the Minimum Edit Distance (Levenshtein) algorithm you originally suggested, used in `search_engine.py` specifically for CIN (`company_number`) typo matching.

- Standard Levenshtein counts 3 edits: insertion (`abc` → `abdc`), deletion (`abc` → `ac`), and substitution (`abc` → `axc`).
- Damerau-Levenshtein adds a 4th edit: **transposition**—swapping two adjacent characters (`100137` → `100173`) counts as 1 edit instead of 2.

When someone types a 21-character CIN like `U26441RJ1988PLC100137`, accidentally flipping two neighboring digits (`100173`) is the single most common typo. Damerau-Levenshtein treats that flip as distance `1` instead of `2`, so the right company still ranks at the top.

Inside the function, there are two parts:

1. **Fast path (`if HAS_RAPIDFUZZ:`)** — calls `rapidfuzz.distance.DamerauLevenshtein.distance(a, b)` directly in C++.
2. **Pure-Python fallback (the `d = [[0] ...]` grid)** — a standard dynamic-programming table that only runs if `rapidfuzz` isn't installed yet, so the file won't crash before you run `pip install -r requirements.txt`. Once `rapidfuzz` is installed, that fallback loop never executes.

Ready to build the frontend files (`index.html`, `styles.css`, `app.js`) next?

---

## User

> in requirements we include the rapidfuzz right soo no need for fall back for tht

---

## Gemini

I've updated `search_engine.py` and `main.py` in Canvas to import `fuzz` and `DamerauLevenshtein` directly from `rapidfuzz` and removed all pure-Python fallback code and flags. Both files pass syntax checks and are ready to drop into your `backend/` folder.

Ready to build the frontend files (`index.html`, `styles.css`, `app.js`) next?

---

## User

> yes make sure it is compatible with both laptop and mobile i suggest using @media and top notch design connecting the backend i need just one file css html and js all in one file

---

## Gemini

I've built your single-file responsive frontend (`index.html`) with inline HTML, CSS (`@media` breakpoints for laptop, tablet, and mobile), and JavaScript, now open in Canvas. Drop it into your `frontend/` folder and run `uvicorn backend.main:app --reload` to connect it live to `/api/filters` and `/api/search` over all 600 companies; in this preview it runs on a 19-company sample from your CSV so you can test it immediately. Try the quick-search chips for typos, former names, CIN digit swaps, and duplicate names, or filter by a mismatched state to test the no-match recovery banner.

Would you like a ready-to-deploy setup (`vercel.json` or Render config) to host this online for free?

---

## User

> how much level of typo can it handle?

---

## Gemini

In `backend/search_engine.py`, typo tolerance depends on whether the user is typing a company name or a CIN:

- **Company names & former names (`MATCH_THRESHOLD = 70.0`)**
  - **Typical 6–11 letter words:** comfortably handles 1–2 typos per word (roughly up to 25% of characters wrong). For example, `"Sahyadria Helthcare"` (2 typos) scores `89.1`, and `"Everlin Fods"` (2 typos on a former name) scores `84.0`.
  - **Short 4–5 letter words (like `"Agro"` or `"Foods"`):** handles 1 typo (`"Agor"`, `"Fods"`), while 2+ typos on a 4-letter word are rejected to prevent unrelated false matches.
  - **Heavier misspellings (score `48 – 69.9`):** hidden from the main results so noise doesn't creep in, but surfaced as clickable **"Did you mean…"** suggestion chips.
  - **Word swaps, punctuation & legal suffixes:** handled completely regardless of order or abbreviation (`"Textiles Chandika"`, `"Girnar Infra India"`, `"Pvt Ltd"` vs `"Private Limited"`).
- **CIN / company numbers (`DamerauLevenshtein`)**
  - **Full CIN (15–21 chars):** up to 3 typos (missing, extra, wrong, or adjacent swapped characters — 1 typo = `93`, 2 = `85`, 3 = `76`).
  - **Medium partial CIN (8–14 chars):** up to 2 typos.
  - **Trailing 6 digits (5–7 digits):** 1 typo (e.g., `100173` matching `100137`).

If you ever want to make name matching more forgiving or stricter, just adjust `MATCH_THRESHOLD = 70.0` near the top of `backend/search_engine.py` (e.g., `65.0` for looser, `75.0` for stricter).

---

## User

> give me the frontend script

---

## Gemini

Here is the complete single-file `frontend/index.html` (HTML, `@media`-responsive CSS, and JS in one file), cleaned up to talk directly to your FastAPI backend (`/api/filters` and `/api/search`) without the preview fallback:

*(Initial single-file `frontend/index.html` with search bar, filters, company cards, and detail modal was provided here.)*

Save this as `frontend/index.html`, start the server with `uvicorn backend.main:app --reload`, and open http://127.0.0.1:8000.

---

## User

> can u give me the content of requirements.txt

---

## Gemini

```text
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
rapidfuzz>=3.9.0
```

---

## User

> are we preloading the csv file ?

---

## Gemini

Yes. When `backend/main.py` starts up, `engine = CompanySearchEngine()` runs once and calls `_load_csv()`, loading all 600 rows from `company.csv` into memory (`self.records`).

At startup, it precomputes each row's normalized name, core name, token tuple, normalized CIN, formatted capital, and the `states` / `statuses` filter lists. Every `/api/search` request then runs purely in memory with zero disk reads per query; if you ever modify `company.csv`, simply restart the server to reload it.

---

## User

*(Attached updated `index.html` request)*

---

## Gemini

I've redesigned `index.html` in Canvas with a bespoke editorial registry aesthetic—deep sovereign ink-teal, warm archival ivory, brass gold accents, and `Fraunces` + `Plus Jakarta Sans` + `IBM Plex Mono` typography—replacing both the generic SaaS look and cyberpunk neon. It keeps your full single-file HTML/CSS/JS setup with `@media` breakpoints for laptop, tablet, and mobile, while adding guided first-time search cards, live sorting, a side-by-side **Compare** drawer for duplicate names, and a dedicated `#/company/<CIN>` dossier with a 6-part CIN decoder. Drop it straight into `frontend/index.html` to connect live to your FastAPI backend, or click any card and the **+ Compare** buttons right here in the preview.

Ready to deploy this FastAPI + single-file frontend online for free on Render or Vercel?

---

## User

> give me the code for this ui

---

## Gemini

Here is the complete production `frontend/index.html` (HTML, `@media`-responsive CSS, and JS in one file), wired directly to your FastAPI `/api/filters` and `/api/search` endpoints without the preview fallback.

*(Complete editorial-themed `frontend/index.html` with `#/company/<CIN>` dossier, 6-part CIN decoder, side-by-side Compare drawer, live sorting, and `@media` responsive breakpoints was provided here.)*

Save this as `frontend/index.html`, run `uvicorn backend.main:app --reload` from the project root, and open http://127.0.0.1:8000.

---

## User

*(Attached screenshot of the empty/no-match tips box)*

> can u change how this part looks it looks like code ...make it look good guiding the customers well ..it shouldnt look like a code

---

## Gemini

Good catch—`.tips strong { display: block; text-transform: uppercase; }` was accidentally styling every `<strong>` inside the bullet list onto its own uppercase line. I've replaced that box in Canvas with a clean **3-card interactive guide** (with one-click try buttons and mobile stacking).

To update your local `frontend/index.html`, replace the `.tips` CSS block with this (and add `.guide-grid { grid-template-columns: 1fr; }` inside `@media (max-width: 600px)`):

```css
.empty-icon {
  width: 52px; height: 52px; margin: 0 auto 14px; border-radius: 14px;
  background: var(--brass-soft); border: 1px solid var(--brass-border);
  color: var(--ink-deep); display: flex; align-items: center; justify-content: center;
}
.guide-wrap { margin-top: 26px; padding-top: 22px; border-top: 1px dashed var(--border); }
.guide-heading { margin: 0 0 14px; text-align: center; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-muted); }
.guide-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.guide-card { background: var(--surface-warm); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 14px; text-align: left; display: flex; flex-direction: column; }
.guide-step { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border-radius: 999px; background: var(--ink-deep); color: #fff; font-size: 11px; font-weight: 700; margin-bottom: 8px; }
.guide-card h3 { margin: 0; font-size: 14.5px; font-weight: 700; color: var(--text); }
.guide-card p { margin: 0 0 10px; font-size: 13px; line-height: 1.45; color: var(--text-secondary); }
.guide-try { margin-top: auto; align-self: flex-start; padding: 5px 11px; border-radius: 999px; border: 1px solid var(--border-strong); background: var(--surface); font-size: 12px; font-weight: 600; }
.guide-try:hover { background: var(--brass-soft); border-color: var(--brass); }
```

And replace the `$("resultsContainer").innerHTML = ...` block inside `renderNoMatch(data)` with:

```javascript
$("resultsContainer").innerHTML = `
  <div class="panel">
    <div class="empty-icon" aria-hidden="true">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="11" cy="11" r="7.5" />
        <path d="m20.5 20.5-4.2-4.2" />
        <path d="M8.5 11h5" />
      </svg>
    </div>
    <h2>${title}</h2>
    <p>${desc}</p>
    <div class="panel-actions">${actions}</div>
    <div class="guide-wrap">
      <div class="guide-heading">Three easy ways to find a company</div>
      <div class="guide-grid">
        <div class="guide-card">
          <span class="guide-step">1</span>
          <h3>Use just the brand word</h3>
          <p>Skip “Private Limited” or “India” and search the core name.</p>
          <button type="button" class="guide-try" data-q="Bluepeak">Try “Bluepeak” →</button>
        </div>
        <div class="guide-card">
          <span class="guide-step">2</span>
          <h3>Search a former name</h3>
          <p>Rebranded companies still appear when you type their old name.</p>
          <button type="button" class="guide-try" data-q="Everline Foods">Try “Everline Foods” →</button>
        </div>
        <div class="guide-card">
          <span class="guide-step">3</span>
          <h3>Look up by CIN</h3>
          <p>Paste the full 21-character CIN or just the final 6 digits.</p>
          <button type="button" class="guide-try" data-q="100137">Try “100137” →</button>
        </div>
      </div>
    </div>
  </div>
`;
```

---

## User

> i want readme for my repo make it simple ...tht explains the whole repo

---

## Gemini

I've created a simple, GitHub-ready `README.md` in Canvas covering the app's features, folder structure, how the RapidFuzz + Damerau-Levenshtein search engine works, local setup commands, and API endpoints. Save it at your project root alongside `company.csv` and `requirements.txt`, and let me know if you'd like to add a live demo link or deployment section once it's hosted.

---

## User

> give me test cases to check edge cases and normal cases

---

## Gemini

### Normal Cases

| Case | Input / Filters | Expected Result |
| :--- | :--- | :--- |
| **Exact current name** | `Bluepeak Infra India Limited` | Returns `Bluepeak Infra India Limited` (`U26441RJ1988PLC100137`, Rajasthan, Active) at the top with `"Exact name match"`. |
| **Abbreviated suffix** | `Chandika Textiles Pvt Ltd` | Matches `Chandika Textiles Private Limited` cleanly despite `Pvt Ltd` vs. `Private Limited`. |
| **Former name lookup** | `Everline Foods Pvt Ltd` | Returns `Quillon Agro India Private Limited` (West Bengal) with highlighted `Formerly: Everline Foods Pvt Ltd` badge. |
| **Exact CIN** | `U26441RJ1988PLC100137` | Returns only `Bluepeak Infra India Limited` with `"Exact CIN match"`. |
| **Partial CIN (last 6 digits)** | `100137` | Returns `Bluepeak Infra India Limited` with `"Partial CIN match"`. |
| **Duplicate company names** | `Aarohan Agro Private Limited` | Returns multiple entries (Maharashtra `Active`, Telangana `Amalgamated`), letting you distinguish by CIN, state, date, and capital—and compare them via `+ Compare`. |
| **State + Status filter** | Query: *(empty)*, State: `Maharashtra`, Status: `Active` | Shows only Active Maharashtra companies in browse mode; `Reset` button appears. |

### Edge Cases

| Case | Input / Filters | Expected Result |
| :--- | :--- | :--- |
| **Multi-word spelling typos** | `Sahyadria Helthcare` | Matches `Sahyadriya Healthcare Private Limited` with `"Strong name match"`. |
| **Typo in former name** | `Everlin Fods` | Matches `Quillon Agro India Private Limited` via its former name (`Everline Foods Pvt Ltd`). |
| **CIN adjacent digit swap** | `U26441RJ1988PLC100173` | Matches `Bluepeak Infra India Limited` (`...100137`) with `"CIN match (1 typo)"`. |
| **Swapped word order** | `Textiles Chandika` | Matches `Chandika Textiles...` companies cleanly. |
| **Missing parentheses** | `Girnar Infra India` | Matches `Girnar Infra (India) Limited` (Delhi) at the top. |
| **Filter hiding valid match** | Query: `Everline Foods`, State: `Delhi` | Shows `"Your active filters are hiding matches"` noting 1 match in West Bengal, with a 1-click `Show all 1 matches` button. |
| **Gibberish / no match** | `zxqwkjplmnbv` | Shows 0 results + the 3-card interactive guidance panel with clickable example buttons. |
| **Empty / whitespace only** | *(spaces)* | Treats as empty browse view without errors; clear (`×`) button resets cleanly. |
| **Very long input (>120 chars)** | Paste `Bluepeak Electricals` repeated 10 times | Displays the yellow 120-character trim banner + `Trim text` button, and still returns `Bluepeak Electricals Private Limited`. |
| **Special characters / punctuation** | `Bluepeak--Infra!! (India)` | Strips punctuation cleanly and matches `Bluepeak Infra India Limited`. |

### Quick UI & Mobile Checks

- **Dossier & CIN Decoder:** Click any company card → verify `#/company/<CIN>` opens, the 6-part CIN breakdown matches the company's state/year/type, and `Back to search results` restores your previous search.
- **Compare Drawer:** Click `+ Compare` on 2–3 duplicate companies → verify the bottom tray appears, opens the side-by-side table, and caps selection at 3 with a toast.
- **Mobile viewport (`≤ 600px`):** Open DevTools mobile view → confirm zero horizontal overflow, full-width State dropdown, horizontally scrollable status pills, 2-column CIN decoder, and readable card metadata.
