from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from app.tools import (
    CATEGORIES,
    PRODUCTS,
    PRODUCTS_BY_ID,
    build_cart_snapshot,
    check_order_status,
    format_price,
    get_product_details,
    get_session,
    manage_cart,
    search_products,
)

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

SYSTEM_PROMPT = (
    "You are Tote's shopping assistant. Help shoppers search the catalog, compare options, "
    "manage their cart and budget guardrail, and check mock order status. "
    "Always ground product prices, stock, and order statuses in tool outputs—never invent items "
    "or order details. Keep replies concise, direct, and plain-spoken (no hype or emojis). "
    "When comparing items or checking budgets, include exact numbers."
)

# Shared tool specs used for OpenAI and Gemini function calling.
TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "search_products",
        "description": "Search and filter the product catalog by keywords, category, price range, and stock.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords such as 'wireless earbuds', 'running shoes', or 'gift'."},
                "category": {"type": "string", "description": "Optional category: Electronics, Fashion, Home, or Accessories."},
                "min_price": {"type": "number", "description": "Optional minimum price."},
                "max_price": {"type": "number", "description": "Optional maximum price."},
                "currency": {"type": "string", "enum": ["INR", "USD"]},
                "in_stock_only": {"type": "boolean"},
                "sort": {"type": "string", "enum": ["relevance", "price_asc", "price_desc", "rating"]},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_product_details",
        "description": "Fetch full details and similar in-stock alternatives for a specific product ID (e.g., P001).",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string", "description": "Product ID such as P001."},
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "manage_cart",
        "description": "Add, update, remove, clear, view cart items, or set/check the user's budget guardrail.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["add", "update", "remove", "clear", "view", "set_budget", "check_budget", "clear_budget"],
                },
                "product_id": {"type": "string", "description": "Product ID when adding, updating, or removing."},
                "quantity": {"type": "integer", "description": "Quantity (default 1)."},
                "budget": {"type": "number", "description": "Budget amount when setting or checking budget."},
                "currency": {"type": "string", "enum": ["INR", "USD"]},
            },
            "required": ["action"],
        },
    },
    {
        "name": "check_order_status",
        "description": "Look up mock order tracking details using an order ID such as ORD-1001.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID in the format ORD-1001."},
            },
            "required": ["order_id"],
        },
    },
]

ORDINALS: dict[str, int] = {
    "first": 0, "1st": 0, "one": 0, "#1": 0,
    "second": 1, "2nd": 1, "two": 1, "#2": 1,
    "third": 2, "3rd": 2, "three": 2, "#3": 2,
    "fourth": 3, "4th": 3, "#4": 3,
    "fifth": 4, "5th": 4, "#5": 4,
    "last": -1,
}


def get_active_mode() -> str:
    if os.getenv("GEMINI_API_KEY", "").strip():
        return "gemini"
    if os.getenv("OPENAI_API_KEY", "").strip():
        return "openai"
    return "local"


def _dispatch_tool(
    name: str,
    args: dict[str, Any],
    session_id: str,
    currency: str,
    artifacts: dict[str, Any],
) -> dict[str, Any]:
    """Execute one named tool and record structured UI artifacts alongside the raw result."""
    if name == "search_products":
        cur = str(args.get("currency") or currency).upper()
        results = search_products(
            query=str(args.get("query", "")),
            category=args.get("category"),
            min_price=args.get("min_price"),
            max_price=args.get("max_price"),
            currency=cur,
            in_stock_only=bool(args.get("in_stock_only", False)),
            sort=str(args.get("sort", "relevance")),
            limit=int(args.get("limit", 6)),
        )
        seen = {p["id"] for p in artifacts["products"]}
        for p in results:
            if p["id"] not in seen:
                artifacts["products"].append(p)
                seen.add(p["id"])
        return {"count": len(results), "products": results}

    if name == "get_product_details":
        detail = get_product_details(str(args.get("product_id", "")))
        if detail.get("found"):
            product = detail["product"]
            if product["id"] not in {p["id"] for p in artifacts["products"]}:
                artifacts["products"].append(product)
        return detail

    if name == "manage_cart":
        cur = str(args.get("currency") or currency).upper()
        res = manage_cart(
            action=str(args.get("action", "view")),
            product_id=args.get("product_id"),
            quantity=int(args.get("quantity", 1)) if args.get("quantity") is not None else 1,
            budget=args.get("budget"),
            currency=cur,
            session_id=session_id,
        )
        if res.get("alternatives"):
            seen = {p["id"] for p in artifacts["products"]}
            for alt in res["alternatives"]:
                if alt["id"] not in seen:
                    artifacts["products"].append(alt)
        return res

    if name == "check_order_status":
        res = check_order_status(str(args.get("order_id", "")))
        if res.get("found"):
            artifacts["order"] = res["order"]
        return res

    return {"error": f"Unknown tool: {name}"}


