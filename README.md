# FileSure — Indian Company Registry Search

A fast, typo-tolerant web app for searching Indian companies by **current name**, **former name**, or **21-character CIN**, designed for CAs, lawyers, and business owners.

## Features

- **Typo-tolerant search**: Finds companies even with spelling mistakes, missing legal suffixes (`Pvt Ltd` vs `Private Limited`), dropped punctuation, or swapped word order.
- **Former name & CIN lookup**: Matches rebranded companies by their `old_name` and supports exact CINs, trailing 6-digit lookups, and 1–3 character CIN typos (including swapped adjacent digits).
- **Disambiguation & side-by-side compare**: Surfaces CIN, state, incorporation date, status, and paid-up capital on every card, with a **Compare** drawer to inspect duplicate company names side by side.
- **Company dossier & CIN decoder**: Clicking any result opens a dedicated `#/company/<CIN>` view with a plain-English status advisory and a 6-part CIN breakdown.
- **Filters, sorting & helpful empty states**: Filter by state and status, sort by relevance/date/capital, and recover cleanly from filter-blocked, misspelled, or overly long queries.
- **Responsive design**: Single-file frontend built with `@media` breakpoints for laptop, tablet, and mobile screens.

## Project Structure

```text
.
├── companies.csv               # 600-company dataset (preloaded into memory at startup)
├── requirements.txt            # Python dependencies (FastAPI, Uvicorn, RapidFuzz)
├── backend/
│   ├── search_engine.py        # Text normalization, RapidFuzz scoring & CIN matching
│   └── main.py                 # FastAPI API routes + serves frontend/index.html
└── frontend/
    └── index.html              # Single-file HTML, CSS (@media), and JS interface
```

## How the Search Works

1. **Startup preloading**: `CompanySearchEngine` reads `companies.csv` once on server startup and caches normalized fields in memory for sub-5ms queries.
2. **Domain normalization**: Lowercases text, removes punctuation, standardizes `private → pvt` and `limited → ltd`, and strips legal boilerplate into a separate core-name field so brand and sector words drive ranking.
3. **Hybrid fuzzy scoring**: Uses **RapidFuzz** token-aware similarity for names and former names, plus **Damerau-Levenshtein** distance for CIN typos and adjacent digit swaps.
4. **Smart fallbacks**: Applies a confidence cutoff to reject gibberish, flags when active filters hide valid matches, and offers *"Did you mean…"* suggestions for near-misses.

## Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start the FastAPI server from the project root
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000` in your browser (interactive API docs are available at `http://127.0.0.1:8000/docs`).

## API Endpoints

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/health` | `GET` | Health check and total loaded company count |
| `/api/filters` | `GET` | Returns available `states`, `statuses`, and registry count |
| `/api/search` | `GET` | Fuzzy search via `q`, `state`, `status`, and `limit` query params |

## Tech Stack

- **Backend**: Python, FastAPI, Uvicorn, RapidFuzz
- **Frontend**: Single-file HTML5, CSS3 (`@media` responsive), Vanilla JavaScript
