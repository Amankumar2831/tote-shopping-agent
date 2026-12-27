from __future__ import annotations

from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.agent import get_active_mode, run_agent
from app.tools import (
    BASE_DIR,
    CATEGORIES,
    ORDERS,
    PRODUCTS,
    build_cart_snapshot,
    check_order_status,
    get_product_details,
    get_session,
    manage_cart,
    reset_session,
    search_products,
)

load_dotenv(BASE_DIR / ".env")

STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Tote Shopping Assistant", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=600)
    session_id: str = Field(default="default", max_length=80)
    currency: Literal["INR", "USD"] = "INR"

    @field_validator("message")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Please enter a message.")
        return cleaned


class CartActionRequest(BaseModel):
    action: Literal["add", "update", "remove", "clear", "view"] = "add"
    product_id: str | None = None
    quantity: int = Field(default=1, ge=0, le=50)
    session_id: str = Field(default="default", max_length=80)
    currency: Literal["INR", "USD"] = "INR"


class BudgetRequest(BaseModel):
    budget: float | None = Field(default=None, gt=0, le=1000000)
    session_id: str = Field(default="default", max_length=80)
    currency: Literal["INR", "USD"] = "INR"


class ResetRequest(BaseModel):
    session_id: str = Field(default="default", max_length=80)


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "mode": get_active_mode(),
        "catalog_count": len(PRODUCTS),
        "categories": CATEGORIES,
        "sample_orders": [o["order_id"] for o in ORDERS],
    }


@app.get("/api/products")
def list_products(
    q: str = Query(default="", max_length=200),
    category: str | None = Query(default=None),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    currency: Literal["INR", "USD"] = Query(default="INR"),
    in_stock_only: bool = Query(default=False),
    sort: Literal["relevance", "price_asc", "price_desc", "rating"] = Query(default="relevance"),
    limit: int = Query(default=24, ge=1, le=24),
) -> dict:
    items = search_products(
        query=q,
        category=category,
        min_price=min_price,
        max_price=max_price,
        currency=currency,
        in_stock_only=in_stock_only,
        sort=sort,
        limit=limit,
    )
    return {"count": len(items), "currency": currency, "products": items}


@app.get("/api/products/{product_id}")
def product_detail(product_id: str) -> dict:
    detail = get_product_details(product_id)
    if not detail.get("found"):
        raise HTTPException(status_code=404, detail=detail["error"])
    return detail


@app.get("/api/cart")
def get_cart(
    session_id: str = Query(default="default"),
    currency: Literal["INR", "USD"] = Query(default="INR"),
) -> dict:
    return build_cart_snapshot(session_id, currency)


@app.post("/api/cart")
def update_cart(payload: CartActionRequest) -> dict:
    session = get_session(payload.session_id)
    session.currency = payload.currency
    result = manage_cart(
        action=payload.action,
        product_id=payload.product_id,
        quantity=payload.quantity,
        currency=payload.currency,
        session_id=payload.session_id,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Could not update cart."))
    return result


@app.post("/api/cart/budget")
def set_budget(payload: BudgetRequest) -> dict:
    action = "clear_budget" if payload.budget is None else "set_budget"
    result = manage_cart(
        action=action,
        budget=payload.budget,
        currency=payload.currency,
        session_id=payload.session_id,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Could not update budget."))
    return result


@app.get("/api/orders")
def list_sample_orders() -> dict:
    return {"orders": ORDERS}


@app.get("/api/orders/{order_id}")
def get_order(order_id: str) -> dict:
    result = check_order_status(order_id)
    if not result.get("found"):
        raise HTTPException(status_code=404, detail=result["error"])
    return result["order"]


@app.post("/api/chat")
def chat(payload: ChatRequest) -> dict:
    try:
        return run_agent(payload.message, session_id=payload.session_id, currency=payload.currency)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/reset")
def reset(payload: ResetRequest) -> dict:
    reset_session(payload.session_id)
    return {"ok": True, "cart": build_cart_snapshot(payload.session_id)}
