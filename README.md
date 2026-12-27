# Tote — Shopping AI Assistant

A small, self-contained storefront and chat assistant built with **FastAPI** and plain **HTML/CSS/JS**. Shoppers can search a 24-item mock catalog using natural language, compare options, manage a cart with a budget limit, and track sample orders.

It supports tool-calling with **Gemini** (`GEMINI_API_KEY`) or **OpenAI** (`OPENAI_API_KEY`) and ships with a deterministic local fallback router, so everything works out of the box with no API key.

## Features

- **Natural-language catalog search** across Electronics, Fashion, Home, and Accessories (`data/products.json`), including price caps, multi-clause queries (`"t-shirts or earbuds under ₹2,000"`), and INR/USD toggling.
- **Side-by-side comparison** for queries like `"compare running shoes"`.
- **Live cart & budget guardrail** with quantity controls, shipping calculation (free above ₹999 / $12), stock checks, and remaining/over-budget alerts.
- **Order tracking** backed by `data/orders.json` (`ORD-1001`, `ORD-1002`, `ORD-1003`) with clear errors for invalid IDs.
- **Single-process serving**: FastAPI serves both the REST API and the frontend from `/static`, so only one command is needed to run.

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
shopping-ai-agent/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI routes & static file serving
│   ├── agent.py         # LLM tool-calling + deterministic fallback mode
│   └── tools.py         # search_products, get_product_details, manage_cart, check_order_status
├── data/
│   ├── products.json    # 24 mock products across 4 categories
│   └── orders.json      # 3 sample orders (ORD-1001 to ORD-1003)
├── static/
│   ├── index.html       # Single-page storefront UI
│   ├── styles.css       # Stylesheet
│   └── app.js           # Client state, chat rendering, cart & filters
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Quick Start

### 1. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Optional: configure an LLM API key

Copy `.env.example` to `.env` if you want to enable Gemini or OpenAI tool calling. If left blank, the app runs in local fallback mode automatically.

```bash
cp .env.example .env
# Then edit .env and set GEMINI_API_KEY or OPENAI_API_KEY
```

### 3. Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser. Interactive API docs are available at `http://127.0.0.1:8000/docs`.

## Demo Prompts

Try these prompts in order to test search, session memory, budget enforcement, and order tracking:

1. `Find black gym t-shirts or earbuds under ₹2,000`
2. `Add the first result to my cart`
3. `Check my cart total against a ₹2,500 budget`
4. `Where is my order ORD-1001?`

Other useful checks:

- `Compare running shoes`
- `Best gift under ₹1,500`
- `Add P006 to my cart` (tests out-of-stock handling and in-stock alternatives)
- `Where is my order ORD-9999?` (tests invalid order lookup)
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
| `POST` | `/api/chat` | Main chat endpoint returning reply, tool calls, products, comparison, or order card |
| `POST` | `/api/reset` | Reset session cart and chat memory |

## Team Submission

| Name | Role | GitHub |
| --- | --- | --- |
| `[Member 1]` | Backend & Agent | `@handle` |
| `[Member 2]` | Frontend & UI | `@handle` |
| `[Member 3]` | Data & QA | `@handle` |

## Notes & Next Steps

- Cart state is stored in memory per session ID, so restarting the server clears active carts.
- Prices, stock levels, and orders are mock JSON datasets for demo purposes—no payment processing or real courier integration.
