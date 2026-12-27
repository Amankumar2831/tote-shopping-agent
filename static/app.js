(() => {
  const SESSION_KEY = "tote_session_id";
  let sessionId = localStorage.getItem(SESSION_KEY);
  if (!sessionId) {
    sessionId = `s_${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(SESSION_KEY, sessionId);
  }

  const state = {
    currency: "INR",
    cart: null,
    catalog: [],
    orders: [],
    activeView: "assistant",
  };

  // DOM refs
  const el = {
    modeBadge: document.getElementById("modeBadge"),
    btnINR: document.getElementById("btnINR"),
    btnUSD: document.getElementById("btnUSD"),
    headerCartCount: document.getElementById("headerCartCount"),
    cartToggleBtn: document.getElementById("cartToggleBtn"),
    closeCartBtn: document.getElementById("closeCartBtn"),
    cartSidebar: document.getElementById("cartSidebar"),
    drawerBackdrop: document.getElementById("drawerBackdrop"),
    chatScroll: document.getElementById("chatScroll"),
    chatWelcome: document.getElementById("chatWelcome"),
    chatMessages: document.getElementById("chatMessages"),
    chatForm: document.getElementById("chatForm"),
    chatInput: document.getElementById("chatInput"),
    sendBtn: document.getElementById("sendBtn"),
    resetChatBtn: document.getElementById("resetChatBtn"),
    catalogSearch: document.getElementById("catalogSearch"),
    catalogCategory: document.getElementById("catalogCategory"),
    catalogSort: document.getElementById("catalogSort"),
    catalogGrid: document.getElementById("catalogGrid"),
    catalogMeta: document.getElementById("catalogMeta"),
    ordersList: document.getElementById("ordersList"),
    orderLookupForm: document.getElementById("orderLookupForm"),
    orderLookupInput: document.getElementById("orderLookupInput"),
    cartItemCount: document.getElementById("cartItemCount"),
    cartItems: document.getElementById("cartItems"),
    clearCartBtn: document.getElementById("clearCartBtn"),
    budgetForm: document.getElementById("budgetForm"),
    budgetPrefix: document.getElementById("budgetPrefix"),
    budgetInput: document.getElementById("budgetInput"),
    clearBudgetBtn: document.getElementById("clearBudgetBtn"),
    budgetMeter: document.getElementById("budgetMeter"),
    budgetFill: document.getElementById("budgetFill"),
    budgetNote: document.getElementById("budgetNote"),
    cartSubtotal: document.getElementById("cartSubtotal"),
    cartShipping: document.getElementById("cartShipping"),
    shippingHint: document.getElementById("shippingHint"),
    cartTotal: document.getElementById("cartTotal"),
    checkBudgetBtn: document.getElementById("checkBudgetBtn"),
    productModal: document.getElementById("productModal"),
    modalCloseBtn: document.getElementById("modalCloseBtn"),
    modalBody: document.getElementById("modalBody"),
    toast: document.getElementById("toast"),
  };

  let toastTimer = null;

  function showToast(msg, isError = false) {
    el.toast.textContent = msg;
    el.toast.classList.toggle("is-error", isError);
    el.toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.toast.classList.add("hidden"), 2800);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatMoney(amount, currency = state.currency) {
    const num = Number(amount || 0);
    if (currency === "USD") {
      return Number.isInteger(num) ? `$${num.toLocaleString("en-US")}` : `$${num.toFixed(2)}`;
    }
    return `₹${Math.round(num).toLocaleString("en-IN")}`;
  }

  function priceOf(product, currency = state.currency) {
    return currency === "USD" ? product.price_usd : product.price_inr;
  }

  // Minimalist product silhouettes tinted by actual product swatch.
  function productIconSvg(product) {
    const name = (product.name || "").toLowerCase();
    const c = product.swatch || "#2b2b2b";
    const stroke = (c.toLowerCase() === "#ece8e0" || c.toLowerCase() === "#e5e7eb" || c.toLowerCase() === "#d8d1c4")
      ? "#57544d"
      : "#1f1e1c";

    if (name.includes("earbud")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="15" y="16" width="12" height="22" rx="6" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="19" y="34" width="4" height="14" rx="2" fill="${c}"/><rect x="37" y="16" width="12" height="22" rx="6" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="41" y="34" width="4" height="14" rx="2" fill="${c}"/></svg>`;
    }
    if (name.includes("headphone")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M14 35v-3a18 18 0 0 1 36 0v3" stroke="${c}" stroke-width="4" stroke-linecap="round"/><rect x="11" y="32" width="10" height="19" rx="5" fill="${c}"/><rect x="43" y="32" width="10" height="19" rx="5" fill="${c}"/></svg>`;
    }
    if (name.includes("power bank")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="18" y="10" width="28" height="44" rx="5" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><path d="M34 21l-7 11h6l-3 11 8-12h-6l2-10z" fill="#f7f6f2"/></svg>`;
    }
    if (name.includes("keyboard")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="7" y="20" width="50" height="24" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="12" y="25" width="40" height="4" rx="1" fill="#f7f6f2" opacity=".8"/><rect x="12" y="32" width="32" height="4" rx="1" fill="#f7f6f2" opacity=".6"/><rect x="46" y="32" width="6" height="4" rx="1" fill="#f7f6f2" opacity=".8"/><rect x="18" y="38" width="28" height="3" rx="1" fill="#f7f6f2" opacity=".7"/></svg>`;
    }
    if (name.includes("speaker")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="18" y="14" width="28" height="36" rx="8" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><circle cx="32" cy="27" r="6" stroke="#f7f6f2" stroke-width="2" opacity=".85"/><circle cx="32" cy="40" r="3" fill="#f7f6f2" opacity=".7"/></svg>`;
    }
    if (name.includes("shoe")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M9 39c6 0 11-11 16-15l7 7c5 3 12 3 18 4 4 1 5 4 5 7H9v-3z" fill="${c}" stroke="${stroke}" stroke-width="1.5" stroke-linejoin="round"/><path d="M9 42h46v4H11a2 2 0 0 1-2-2v-2z" fill="#e6e2da" stroke="${stroke}" stroke-width="1.2"/></svg>`;
    }
    if (name.includes("t-shirt") || name.includes("tee")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M22 14l10 5 10-5 12 8-6 10-6-4v22H22V28l-6 4-6-10 12-8z" fill="${c}" stroke="${stroke}" stroke-width="1.5" stroke-linejoin="round"/></svg>`;
    }
    if (name.includes("hoodie")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M23 15a9 9 0 0 1 18 0l13 10-6 12-6-5v20H22V32l-6 5-6-12 13-10z" fill="${c}" stroke="${stroke}" stroke-width="1.5" stroke-linejoin="round"/><path d="M28 19v10M36 19v10" stroke="#f7f6f2" stroke-width="1.5" stroke-linecap="round"/></svg>`;
    }
    if (name.includes("chinos")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M20 12h24l3 40H36l-4-24-4 24H17l3-40z" fill="${c}" stroke="${stroke}" stroke-width="1.5" stroke-linejoin="round"/></svg>`;
    }
    if (name.includes("lamp")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M20 50h24" stroke="${stroke}" stroke-width="3" stroke-linecap="round"/><path d="M28 50l-6-20 16-14" stroke="${stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M35 12l12 8-7 9-12-8 7-9z" fill="${c}" stroke="${stroke}" stroke-width="1.5"/></svg>`;
    }
    if (name.includes("coffee") || name.includes("tumbler")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="21" y="20" width="22" height="30" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="19" y="14" width="26" height="6" rx="2" fill="#e6e2da" stroke="${stroke}" stroke-width="1.4"/></svg>`;
    }
    if (name.includes("candle")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="20" y="24" width="24" height="26" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><path d="M32 10c3 4 4 6 4 8a4 4 0 0 1-8 0c0-2 1-4 4-8z" fill="#e6a23c"/></svg>`;
    }
    if (name.includes("backpack")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M25 16v-2a7 7 0 0 1 14 0v2" stroke="${stroke}" stroke-width="2.5"/><rect x="17" y="16" width="30" height="36" rx="7" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="22" y="32" width="20" height="12" rx="3" stroke="#f7f6f2" stroke-width="1.5" opacity=".7"/></svg>`;
    }
    if (name.includes("duffle")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="10" y="24" width="44" height="22" rx="8" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><path d="M22 24v-5a10 10 0 0 1 20 0v5" stroke="${stroke}" stroke-width="2"/></svg>`;
    }
    if (name.includes("wallet")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="12" y="18" width="40" height="28" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="38" y="28" width="14" height="8" rx="2" fill="#e8e2d8" stroke="${stroke}" stroke-width="1.2"/></svg>`;
    }
    if (name.includes("sunglasses")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="10" y="26" width="18" height="12" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="36" y="26" width="18" height="12" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><path d="M28 31h8" stroke="${stroke}" stroke-width="2"/></svg>`;
    }
    if (name.includes("blanket")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="14" y="18" width="36" height="28" rx="4" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><path d="M14 27h36M14 36h36M26 18v28M38 18v28" stroke="${stroke}" stroke-width="1" opacity=".3"/></svg>`;
    }
    if (name.includes("riser") || name.includes("shelf")) {
      return `<svg viewBox="0 0 64 64" fill="none"><rect x="8" y="24" width="48" height="6" rx="2" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><rect x="13" y="30" width="5" height="16" fill="${c}"/><rect x="46" y="30" width="5" height="16" fill="${c}"/></svg>`;
    }
    if (name.includes("socks")) {
      return `<svg viewBox="0 0 64 64" fill="none"><path d="M22 14h10v24l8 6a5 5 0 0 1-6 8l-12-9V14z" fill="${c}" stroke="${stroke}" stroke-width="1.5"/><path d="M36 14h10v24l8 6a5 5 0 0 1-6 8l-12-9" stroke="${stroke}" stroke-width="1.5" fill="none" opacity=".5"/></svg>`;
    }
    return `<svg viewBox="0 0 64 64" fill="none"><rect x="16" y="16" width="32" height="32" rx="6" fill="${c}" stroke="${stroke}" stroke-width="1.5"/></svg>`;
  }

  // Tiny markdown-lite formatter (bold, inline code, bullet lists).
  function renderMarkdownLite(raw) {
    const safe = escapeHtml(raw);
    const lines = safe.split(/\r?\n/);
    let html = "";
    let inList = false;

    for (const line of lines) {
      const formatted = line
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");
      if (line.trim().startsWith("- ")) {
        if (!inList) {
          html += "<ul>";
          inList = true;
        }
        html += `<li>${formatted.trim().slice(2)}</li>`;
      } else {
        if (inList) {
          html += "</ul>";
          inList = false;
        }
        if (line.trim()) {
          html += `<p>${formatted}</p>`;
        }
      }
    }
    if (inList) html += "</ul>";
    return html;
  }

  function renderProductCard(product, index = null) {
    const outOfStock = product.stock <= 0;
    const stockClass = outOfStock ? "stock-out" : product.stock <= 5 ? "stock-low" : "stock-ok";
    const stockLabel = outOfStock ? "Out of stock" : product.stock <= 5 ? `${product.stock} left` : "In stock";
    const idxBadge = index !== null ? `<span class="thumb-index">#${index + 1}</span>` : "";

    return `
      <article class="product-card" data-product-id="${escapeHtml(product.id)}">
        <div class="product-thumb">
          ${idxBadge}
          ${productIconSvg(product)}
          <span class="swatch-dot" style="background:${escapeHtml(product.swatch)}" title="${escapeHtml(product.color)}"></span>
        </div>
        <div class="product-body">
          <div class="product-meta">
            <span>${escapeHtml(product.category)}</span>
            <span class="mono">★ ${Number(product.rating).toFixed(1)}</span>
          </div>
          <h3 class="product-title">${escapeHtml(product.name)}</h3>
          <p class="product-desc">${escapeHtml(product.description)}</p>
          <div class="product-price-row">
            <span class="product-price">${formatMoney(priceOf(product))}</span>
            <span class="stock-label ${stockClass}">${stockLabel}</span>
          </div>
          <div class="product-actions">
            <button type="button" class="btn-card-add" data-action="add" data-id="${escapeHtml(product.id)}" ${outOfStock ? "disabled" : ""}>
              ${outOfStock ? "Unavailable" : "Add to cart"}
            </button>
            <button type="button" class="btn-card-details" data-action="details" data-id="${escapeHtml(product.id)}">Details</button>
          </div>
        </div>
      </article>
    `;
  }

  function renderComparison(comp) {
    if (!comp || !comp.rows || !comp.rows.length) return "";
    const rows = comp.rows
      .map(
        (r) => `
      <tr>
        <td><strong>${escapeHtml(r.name)}</strong><br><span class="mono" style="font-size:11px;color:var(--ink-muted)">${escapeHtml(r.id)}</span></td>
        <td class="mono">${escapeHtml(r.price)}</td>
        <td class="mono">${escapeHtml(r.rating)}</td>
        <td>${escapeHtml(r.stock)}</td>
        <td>${escapeHtml(r.color)}</td>
      </tr>`
      )
      .join("");

    return `
      <div class="compare-wrap">
        <table class="compare-table">
          <thead><tr><th>Product</th><th>Price</th><th>Rating</th><th>Stock</th><th>Color</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
  }

  function renderOrderCard(order) {
    const stages = order.stages || ["Placed", "Packed", "In Transit", "Delivered"];
    const idx = Number(order.stage_index ?? 0);
    const pillClass = order.status === "Packed" ? "status-pill is-packed" : "status-pill";
    const stepsHtml = stages
      .map(
        (s, i) => `
      <div class="order-step ${i <= idx ? "is-done" : ""}">
        <div class="order-step-bar"></div>
        <span>${escapeHtml(s)}</span>
      </div>`
      )
      .join("");

    const itemsHtml = (order.items || [])
      .map(
        (item) => `
      <div class="order-item-row">
        <span>${escapeHtml(item.name)} × ${item.quantity}</span>
        <span class="mono">${formatMoney(item.price_inr * item.quantity, "INR")}</span>
      </div>`
      )
      .join("");

    return `
      <div class="order-card">
        <div class="order-card-head">
          <div>
            <div class="order-id">${escapeHtml(order.order_id)}</div>
            <div class="order-sub">${escapeHtml(order.customer)} · Placed ${escapeHtml(order.placed_date)}</div>
          </div>
          <span class="${pillClass}">${escapeHtml(order.status)}</span>
        </div>
        <div class="order-steps">${stepsHtml}</div>
        <div class="order-details-grid">
          <div><span>Current location</span>${escapeHtml(order.current_location)}</div>
          <div><span>Carrier</span>${escapeHtml(order.carrier)}</div>
          <div><span>${order.delivered_date ? "Delivered" : "Est. delivery"}</span><span class="mono">${escapeHtml(order.delivered_date || order.estimated_delivery)}</span></div>
        </div>
        <div class="order-items">${itemsHtml}</div>
      </div>
    `;
  }

  function renderCart(cart) {
    state.cart = cart;
    const cur = state.currency;
    const count = cart.item_count || 0;
    el.cartItemCount.textContent = `(${count})`;
    el.headerCartCount.textContent = String(count);

    const subtotal = cur === "USD" ? cart.subtotal_usd : cart.subtotal_inr;
    const shipping = cur === "USD" ? cart.shipping_usd : cart.shipping_inr;
    const total = cur === "USD" ? cart.total_usd : cart.total_inr;
    const freeAt = cur === "USD" ? cart.free_shipping_threshold_usd : cart.free_shipping_threshold_inr;

    el.cartSubtotal.textContent = formatMoney(subtotal, cur);
    el.cartShipping.textContent = count === 0 ? "—" : shipping === 0 ? "Free" : formatMoney(shipping, cur);
    el.shippingHint.textContent = count === 0
      ? `Free shipping on orders ${formatMoney(freeAt, cur)}+`
      : shipping === 0
        ? "You qualify for free shipping."
        : `Add ${formatMoney(freeAt - subtotal, cur)} more for free shipping.`;
    el.cartTotal.textContent = formatMoney(total, cur);

    // Budget bar
    el.budgetPrefix.textContent = cur === "USD" ? "$" : "₹";
    const budget = cur === "USD" ? cart.budget_usd : cart.budget_inr;
    if (budget && budget > 0) {
      el.clearBudgetBtn.classList.remove("hidden");
      el.budgetMeter.classList.remove("hidden");
      if (document.activeElement !== el.budgetInput) {
        el.budgetInput.value = String(budget);
      }
      const pct = Math.min(100, (total / budget) * 100);
      el.budgetFill.style.width = `${pct.toFixed(1)}%`;
      el.budgetFill.className = "budget-fill";
      el.budgetNote.className = "budget-note";

      if (total > budget) {
        el.budgetFill.classList.add("is-over");
        el.budgetNote.classList.add("is-over");
        el.budgetNote.textContent = `Over ${formatMoney(budget, cur)} budget by ${formatMoney(total - budget, cur)}`;
      } else if (pct >= 85) {
        el.budgetFill.classList.add("is-near");
        el.budgetNote.classList.add("is-near");
        el.budgetNote.textContent = `${formatMoney(budget - total, cur)} left of ${formatMoney(budget, cur)}`;
      } else {
        el.budgetNote.textContent = `${formatMoney(budget - total, cur)} left of ${formatMoney(budget, cur)}`;
      }
    } else {
      el.clearBudgetBtn.classList.add("hidden");
      el.budgetMeter.classList.add("hidden");
      if (document.activeElement !== el.budgetInput) {
        el.budgetInput.value = "";
      }
    }

    if (!cart.items || cart.items.length === 0) {
      el.cartItems.innerHTML = `<div class="cart-empty">Your cart is empty.<br>Search or browse the catalog to add items.</div>`;
      return;
    }

    el.cartItems.innerHTML = cart.items
      .map(
        (item) => `
      <div class="cart-item">
        <div class="cart-item-thumb">${productIconSvg(item)}</div>
        <div>
          <div class="cart-item-top">
            <span class="cart-item-name">${escapeHtml(item.name)}</span>
            <button type="button" class="cart-remove-btn" data-cart-action="remove" data-id="${escapeHtml(item.product_id)}" aria-label="Remove ${escapeHtml(item.name)}">&times;</button>
          </div>
          <div class="cart-item-bottom">
            <div class="qty-control">
              <button type="button" data-cart-action="update" data-id="${escapeHtml(item.product_id)}" data-qty="${item.quantity - 1}" aria-label="Decrease quantity">−</button>
              <span>${item.quantity}</span>
              <button type="button" data-cart-action="update" data-id="${escapeHtml(item.product_id)}" data-qty="${item.quantity + 1}" aria-label="Increase quantity">+</button>
            </div>
            <span class="cart-item-price">${formatMoney(cur === "USD" ? item.line_total_usd : item.line_total_inr, cur)}</span>
          </div>
        </div>
      </div>`
      )
      .join("");
  }

  function appendUserMessage(text) {
    el.chatWelcome.classList.add("hidden");
    const div = document.createElement("div");
    div.className = "msg msg-user";
    div.innerHTML = `<div class="msg-user-bubble">${escapeHtml(text)}</div>`;
    el.chatMessages.appendChild(div);
    scrollToBottom();
  }

  function appendLoadingMessage() {
    const div = document.createElement("div");
    div.className = "msg msg-assistant";
    div.innerHTML = `
      <div class="msg-assistant-head"><span class="msg-assistant-label">Tote</span></div>
      <div class="loading-dots">Checking catalog...</div>
    `;
    el.chatMessages.appendChild(div);
    scrollToBottom();
    return div;
  }

  function appendAssistantMessage(data) {
    const div = document.createElement("div");
    div.className = "msg msg-assistant";

    const tools = (data.tool_calls || []).map((t) => t.tool).filter((v, i, a) => a.indexOf(v) === i);
    const traceHtml = tools.length ? `<span class="tool-trace">${escapeHtml(tools.join(" · "))}</span>` : "";
    const noteHtml = data.fallback_note ? `<div class="fallback-note">${escapeHtml(data.fallback_note)}</div>` : "";
    const comparisonHtml = data.comparison ? renderComparison(data.comparison) : "";
    const orderHtml = data.order ? renderOrderCard(data.order) : "";
    const productsHtml = data.products && data.products.length && !data.comparison
      ? `<div class="product-grid">${data.products.map((p, idx) => renderProductCard(p, idx)).join("")}</div>`
      : "";

    div.innerHTML = `
      <div class="msg-assistant-head">
        <span class="msg-assistant-label">Tote</span>
        ${traceHtml}
      </div>
      ${noteHtml}
      <div class="msg-text">${renderMarkdownLite(data.reply || "")}</div>
      ${comparisonHtml}
      ${orderHtml}
      ${productsHtml}
    `;
    el.chatMessages.appendChild(div);
    scrollToBottom();
  }

  function scrollToBottom() {
    el.chatScroll.scrollTop = el.chatScroll.scrollHeight;
  }

  // API helpers
  async function apiJson(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || data.error || `Request failed (${resp.status})`);
    }
    return data;
  }

  async function sendChat(text) {
    const msg = text.trim();
    if (!msg) return;
    switchView("assistant");
    appendUserMessage(msg);
    el.chatInput.value = "";
    el.sendBtn.disabled = true;
    const loader = appendLoadingMessage();

    try {
      const data = await apiJson("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message: msg, session_id: sessionId, currency: state.currency }),
      });
      loader.remove();
      appendAssistantMessage(data);
      if (data.cart) renderCart(data.cart);
    } catch (err) {
      loader.remove();
      appendAssistantMessage({ reply: `Sorry, something went wrong: ${err.message}`, tool_calls: [] });
      showToast(err.message, true);
    } finally {
      el.sendBtn.disabled = false;
      el.chatInput.focus();
    }
  }

  async function cartAction(action, productId = null, quantity = 1) {
    try {
      const data = await apiJson("/api/cart", {
        method: "POST",
        body: JSON.stringify({
          action,
          product_id: productId,
          quantity,
          session_id: sessionId,
          currency: state.currency,
        }),
      });
      renderCart(data.cart);
      if (action === "add") {
        showToast(data.message || "Added to cart");
      } else if (action === "clear") {
        showToast("Cart cleared");
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function openProductModal(productId) {
    try {
      const data = await apiJson(`/api/products/${encodeURIComponent(productId)}`);
      const p = data.product;
      const out = p.stock <= 0;
      const tags = (p.tags || []).slice(0, 8).map((t) => `<span class="tag-pill">${escapeHtml(t)}</span>`).join("");

      el.modalBody.innerHTML = `
        <div class="modal-thumb">${productIconSvg(p)}</div>
        <div class="product-meta" style="margin-bottom:4px">
          <span>${escapeHtml(p.brand)} · ${escapeHtml(p.category)}</span>
          <span class="mono">${escapeHtml(p.id)}</span>
        </div>
        <h2 id="modalTitle" style="margin:0 0 6px;font-size:20px;letter-spacing:-0.02em">${escapeHtml(p.name)}</h2>
        <p style="margin:0 0 12px;color:var(--ink-secondary);line-height:1.5">${escapeHtml(p.description)}</p>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
          <span class="mono" style="font-size:18px;font-weight:500">${formatMoney(priceOf(p))}</span>
          <span class="stock-label ${out ? "stock-out" : p.stock <= 5 ? "stock-low" : "stock-ok"}">
            ${out ? "Out of stock" : `${p.stock} in stock`} · ★ ${Number(p.rating).toFixed(1)}
          </span>
        </div>
        <div style="font-size:12.5px;color:var(--ink-secondary)">Color: <strong>${escapeHtml(p.color)}</strong></div>
        <div class="tag-row">${tags}</div>
        <button type="button" class="btn-primary full-width" id="modalAddBtn" data-id="${escapeHtml(p.id)}" ${out ? "disabled" : ""}>
          ${out ? "Currently out of stock" : `Add to cart — ${formatMoney(priceOf(p))}`}
        </button>
      `;
      el.productModal.classList.remove("hidden");
      const addBtn = document.getElementById("modalAddBtn");
      if (addBtn) {
        addBtn.addEventListener("click", async () => {
          await cartAction("add", p.id, 1);
          el.productModal.classList.add("hidden");
        });
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function loadCatalog() {
    const params = new URLSearchParams({
      q: el.catalogSearch.value.trim(),
      currency: state.currency,
      sort: el.catalogSort.value,
      limit: "24",
    });
    if (el.catalogCategory.value) params.set("category", el.catalogCategory.value);

    try {
      const data = await apiJson(`/api/products?${params.toString()}`);
      state.catalog = data.products;
      el.catalogMeta.textContent = `Showing ${data.count} item${data.count === 1 ? "" : "s"}`;
      if (!data.products.length) {
        el.catalogGrid.innerHTML = `<p style="color:var(--ink-muted)">No items match that filter.</p>`;
        return;
      }
      el.catalogGrid.innerHTML = data.products.map((p) => renderProductCard(p)).join("");
    } catch (err) {
      el.catalogMeta.textContent = "Could not load catalog";
      showToast(err.message, true);
    }
  }

  async function loadOrders() {
    try {
      const data = await apiJson("/api/orders");
      state.orders = data.orders || [];
      el.ordersList.innerHTML = state.orders.map(renderOrderCard).join("");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function switchView(view) {
    state.activeView = view;
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.view === view);
    });
    document.getElementById("viewAssistant").classList.toggle("is-active", view === "assistant");
    document.getElementById("viewCatalog").classList.toggle("is-active", view === "catalog");
    document.getElementById("viewOrders").classList.toggle("is-active", view === "orders");
    if (view === "catalog") loadCatalog();
    if (view === "orders" && !state.orders.length) loadOrders();
  }

  function setCurrency(currency) {
    state.currency = currency;
    el.btnINR.classList.toggle("is-active", currency === "INR");
    el.btnUSD.classList.toggle("is-active", currency === "USD");
    if (state.cart) renderCart(state.cart);
    if (state.activeView === "catalog") loadCatalog();
  }

  function toggleCartDrawer(open) {
    el.cartSidebar.classList.toggle("is-open", open);
    el.drawerBackdrop.classList.toggle("is-open", open);
  }

  // Event wiring
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  document.getElementById("brandLink").addEventListener("click", (e) => {
    e.preventDefault();
    switchView("assistant");
  });

  el.btnINR.addEventListener("click", () => setCurrency("INR"));
  el.btnUSD.addEventListener("click", () => setCurrency("USD"));
  el.cartToggleBtn.addEventListener("click", () => toggleCartDrawer(true));
  el.closeCartBtn.addEventListener("click", () => toggleCartDrawer(false));
  el.drawerBackdrop.addEventListener("click", () => toggleCartDrawer(false));

  el.chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendChat(el.chatInput.value);
  });

  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => sendChat(chip.dataset.prompt));
  });

  el.resetChatBtn.addEventListener("click", async () => {
    await apiJson("/api/reset", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    });
    el.chatMessages.innerHTML = "";
    el.chatWelcome.classList.remove("hidden");
    const cart = await apiJson(`/api/cart?session_id=${encodeURIComponent(sessionId)}&currency=${state.currency}`);
    renderCart(cart);
    showToast("Session reset");
  });

  // Delegated product card clicks (chat + catalog)
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-action]");
    if (!btn) return;
    const action = btn.dataset.action;
    const id = btn.dataset.id;
    if (action === "add") cartAction("add", id, 1);
    if (action === "details") openProductModal(id);
  });

  // Delegated cart item buttons
  el.cartItems.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-cart-action]");
    if (!btn) return;
    const action = btn.dataset.cartAction;
    const id = btn.dataset.id;
    const qty = btn.dataset.qty !== undefined ? Number(btn.dataset.qty) : 1;
    cartAction(action, id, qty);
  });

  el.clearCartBtn.addEventListener("click", () => cartAction("clear"));

  el.budgetForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = Number(el.budgetInput.value);
    if (!raw || raw <= 0) {
      showToast("Enter a positive budget amount", true);
      return;
    }
    try {
      const data = await apiJson("/api/cart/budget", {
        method: "POST",
        body: JSON.stringify({ budget: raw, session_id: sessionId, currency: state.currency }),
      });
      renderCart(data.cart);
      showToast(`Budget set to ${formatMoney(raw)}`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  el.clearBudgetBtn.addEventListener("click", async () => {
    try {
      const data = await apiJson("/api/cart/budget", {
        method: "POST",
        body: JSON.stringify({ budget: null, session_id: sessionId, currency: state.currency }),
      });
      renderCart(data.cart);
      el.budgetInput.value = "";
    } catch (err) {
      showToast(err.message, true);
    }
  });

  el.checkBudgetBtn.addEventListener("click", () => {
    const budget = state.currency === "USD" ? state.cart?.budget_usd : state.cart?.budget_inr;
    const prompt = budget
      ? `Check my cart total against a ${formatMoney(budget)} budget`
      : `Check my cart total against a ${state.currency === "USD" ? "$30" : "₹2,500"} budget`;
    toggleCartDrawer(false);
    sendChat(prompt);
  });

  // Catalog filters
  let searchTimer = null;
  el.catalogSearch.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadCatalog, 180);
  });
  el.catalogCategory.addEventListener("change", loadCatalog);
  el.catalogSort.addEventListener("change", loadCatalog);

  // Order lookup form
  el.orderLookupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = el.orderLookupInput.value.trim();
    if (!id) return;
    try {
      const order = await apiJson(`/api/orders/${encodeURIComponent(id)}`);
      el.ordersList.innerHTML = renderOrderCard(order) + state.orders.filter((o) => o.order_id !== order.order_id).map(renderOrderCard).join("");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Modal close
  el.modalCloseBtn.addEventListener("click", () => el.productModal.classList.add("hidden"));
  el.productModal.addEventListener("click", (e) => {
    if (e.target === el.productModal) el.productModal.classList.add("hidden");
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      el.productModal.classList.add("hidden");
      toggleCartDrawer(false);
    }
  });

  // Boot
  async function init() {
    try {
      const [health, cart] = await Promise.all([
        apiJson("/api/health"),
        apiJson(`/api/cart?session_id=${encodeURIComponent(sessionId)}&currency=${state.currency}`),
      ]);
      el.modeBadge.textContent = health.mode || "local";
      renderCart(cart);
    } catch (err) {
      showToast("Could not connect to server", true);
    }
  }

  init();
})();
