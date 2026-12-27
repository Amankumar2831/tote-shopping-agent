# Contributing

Thanks for helping build Tote. Since we're working on this as a group, please follow this short workflow so `main` stays runnable for demos.

## Local Setup

```bash
git clone https://github.com/Amankumar2831/tote-shopping-agent.git
cd tote-shopping-agent
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Optional API keys go in a local `.env` file (copied from `.env.example`). Never commit `.env`.

## Branching & Pull Requests

1. Start from the latest `main`:
   ```bash
   git checkout main
   git pull origin main
   ```
2. Create a short branch for your task:
   - `feat/<short-name>` for new features (e.g. `feat/price-slider`)
   - `fix/<short-name>` for bug fixes (e.g. `fix/cart-qty-limit`)
   - `docs/<short-name>` for README or guide updates
   - `data/<short-name>` for catalog/order dataset updates
3. Keep commits small and descriptive (e.g. `Add stock check warning on cart modal`).
4. Before pushing, run the test suite and verify the app still loads:
   ```bash
   python -m unittest discover -s tests -v
   ```
5. Push your branch and open a Pull Request into `main`. Ask at least one teammate to review before merging.

## Who Owns What

- `app/main.py` — API routes, validation, static serving
- `app/agent.py` — LLM tool-calling + local fallback routing
- `app/tools.py` — Search, product details, cart/budget logic, order lookup
- `data/` — Mock product catalog and sample orders
- `static/` — Storefront HTML, CSS, and client-side JS
- `tests/` — API and demo-scenario checks

If a change touches shared API response shapes (like `/api/chat` or `/api/cart`), mention it in your PR description so the frontend and backend stay in sync.