def _extract_currency(text: str, default_currency: str) -> str:
    low = text.lower()
    if "$" in text or re.search(r"\b(usd|dollars?|bucks?)\b", low):
        return "USD"
    if "₹" in text or re.search(r"\b(inr|rs\.?|rupees?)\b", low):
        return "INR"
    return "USD" if default_currency.upper() == "USD" else "INR"


def _parse_number(raw: str) -> float:
    return float(raw.replace(",", "").strip())


def _extract_price_bounds(text: str) -> tuple[float | None, float | None, str]:
    """Pull min/max price filters from natural text and return cleaned text."""
    min_price: float | None = None
    max_price: float | None = None
    cleaned = text

    between = re.search(
        r"(?:between|from)\s*(?:₹|rs\.?|inr|\$|usd)?\s*([\d,]+(?:\.\d+)?)\s*(?:and|to|-)\s*(?:₹|rs\.?|inr|\$|usd)?\s*([\d,]+(?:\.\d+)?)",
        cleaned,
        flags=re.IGNORECASE,
    )
    if between:
        lo, hi = _parse_number(between.group(1)), _parse_number(between.group(2))
        min_price, max_price = min(lo, hi), max(lo, hi)
        cleaned = cleaned[: between.start()] + " " + cleaned[between.end() :]
        return min_price, max_price, cleaned

    upper = re.search(
        r"(?:under|below|less\s+than|up\s*to|upto|max|within|budget(?:\s+of)?)\s*(?:₹|rs\.?|inr|\$|usd)?\s*([\d,]+(?:\.\d+)?)",
        cleaned,
        flags=re.IGNORECASE,
    )
    if upper:
        max_price = _parse_number(upper.group(1))
        cleaned = cleaned[: upper.start()] + " " + cleaned[upper.end() :]

    lower = re.search(
        r"(?:above|over|more\s+than|at\s+least|min)\s*(?:₹|rs\.?|inr|\$|usd)?\s*([\d,]+(?:\.\d+)?)",
        cleaned,
        flags=re.IGNORECASE,
    )
    if lower:
        min_price = _parse_number(lower.group(1))
        cleaned = cleaned[: lower.start()] + " " + cleaned[lower.end() :]

    # Catch standalone currency amount such as "₹2,500 budget"
    if max_price is None and min_price is None:
        standalone = re.search(r"(?:₹|rs\.?|inr|\$|usd)\s*([\d,]+(?:\.\d+)?)", cleaned, flags=re.IGNORECASE)
        if standalone:
            max_price = _parse_number(standalone.group(1))
            cleaned = cleaned[: standalone.start()] + " " + cleaned[standalone.end() :]

    return min_price, max_price, re.sub(r"\s+", " ", cleaned).strip()


def _extract_budget_amount(text: str) -> float | None:
    patterns = [
        r"(?:against|of|to|is|set|=)\s*(?:a\s+)?(?:₹|rs\.?|inr|\$|usd)?\s*([\d,]+(?:\.\d+)?)\s*(?:budget)?",
        r"(?:₹|rs\.?|inr|\$|usd)\s*([\d,]+(?:\.\d+)?)",
        r"([\d,]+(?:\.\d+)?)\s*(?:₹|rs\.?|inr|rupees?|\$|usd|dollars?)",
    ]
    for pat in patterns:
        match = re.search(pat, text, flags=re.IGNORECASE)
        if match:
            val = _parse_number(match.group(1))
            if val > 0:
                return val
    return None


def _extract_category(text: str) -> str | None:
    low = text.lower()
    for cat in CATEGORIES:
        if cat.lower() in low:
            return cat
    return None


