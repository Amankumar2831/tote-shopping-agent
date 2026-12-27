# Tote — Shopping AI Assistant

Internship group project — **Narula Institute of Technology**, B.Tech CSE (AI & ML), Section B.

Tote is a self-contained storefront and chat assistant built with **FastAPI** and plain **HTML/CSS/JS**. Shoppers can search a 24-item mock catalog using natural language, compare options, manage a cart with a budget guardrail, and track sample orders.

It supports tool-calling with **Gemini** (`GEMINI_API_KEY`) or **OpenAI** (`OPENAI_API_KEY`) and ships with a deterministic local fallback router, so every demo flow works out of the box with no API key.

## Problem & Scope

Online shoppers often bounce between search filters, product pages, carts, and order-tracking tabs. This MVP combines those four actions into a single interface backed by modular tool functions:

- **Search & filter** products across Electronics, Fashion, Home, and Accessories (`data/products.json`), including price caps, multi-clause queries (`"black gym t-shirts or earbuds under ₹2,000"`), and INR/USD toggling.
- **Compare products** side by side (`"compare running shoes"`).
- **Manage cart & budget** with live quantity updates, shipping calculation (free above ₹999 / $12), stock checks, and remaining/over-budget alerts.
- **Track mock orders** (`ORD-1001`, `ORD-1002`, `ORD-1003`) from `data/orders.json` with clear errors for invalid IDs.

## Architecture

```mermaid
flowchart LR
    UI["Browser UI\n(static/index.html, app.js)"] -->|REST JSON| API["FastAPI Server\n(app/main.py)"]
    API -->|/api/chat| Agent["Agent Orchestrator\n(app/agent.py)"]
    Agent -->|Optional| LLM["Gemini / OpenAI\nFunction Calling"]
    Agent -->|No key / error| Local["Local Fallback\nIntent Router"]
    Agent --> Tools["Modular Tools\n(app/tools.py)"]
    API -->|/api/products, /cart, /orders| Tools
    Tools --> Catalog["data/products.json"]
    Tools --> Orders["data/orders.json"]
    Tools --> State["In-memory Session Cart"]
```

## Project Structure

```text
tote-shopping-agent/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   └── feature_request.md
│   ├── workflows/
│   │   └── ci.yml           # Runs unit tests on push / PR to main
│   └── pull_request_template.md
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI routes & static file serving
│   ├── agent.py             # LLM tool-calling + deterministic fallback mode
│   └── tools.py             # search_products, get_product_details, manage_cart, check_order_status
├── data/
│   ├── products.json        # 24 mock products across 4 categories
│   └── orders.json          # 3 sample orders (ORD-1001 to ORD-1003)
├── static/
│   ├── index.html           # Single-page storefront UI
│   ├── styles.css           # Stylesheet
│   └── app.js               # Client state, chat rendering, cart & filters
├── tests/
│   └── test_api.py          # API & demo-scenario unit tests
├── .env.example
├── .gitignore
├── CONTRIBUTING.md          # Branching, PR review, and ownership guide
├── requirements.txt
└── README.md
```

## Quick Start

### 1. Clone and set up a virtual environment

```bash
git clone https://github.com/Amankumar2831/tote-shopping-agent.git
cd tote-shopping-agent
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Optional: configure an LLM API key

Copy `.env.example` to `.env` to enable Gemini or OpenAI tool calling. If left blank, the app runs in `local` mode automatically.

```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY or OPENAI_API_KEY
```

### 3. Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser. Interactive API docs are at `http://127.0.0.1:8000/docs`.

### 4. Run the tests

```bash
python -m unittest discover -s tests -v
```

GitHub Actions (`.github/workflows/ci.yml`) runs this same command automatically on pushes and pull requests to `main`.

## Demo Prompts

Run these four prompts in sequence during evaluation to cover search, session memory, budget enforcement, and order tracking:

1. `Find black gym t-shirts or earbuds under ₹2,000`
2. `Add the first result to my cart`
3. `Check my cart total against a ₹2,500 budget`
4. `Where is my order ORD-1001?`

Additional checks:

- `Compare running shoes`
- `Best gift under ₹1,500`
- `Add P006 to my cart` (out-of-stock check + in-stock alternatives)
- `Where is my order ORD-9999?` (invalid order ID handling)
- `Remove the first item from my cart`

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service status, active mode (`local`/`gemini`/`openai`), catalog count |
| `GET` | `/api/products` | Filter and sort products (`q`, `category`, `min_price`, `max_price`, `currency`, `sort`) |
| `GET` | `/api/products/{product_id}` | Product detail and similar in-stock options |
| `GET` | `/api/cart` | Current cart, shipping calculation, and budget status |
| `POST` | `/api/cart` | `add`, `update`, `remove`, `clear`, or `view` cart items |
| `POST` | `/api/cart/budget` | Set or clear the budget limit |
| `GET` | `/api/orders` | List sample mock orders |
| `GET` | `/api/orders/{order_id}` | Look up a single order by ID |
| `POST` | `/api/chat` | Chat endpoint returning reply, tool calls, products, comparison, or order card |
| `POST` | `/api/reset` | Reset session cart and chat memory |

## Team & Work Division

| Name | Roll No. | Role | GitHub | Area Owned |
| --- | --- | --- | --- | --- |
| Aman Kumar | `431024010118` | Frontend & UI Engineer | [@Amankumar2831](https://github.com/Amankumar2831) | `static/` — chat UI, catalog view, cart & budget sidebar, responsive layout |
| Shresth Thakur | `431024010065` | Backend & Agent Engineer | [@stshresththakur](https://github.com/stshresththakur) | `app/` — FastAPI routes, LLM tool calling, local fallback router, cart logic |
| Ankit Kumar | `431024010112` | Data, QA & DevOps | [@Ankitmishra0607](https://github.com/Ankitmishra0607) | `data/`, `tests/`, `.github/`, docs — catalog/order data, unit tests, CI |

For how we handle branches, commits, and pull requests, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Limitations & Planned Improvements

- Cart state, budget limits, and recent search results live in memory per `session_id`; restarting the server clears them.
- Products, stock levels, and orders are mock JSON datasets (no database, authentication, or real payment/courier integration yet).
- Planned next steps: SQLite persistence for carts and orders, user accounts, and multi-turn conversation history for LLM mode.
