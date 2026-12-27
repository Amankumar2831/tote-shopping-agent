from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

FREE_SHIPPING_INR = 999
SHIPPING_FEE_INR = 99
FREE_SHIPPING_USD = 12
SHIPPING_FEE_USD = 2

STOP_WORDS = {
    "a", "an", "the", "for", "of", "in", "on", "to", "with", "me", "my", "i",
    "find", "show", "get", "search", "looking", "need", "want", "buy", "some",
    "best", "good", "nice", "cheap", "under", "below", "less", "than", "above",
    "over", "more", "between", "and", "please", "give", "list", "suggest",
    "recommend", "recommendations", "options", "items", "products", "product",
    "rs", "inr", "usd", "rupees", "dollars", "price", "budget", "around", "about",
    "something", "that", "is", "are", "can", "you", "have", "do", "any",
}

SYNONYMS: dict[str, set[str]] = {
    "tshirt": {"t-shirt", "tee", "tshirt", "tshirts"},
    "tee": {"t-shirt", "tee", "tshirt"},
    "earbud": {"earbuds", "tws", "earphone", "earphones"},
    "earbuds": {"earbuds", "tws", "earphone", "earphones"},
    "earphone": {"earbuds", "earphone", "earphones"},
    "headphone": {"headphones", "headset", "over-ear"},
    "headphones": {"headphones", "headset", "over-ear"},
    "shoe": {"shoes", "sneakers", "trainer"},
    "shoes": {"shoes", "sneakers", "trainer"},
    "sneaker": {"shoes", "sneakers"},
    "sneakers": {"shoes", "sneakers"},
    "gym": {"gym", "workout", "training", "activewear"},
    "workout": {"gym", "workout", "training"},
    "gift": {"gift", "present"},
    "present": {"gift", "present"},
    "bag": {"bag", "backpack", "duffle"},
    "lamp": {"lamp", "lighting"},
    "mug": {"mug", "coffee", "tumbler"},
    "bottle": {"bottle", "flask", "tumbler"},
    "pant": {"pants", "chinos", "trousers"},
    "pants": {"pants", "chinos", "trousers"},
    "charger": {"charger", "power bank", "battery"},
    "sock": {"socks"},
    "socks": {"socks"},
}


def _load_json(filename: str) -> list[dict[str, Any]]:
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


PRODUCTS: list[dict[str, Any]] = _load_json("products.json")
PRODUCTS_BY_ID: dict[str, dict[str, Any]] = {p["id"].upper(): p for p in PRODUCTS}
ORDERS: list[dict[str, Any]] = _load_json("orders.json")
ORDERS_BY_ID: dict[str, dict[str, Any]] = {o["order_id"].upper(): o for o in ORDERS}
CATEGORIES: list[str] = sorted({p["category"] for p in PRODUCTS})


@dataclass
class SessionState:
    cart: dict[str, int] = field(default_factory=dict)
    budget_inr: float | None = None
    budget_usd: float | None = None
    last_results: list[str] = field(default_factory=list)
    currency: str = "INR"


_SESSIONS: dict[str, SessionState] = {}


def get_session(session_id: str = "default") -> SessionState:
    sid = (session_id or "default").strip() or "default"
    if sid not in _SESSIONS:
        _SESSIONS[sid] = SessionState()
    return _SESSIONS[sid]


def reset_session(session_id: str = "default") -> SessionState:
    sid = (session_id or "default").strip() or "default"
    _SESSIONS[sid] = SessionState()
    return _SESSIONS[sid]


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("t-shirts", "tshirt").replace("t-shirt", "tshirt")).strip()


def _tokenize(text: str) -> list[str]:
    normalized = _normalize_text(text)
    raw_tokens = re.findall(r"[a-z0-9]+", normalized)
    tokens: list[str] = []
    for tok in raw_tokens:
        if tok in STOP_WORDS or tok.isdigit():
            continue
        # Light plural stripping so "shirts" matches "shirt" and "lamps" matches "lamp"
        if len(tok) > 3 and tok.endswith("s") and tok not in {"shoes", "socks", "earbuds", "headphones", "sunglasses", "chinos", "pants", "wireless"}:
            tok = tok[:-1]
        if tok not in tokens:
            tokens.append(tok)
    return tokens