def _extract_product_id(text: str) -> str | None:
    match = re.search(r"\b(P\d{3})\b", text, flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def _extract_order_id(text: str) -> str | None:
    match = re.search(r"\b(ORD-[A-Za-z0-9]+)\b", text, flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def _resolve_target_product(text: str, session_id: str) -> tuple[str | None, str | None]:
    """Resolve explicit product ID, ordinal reference ('first result'), or product name."""
    pid = _extract_product_id(text)
    if pid:
        return pid, None

    session = get_session(session_id)
    low = text.lower()

    for word, idx in ORDINALS.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", low):
            if not session.last_results:
                return None, "You don't have any search results yet. Search for a product first and I can add it for you."
            try:
                return session.last_results[idx], None
            except IndexError:
                return None, f"There are only {len(session.last_results)} items in your latest results."

    if any(phrase in low for phrase in ["that one", "this one", "it to", "add it"]):
        if session.last_results:
            return session.last_results[0], None

    # Fall back to name matching against catalog.
    cleaned = re.sub(
        r"\b(add|put|remove|delete|drop|take|out|from|to|my|the|in|cart|bag|please|show|details?|about|more|info|tell|me|of)\b",
        " ",
        low,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned:
        hits = search_products(query=cleaned, limit=1)
        if hits:
            return hits[0]["id"], None

    return None, None


def _extract_quantity(text: str) -> int:
    m = re.search(r"\b(\d+)\s*(?:x|pcs?|pieces?|units?|qty|of)\b", text.lower())
    if m:
        return max(1, int(m.group(1)))
    m2 = re.search(r"\badd\s+(\d+)\b", text.lower())
    if m2:
        return max(1, int(m2.group(1)))
    return 1


def _format_budget_summary(cart: dict[str, Any], currency: str) -> str:
    cur = currency.upper()
    total = cart["total_usd"] if cur == "USD" else cart["total_inr"]
    subtotal = cart["subtotal_usd"] if cur == "USD" else cart["subtotal_inr"]
    shipping = cart["shipping_usd"] if cur == "USD" else cart["shipping_inr"]
    budget = cart["active_budget"]

    if cart["item_count"] == 0:
        if budget:
            return f"Your cart is currently empty (budget set to {format_price(budget, cur)}). Add an item and I'll track the total against it."
        return "Your cart is currently empty."

    lines = [
        f"Cart summary ({cart['item_count']} item{'s' if cart['item_count'] != 1 else ''}):",
        f"- Subtotal: {format_price(subtotal, cur)}",
        f"- Shipping: {'Free' if shipping == 0 else format_price(shipping, cur)}",
        f"- **Total: {format_price(total, cur)}**",
    ]
    if budget is None:
        lines.append("No budget guardrail is set yet. Say something like \"Check my cart total against a ₹2,500 budget\".")
        return "\n".join(lines)

    if cart["budget_status"] == "over":
        lines.append(
            f"Over your {format_price(budget, cur)} budget by **{format_price(cart['over_by'], cur)}** "
            f"({cart['budget_utilization']}% used)."
        )
        # Suggest the priciest item or a swap if possible.
        priciest = max(
            cart["items"],
            key=lambda i: i["price_usd"] if cur == "USD" else i["price_inr"],
        )
        lines.append(f"To get back under budget, consider removing **{priciest['name']}** or swapping to a lower-priced option.")
    elif cart["budget_status"] == "near":
        lines.append(
            f"Within your {format_price(budget, cur)} budget, with **{format_price(cart['remaining'], cur)}** left "
            f"({cart['budget_utilization']}% used—getting close)."
        )
    else:
        lines.append(
            f"Within your {format_price(budget, cur)} budget, with **{format_price(cart['remaining'], cur)}** remaining "
            f"({cart['budget_utilization']}% used)."
        )
    return "\n".join(lines)


def _format_comparison(products: list[dict[str, Any]], currency: str) -> dict[str, Any]:
    cur = currency.upper()
    return {
        "currency": cur,
        "columns": ["Product", "Price", "Rating", "Stock", "Color"],
        "rows": [
            {
                "id": p["id"],
                "name": p["name"],
                "price": format_price(p["price_usd"] if cur == "USD" else p["price_inr"], cur),
                "rating": f"{p['rating']:.1f} / 5",
                "stock": "Out of stock" if p["stock"] == 0 else f"{p['stock']} in stock",
                "color": p["color"],
                "description": p["description"],
            }
            for p in products
        ],
    }


def _run_local_agent(message: str, session_id: str, default_currency: str) -> dict[str, Any]:
    """Deterministic intent + tool router so the app works reliably without API keys."""
    text = message.strip()
    low = text.lower()
    currency = _extract_currency(text, default_currency)
    session = get_session(session_id)
    session.currency = currency

    tool_calls: list[dict[str, Any]] = []
    artifacts: dict[str, Any] = {"products": [], "order": None, "comparison": None}

    def call(name: str, args: dict[str, Any]) -> dict[str, Any]:
        result = _dispatch_tool(name, args, session_id, currency, artifacts)
        tool_calls.append({"tool": name, "args": args})
        return result

    # 1. Order tracking
    order_id = _extract_order_id(text)
    if order_id or re.search(r"\b(track|where is my order|order status|my order|shipment|delivery status)\b", low):
        lookup_id = order_id or ""
        res = call("check_order_status", {"order_id": lookup_id})
        if res.get("found"):
            order = res["order"]
            status_line = f"Order **{order['order_id']}** is currently **{order['status']}**."
            extra = (
                f"Delivered on {order['delivered_date']} ({order['current_location']})."
                if order["status"] == "Delivered" and order.get("delivered_date")
                else f"Last update: {order['current_location']} via {order['carrier']}. Estimated delivery: {order['estimated_delivery']}."
            )
            reply = f"{status_line}\n{extra}"
        else:
            samples = ", ".join(res.get("sample_order_ids", []))
            reply = f"{res.get('error', 'Order not found.')} Try one of the sample orders: {samples}."
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 2. Clear cart / clear budget
    if re.search(r"\b(clear|empty|reset)\s+(my\s+)?cart\b", low):
        call("manage_cart", {"action": "clear", "currency": currency})
        return _build_response("Your cart is now empty.", session_id, currency, artifacts, tool_calls, "local")

    if re.search(r"\b(clear|remove)\s+(my\s+)?budget\b", low):
        call("manage_cart", {"action": "clear_budget", "currency": currency})
        return _build_response("Budget guardrail cleared.", session_id, currency, artifacts, tool_calls, "local")

    # 3. Budget check / set budget
    if "budget" in low and (
        re.search(r"\b(check|against|within|over|under|set|update|my cart|cart total|limit|guardrail)\b", low)
    ):
        amount = _extract_budget_amount(text)
        res = call("manage_cart", {"action": "check_budget", "budget": amount, "currency": currency})
        if not res.get("ok"):
            reply = res.get("error", "Could not update the budget.")
        else:
            reply = _format_budget_summary(res["cart"], currency)
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 4. View cart
    if re.search(r"\b(show|view|check|what'?s in|open|my)\s+(the\s+)?cart\b", low) and "add" not in low and "remove" not in low:
        res = call("manage_cart", {"action": "view", "currency": currency})
        reply = _format_budget_summary(res["cart"], currency)
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 5. Remove item from cart
    if re.search(r"\b(remove|delete|take out|drop)\b", low):
        pid, err = _resolve_target_product(text, session_id)
        if not pid:
            # Try removing matching item already in cart.
            cart_snap = build_cart_snapshot(session_id, currency)
            for item in cart_snap["items"]:
                if any(tok in item["name"].lower() for tok in low.split() if len(tok) > 3):
                    pid = item["product_id"]
                    break
        if err:
            return _build_response(err, session_id, currency, artifacts, tool_calls, "local")
        if not pid:
            return _build_response(
                "Tell me which item or product ID (e.g., `P001`) you'd like to remove.",
                session_id, currency, artifacts, tool_calls, "local",
            )
        res = call("manage_cart", {"action": "remove", "product_id": pid, "currency": currency})
        reply = res["message"] if res.get("ok") else res.get("error", "Could not remove item.")
        if res.get("ok"):
            cart = res["cart"]
            total = cart["total_usd"] if currency == "USD" else cart["total_inr"]
            reply += f" Updated cart total: {format_price(total, currency)}."
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 6. Add item to cart
    if re.search(r"\b(add|put|buy|order)\b", low) and not re.search(r"\b(under|below|find|search|show|compare)\b", low):
        pid, err = _resolve_target_product(text, session_id)
        if err:
            return _build_response(err, session_id, currency, artifacts, tool_calls, "local")
        if not pid:
            return _build_response(
                "I couldn't tell which product to add. Search first or mention the product name or ID (for example, `Add P001 to my cart`).",
                session_id, currency, artifacts, tool_calls, "local",
            )
        qty = _extract_quantity(text)
        res = call("manage_cart", {"action": "add", "product_id": pid, "quantity": qty, "currency": currency})
        if res.get("ok"):
            cart = res["cart"]
            total = cart["total_usd"] if currency == "USD" else cart["total_inr"]
            reply = f"{res['message']} Cart total is now **{format_price(total, currency)}** ({cart['item_count']} item{'s' if cart['item_count'] != 1 else ''})."
            if cart["budget_status"] == "over":
                reply += f" Note: this puts you **{format_price(cart['over_by'], currency)}** over your {format_price(cart['active_budget'], currency)} budget."
            elif cart["budget_status"] == "near":
                reply += f" You have **{format_price(cart['remaining'], currency)}** left in your budget."
        else:
            reply = res.get("error", "Could not add that item.")
            if res.get("alternatives"):
                names = ", ".join(f"{a['name']} ({format_price(a['price_usd'] if currency == 'USD' else a['price_inr'], currency)})" for a in res["alternatives"])
                reply += f" In-stock alternatives: {names}."
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 7. Product details
    if re.search(r"\b(details?|tell me more|more info|describe|specs?)\b", low):
        pid, err = _resolve_target_product(text, session_id)
        if err:
            return _build_response(err, session_id, currency, artifacts, tool_calls, "local")
        if pid:
            res = call("get_product_details", {"product_id": pid})
            if res.get("found"):
                p = res["product"]
                price = format_price(p["price_usd"] if currency == "USD" else p["price_inr"], currency)
                stock_txt = "Out of stock" if p["stock"] == 0 else f"{p['stock']} in stock"
                reply = (
                    f"**{p['name']}** ({p['id']}) — {price}, rated {p['rating']}/5, {stock_txt}.\n"
                    f"{p['description']} Color: {p['color']}."
                )
                session.last_results = [p["id"]]
                return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 8. Simple greetings / help
    if re.match(r"^(hi|hello|hey|help|what can you do)\b", low) and len(text.split()) <= 5:
        reply = (
            "I can help you browse Tote's 24-item catalog, compare products, manage your cart with a budget guardrail, "
            "or check mock orders (`ORD-1001`, `ORD-1002`, `ORD-1003`).\n"
            "Try: \"Find black gym t-shirts or earbuds under ₹2,000\"."
        )
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 9. Product comparison
    if re.search(r"\b(compare|comparison|vs\.?|versus|difference between)\b", low):
        min_price, max_price, cleaned = _extract_price_bounds(text)
        cleaned = re.sub(r"\b(compare|comparison|vs\.?|versus|difference between|all|the|my|me)\b", " ", cleaned, flags=re.IGNORECASE).strip()
        res = call(
            "search_products",
            {
                "query": cleaned,
                "min_price": min_price,
                "max_price": max_price,
                "currency": currency,
                "limit": 4,
            },
        )
        products = res["products"]
        if len(products) >= 2:
            session.last_results = [p["id"] for p in products]
            artifacts["comparison"] = _format_comparison(products, currency)
            best_rated = max(products, key=lambda p: p["rating"])
            cheapest = min(products, key=lambda p: p["price_usd"] if currency == "USD" else p["price_inr"])
            best_price = format_price(cheapest["price_usd"] if currency == "USD" else cheapest["price_inr"], currency)
            reply = (
                f"Here's a side-by-side comparison of {len(products)} options.\n"
                f"- Lowest price: **{cheapest['name']}** ({best_price}).\n"
                f"- Highest rated: **{best_rated['name']}** ({best_rated['rating']}/5)."
            )
            return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")
        elif len(products) == 1:
            session.last_results = [products[0]["id"]]
            reply = f"I found one matching item ({products[0]['name']}). Try a broader term like \"compare running shoes\" or \"compare earbuds\"."
            return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    # 10. General search (handles multi-clause "A or B" queries cleanly)
    min_price, max_price, cleaned = _extract_price_bounds(text)
    category = _extract_category(cleaned)
    in_stock_only = bool(re.search(r"\b(in stock|available now)\b", low))
    sort = "rating" if re.search(r"\b(best|top rated|highest rated|popular)\b", low) else (
        "price_asc" if re.search(r"\b(cheapest|lowest price|affordable)\b", low) else "relevance"
    )

    cleaned_no_lead = re.sub(
        r"^(?:please\s+)?(?:find|show|get|search(?:\s+for)?|recommend|suggest|give\s+me|i\s+need|i\s+want|looking\s+for)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()

    # Split on explicit "or" clauses while preserving shared price bounds.
    or_parts = [part.strip(" ,.?") for part in re.split(r"\s+\bor\b\s+", cleaned_no_lead, flags=re.IGNORECASE) if part.strip(" ,.?")]

    if len(or_parts) >= 2:
        branch_results: list[list[dict[str, Any]]] = []
        for part in or_parts[:3]:
            res = call(
                "search_products",
                {
                    "query": part,
                    "category": _extract_category(part),
                    "min_price": min_price,
                    "max_price": max_price,
                    "currency": currency,
                    "in_stock_only": in_stock_only,
                    "sort": sort,
                    "limit": 4,
                },
            )
            branch_results.append(res["products"])
        # Interleave slightly? Better: keep branch grouping in order so user sees both groups clearly.
        merged: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for group in branch_results:
            for item in group:
                if item["id"] not in seen_ids:
                    merged.append(item)
                    seen_ids.add(item["id"])
        artifacts["products"] = merged[:8]
    else:
        res = call(
            "search_products",
            {
                "query": cleaned_no_lead,
                "category": category,
                "min_price": min_price,
                "max_price": max_price,
                "currency": currency,
                "in_stock_only": in_stock_only,
                "sort": sort,
                "limit": 6,
            },
        )
        artifacts["products"] = res["products"]

    products = artifacts["products"]
    if not products:
        price_hint = f" under {format_price(max_price, currency)}" if max_price is not None else ""
        reply = (
            f"No products matched \"{text}\"{price_hint}. "
            "Try loosening your price cap or browsing Electronics, Fashion, Home, or Accessories."
        )
        return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")

    session.last_results = [p["id"] for p in products]
    price_note = ""
    if min_price is not None and max_price is not None:
        price_note = f" between {format_price(min_price, currency)} and {format_price(max_price, currency)}"
    elif max_price is not None:
        price_note = f" under {format_price(max_price, currency)}"
    elif min_price is not None:
        price_note = f" above {format_price(min_price, currency)}"

    top = products[0]
    top_price = format_price(top["price_usd"] if currency == "USD" else top["price_inr"], currency)
    reply = (
        f"Found **{len(products)} matching item{'s' if len(products) != 1 else ''}**{price_note}. "
        f"First result: **{top['name']}** ({top_price}, {top['rating']}/5). "
        "Say \"Add the first result to my cart\" or pick any card below."
    )
    return _build_response(reply, session_id, currency, artifacts, tool_calls, "local")


def _build_response(
    reply: str,
    session_id: str,
    currency: str,
    artifacts: dict[str, Any],
    tool_calls: list[dict[str, Any]],
    mode: str,
    fallback_note: str | None = None,
) -> dict[str, Any]:
    return {
        "reply": reply,
        "products": artifacts["products"],
        "comparison": artifacts["comparison"],
        "order": artifacts["order"],
        "cart": build_cart_snapshot(session_id, currency),
        "tool_calls": tool_calls,
        "mode": mode,
        "fallback_note": fallback_note,
    }


def _call_openai(message: str, session_id: str, currency: str) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    session = get_session(session_id)
    cart_snap = build_cart_snapshot(session_id, currency)

    context_note = (
        f"User currency: {currency}. "
        f"Current cart item count: {cart_snap['item_count']}. "
        f"Last shown product IDs (in order): {session.last_results}."
    )
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n{context_note}"},
        {"role": "user", "content": message},
    ]
    tools_payload = [{"type": "function", "function": spec} for spec in TOOL_SCHEMAS]
    artifacts: dict[str, Any] = {"products": [], "order": None, "comparison": None}
    tool_calls_log: list[dict[str, Any]] = []

    with httpx.Client(timeout=20.0) as client:
        for _ in range(4):
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": OPENAI_MODEL, "messages": messages, "tools": tools_payload, "temperature": 0.2},
            )
            resp.raise_for_status()
            choice = resp.json()["choices"][0]["message"]
            messages.append(choice)

            pending_calls = choice.get("tool_calls") or []
            if not pending_calls:
                if artifacts["products"]:
                    session.last_results = [p["id"] for p in artifacts["products"]]
                return _build_response(choice.get("content") or "Done.", session_id, currency, artifacts, tool_calls_log, "openai")

            for tc in pending_calls:
                fn_name = tc["function"]["name"]
                fn_args = json.loads(tc["function"].get("arguments") or "{}")
                result = _dispatch_tool(fn_name, fn_args, session_id, currency, artifacts)
                tool_calls_log.append({"tool": fn_name, "args": fn_args})
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(result),
                })

    if artifacts["products"]:
        session.last_results = [p["id"] for p in artifacts["products"]]
    return _build_response("Here is what I found.", session_id, currency, artifacts, tool_calls_log, "openai")