def _expand_token(token: str) -> set[str]:
    expanded = {token}
    if token in SYNONYMS:
        expanded.update(SYNONYMS[token])
    if token.endswith("s") and token[:-1] in SYNONYMS:
        expanded.update(SYNONYMS[token[:-1]])
    return expanded


def _product_price(product: dict[str, Any], currency: str) -> float:
    return float(product["price_usd"] if currency.upper() == "USD" else product["price_inr"])


def format_price(amount: float | int, currency: str = "INR") -> str:
    if currency.upper() == "USD":
        return f"${amount:,.2f}" if isinstance(amount, float) and not amount.is_integer() else f"${int(round(amount)):,}"
    return f"₹{int(round(amount)):,}"


def search_products(
    query: str = "",
    category: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    currency: str = "INR",
    in_stock_only: bool = False,
    sort: str = "relevance",
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Filter and rank products from the local catalog."""
    cur = "USD" if currency.upper() == "USD" else "INR"
    cat_filter = category.strip().lower() if category else None
    tokens = _tokenize(query)

    scored: list[tuple[float, dict[str, Any]]] = []
    for product in PRODUCTS:
        if cat_filter and product["category"].lower() != cat_filter:
            continue
        if in_stock_only and product["stock"] <= 0:
            continue

        price = _product_price(product, cur)
        if min_price is not None and price < min_price:
            continue
        if max_price is not None and price > max_price:
            continue

        if not tokens:
            scored.append((float(product["rating"]), 0, product))
            continue

        name_l = _normalize_text(product["name"])
        brand_l = _normalize_text(product["brand"])
        cat_l = _normalize_text(product["category"])
        color_l = _normalize_text(product["color"])
        desc_l = _normalize_text(product["description"])
        tags_l = {_normalize_text(t) for t in product["tags"]}
        tags_blob = " ".join(tags_l)

        score = 0.0
        matched_tokens = 0
        for tok in tokens:
            variants = _expand_token(tok)
            tok_score = 0.0
            for v in variants:
                v_norm = _normalize_text(v)
                if re.search(rf"\b{re.escape(v_norm)}\b", name_l):
                    tok_score = max(tok_score, 4.5)
                elif v_norm in name_l:
                    tok_score = max(tok_score, 3.5)
                if v_norm in tags_l:
                    tok_score = max(tok_score, 3.2)
                elif re.search(rf"\b{re.escape(v_norm)}\b", tags_blob):
                    tok_score = max(tok_score, 2.5)
                if v_norm in color_l:
                    tok_score = max(tok_score, 2.2)
                if v_norm in cat_l or v_norm in brand_l:
                    tok_score = max(tok_score, 1.8)
                if re.search(rf"\b{re.escape(v_norm)}\b", desc_l):
                    tok_score = max(tok_score, 1.2)
            if tok_score > 0:
                matched_tokens += 1
                score += tok_score

        if matched_tokens == 0:
            continue

        # Require a meaningful match when the user gave specific keywords.
        coverage = matched_tokens / len(tokens)
        score += coverage * 2.5 + (product["rating"] * 0.25)
        if product["stock"] == 0:
            score -= 0.4
        scored.append((score, matched_tokens, product))

    if tokens and scored:
        best_match_count = max(item[1] for item in scored)
        if best_match_count == len(tokens):
            scored = [item for item in scored if item[1] == len(tokens)]
        elif best_match_count >= 2:
            scored = [item for item in scored if item[1] >= best_match_count - 1]

    if sort == "price_asc":
        scored.sort(key=lambda item: _product_price(item[2], cur))
    elif sort == "price_desc":
        scored.sort(key=lambda item: -_product_price(item[2], cur))
    elif sort == "rating":
        scored.sort(key=lambda item: (-item[2]["rating"], _product_price(item[2], cur)))
    else:
        scored.sort(key=lambda item: (-item[0], -item[2]["rating"], _product_price(item[2], cur)))

    return [item[2] for item in scored[: max(1, min(limit, 24))]]


def get_product_details(product_id: str) -> dict[str, Any]:
    """Look up a single product by ID and include similar in-stock options."""
    pid = (product_id or "").strip().upper()
    product = PRODUCTS_BY_ID.get(pid)
    if not product:
        return {
            "found": False,
            "error": f"No product found with ID '{product_id}'.",
            "available_ids": [p["id"] for p in PRODUCTS[:6]],
        }

    alternatives = [
        p for p in PRODUCTS
        if p["category"] == product["category"] and p["id"] != product["id"] and p["stock"] > 0
    ]
    alternatives.sort(key=lambda p: abs(p["price_inr"] - product["price_inr"]))

    return {
        "found": True,
        "product": product,
        "alternatives": alternatives[:3],
    }


def build_cart_snapshot(session_id: str = "default", currency: str | None = None) -> dict[str, Any]:
    session = get_session(session_id)
    cur = (currency or session.currency or "INR").upper()
    if cur not in {"INR", "USD"}:
        cur = "INR"

    items: list[dict[str, Any]] = []
    subtotal_inr = 0.0
    subtotal_usd = 0.0
    item_count = 0

    for pid, qty in session.cart.items():
        product = PRODUCTS_BY_ID.get(pid)
        if not product or qty <= 0:
            continue
        line_inr = product["price_inr"] * qty
        line_usd = product["price_usd"] * qty
        subtotal_inr += line_inr
        subtotal_usd += line_usd
        item_count += qty
        items.append({
            "product_id": product["id"],
            "name": product["name"],
            "category": product["category"],
            "color": product["color"],
            "swatch": product["swatch"],
            "quantity": qty,
            "stock": product["stock"],
            "price_inr": product["price_inr"],
            "price_usd": product["price_usd"],
            "line_total_inr": line_inr,
            "line_total_usd": line_usd,
        })

    shipping_inr = 0.0 if (subtotal_inr == 0 or subtotal_inr >= FREE_SHIPPING_INR) else SHIPPING_FEE_INR
    shipping_usd = 0.0 if (subtotal_usd == 0 or subtotal_usd >= FREE_SHIPPING_USD) else SHIPPING_FEE_USD
    total_inr = subtotal_inr + shipping_inr
    total_usd = subtotal_usd + shipping_usd

    budget = session.budget_usd if cur == "USD" else session.budget_inr
    active_total = total_usd if cur == "USD" else total_inr

    budget_status = "none"
    remaining: float | None = None
    over_by: float | None = None
    utilization = 0.0

    if budget is not None and budget > 0:
        utilization = round((active_total / budget) * 100, 1)
        if active_total > budget:
            budget_status = "over"
            over_by = round(active_total - budget, 2)
            remaining = 0.0
        elif utilization >= 85:
            budget_status = "near"
            remaining = round(budget - active_total, 2)
            over_by = 0.0
        else:
            budget_status = "ok"
            remaining = round(budget - active_total, 2)
            over_by = 0.0

    return {
        "items": items,
        "item_count": item_count,
        "currency": cur,
        "subtotal_inr": subtotal_inr,
        "shipping_inr": shipping_inr,
        "total_inr": total_inr,
        "subtotal_usd": subtotal_usd,
        "shipping_usd": shipping_usd,
        "total_usd": total_usd,
        "free_shipping_threshold_inr": FREE_SHIPPING_INR,
        "free_shipping_threshold_usd": FREE_SHIPPING_USD,
        "budget_inr": session.budget_inr,
        "budget_usd": session.budget_usd,
        "active_budget": budget,
        "budget_status": budget_status,
        "budget_utilization": utilization,
        "remaining": remaining,
        "over_by": over_by,
    }


def manage_cart(
    action: str,
    product_id: str | None = None,
    quantity: int = 1,
    budget: float | None = None,
    currency: str = "INR",
    session_id: str = "default",
) -> dict[str, Any]:
    """Mutate or inspect the session shopping cart and budget guardrail."""
    session = get_session(session_id)
    cur = "USD" if currency.upper() == "USD" else "INR"
    act = (action or "view").strip().lower()

    if act == "view":
        return {"ok": True, "action": "view", "message": "Cart fetched.", "cart": build_cart_snapshot(session_id, cur)}

    if act == "clear":
        session.cart.clear()
        return {"ok": True, "action": "clear", "message": "Cart cleared.", "cart": build_cart_snapshot(session_id, cur)}

    if act in {"set_budget", "check_budget"}:
        if budget is not None:
            if budget <= 0:
                return {
                    "ok": False,
                    "action": act,
                    "error": "Budget must be greater than zero.",
                    "cart": build_cart_snapshot(session_id, cur),
                }
            if cur == "USD":
                session.budget_usd = float(budget)
            else:
                session.budget_inr = float(budget)
        snap = build_cart_snapshot(session_id, cur)
        return {"ok": True, "action": act, "message": "Budget checked.", "cart": snap}

    if act == "clear_budget":
        session.budget_inr = None
        session.budget_usd = None
        return {"ok": True, "action": act, "message": "Budget cleared.", "cart": build_cart_snapshot(session_id, cur)}

    if not product_id:
        return {
            "ok": False,
            "action": act,
            "error": "Please specify a product ID.",
            "cart": build_cart_snapshot(session_id, cur),
        }

    pid = product_id.strip().upper()
    product = PRODUCTS_BY_ID.get(pid)
    if not product:
        return {
            "ok": False,
            "action": act,
            "error": f"Product '{product_id}' was not found in the catalog.",
            "cart": build_cart_snapshot(session_id, cur),
        }

    if act == "remove":
        if pid not in session.cart:
            return {
                "ok": False,
                "action": "remove",
                "error": f"{product['name']} is not in your cart.",
                "cart": build_cart_snapshot(session_id, cur),
            }
        del session.cart[pid]
        return {
            "ok": True,
            "action": "remove",
            "message": f"Removed {product['name']} from your cart.",
            "product": product,
            "cart": build_cart_snapshot(session_id, cur),
        }

    if quantity is None or quantity < 1:
        if act == "update" and quantity == 0:
            session.cart.pop(pid, None)
            return {
                "ok": True,
                "action": "remove",
                "message": f"Removed {product['name']} from your cart.",
                "product": product,
                "cart": build_cart_snapshot(session_id, cur),
            }
        return {
            "ok": False,
            "action": act,
            "error": "Quantity must be at least 1.",
            "cart": build_cart_snapshot(session_id, cur),
        }

    if product["stock"] <= 0:
        alts = [
            p for p in PRODUCTS
            if p["category"] == product["category"] and p["stock"] > 0 and p["id"] != pid
        ]
        alts.sort(key=lambda p: abs(p["price_inr"] - product["price_inr"]))
        return {
            "ok": False,
            "action": act,
            "error": f"{product['name']} is currently out of stock.",
            "alternatives": alts[:2],
            "cart": build_cart_snapshot(session_id, cur),
        }

    current_qty = session.cart.get(pid, 0)
    new_qty = current_qty + quantity if act == "add" else quantity

    if new_qty > product["stock"]:
        return {
            "ok": False,
            "action": act,
            "error": f"Only {product['stock']} units of {product['name']} are in stock (you already have {current_qty} in cart).",
            "cart": build_cart_snapshot(session_id, cur),
        }

    session.cart[pid] = new_qty
    verb = "Added" if act == "add" else "Updated"
    msg = (
        f"{verb} {product['name']} ({quantity}x) to your cart."
        if act == "add"
        else f"Updated {product['name']} quantity to {new_qty}."
    )
    return {
        "ok": True,
        "action": act,
        "message": msg,
        "product": product,
        "cart": build_cart_snapshot(session_id, cur),
    }


def check_order_status(order_id: str) -> dict[str, Any]:
    """Retrieve mock order status by order ID."""
    cleaned = (order_id or "").strip().upper()
    if not cleaned:
        return {
            "found": False,
            "error": "Please provide an order ID (for example, ORD-1001).",
            "sample_order_ids": sorted(ORDERS_BY_ID.keys()),
        }

    if not re.match(r"^ORD-\d{4}$", cleaned):
        return {
            "found": False,
            "error": f"'{order_id}' doesn't look like a valid order ID. Use the format ORD-1001.",
            "sample_order_ids": sorted(ORDERS_BY_ID.keys()),
        }

    order = ORDERS_BY_ID.get(cleaned)
    if not order:
        return {
            "found": False,
            "error": f"No order found for {cleaned}.",
            "sample_order_ids": sorted(ORDERS_BY_ID.keys()),
        }

    return {"found": True, "order": order}