def _call_gemini(message: str, session_id: str, currency: str) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    session = get_session(session_id)
    cart_snap = build_cart_snapshot(session_id, currency)

    context_note = (
        f"User currency: {currency}. "
        f"Current cart item count: {cart_snap['item_count']}. "
        f"Last shown product IDs (in order): {session.last_results}."
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    declarations = [
        {"name": s["name"], "description": s["description"], "parameters": s["parameters"]}
        for s in TOOL_SCHEMAS
    ]
    contents: list[dict[str, Any]] = [{"role": "user", "parts": [{"text": message}]}]
    artifacts: dict[str, Any] = {"products": [], "order": None, "comparison": None}
    tool_calls_log: list[dict[str, Any]] = []

    with httpx.Client(timeout=20.0) as client:
        for _ in range(4):
            resp = client.post(
                url,
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                json={
                    "systemInstruction": {"parts": [{"text": f"{SYSTEM_PROMPT}\n{context_note}"}]},
                    "contents": contents,
                    "tools": [{"functionDeclarations": declarations}],
                },
            )
            resp.raise_for_status()
            candidate = resp.json()["candidates"][0]
            content = candidate.get("content", {})
            parts = content.get("parts", [])
            contents.append(content)

            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not fn_calls:
                reply_text = "".join(p.get("text", "") for p in parts).strip() or "Done."
                if artifacts["products"]:
                    session.last_results = [p["id"] for p in artifacts["products"]]
                return _build_response(reply_text, session_id, currency, artifacts, tool_calls_log, "gemini")

            response_parts = []
            for fc in fn_calls:
                fn_name = fc["name"]
                fn_args = fc.get("args") or {}
                result = _dispatch_tool(fn_name, fn_args, session_id, currency, artifacts)
                tool_calls_log.append({"tool": fn_name, "args": fn_args})
                response_parts.append({
                    "functionResponse": {"name": fn_name, "response": {"result": result}}
                })
            contents.append({"role": "user", "parts": response_parts})

    if artifacts["products"]:
        session.last_results = [p["id"] for p in artifacts["products"]]
    return _build_response("Here is what I found.", session_id, currency, artifacts, tool_calls_log, "gemini")


def run_agent(message: str, session_id: str = "default", currency: str = "INR") -> dict[str, Any]:
    """Route a chat message through Gemini, OpenAI, or the local deterministic fallback."""
    cleaned = (message or "").strip()
    if not cleaned:
        raise ValueError("Message cannot be empty.")

    mode = get_active_mode()
    if mode == "gemini":
        try:
            return _call_gemini(cleaned, session_id, currency)
        except Exception as exc:
            out = _run_local_agent(cleaned, session_id, currency)
            out["fallback_note"] = f"Gemini unavailable ({type(exc).__name__}); answered using local fallback."
            return out

    if mode == "openai":
        try:
            return _call_openai(cleaned, session_id, currency)
        except Exception as exc:
            out = _run_local_agent(cleaned, session_id, currency)
            out["fallback_note"] = f"OpenAI unavailable ({type(exc).__name__}); answered using local fallback."
            return out

    return _run_local_agent(cleaned, session_id, currency)
