(function () {
  const searchInput = document.getElementById("pos-search");
  const barcodeInput = document.getElementById("pos-barcode");
  const clearSearchButton = document.getElementById("pos-clear-search");
  const resultsContainer = document.getElementById("pos-results");
  const resultCountNode = document.getElementById("pos-result-count");
  const resultsPageNode = document.getElementById("pos-results-page");
  const resultsHelperNode = document.getElementById("pos-results-helper");
  const resultsPrevButton = document.getElementById("pos-results-prev");
  const resultsNextButton = document.getElementById("pos-results-next");
  const categoryFilterInput = document.getElementById("pos-category-filter");
  const categoryStrip = document.getElementById("pos-category-strip");
  const categoryPillNodes = Array.from(document.querySelectorAll("[data-category-value]"));
  const paymentButtonNodes = Array.from(document.querySelectorAll("[data-payment-method]"));
  const cartContainer = document.getElementById("pos-cart-lines");
  const totalNodes = document.querySelectorAll("[data-pos-total]");
  const cartItemCountDuplicateNode = document.getElementById("pos-cart-item-count-duplicate");
  const counterTotalNode = document.getElementById("pos-counter-total");
  const counterOrderCountNode = document.getElementById("pos-order-count");
  const creditCollectedNode = document.getElementById("pos-credit-collected");
  const counterProfitNode = document.getElementById("pos-counter-profit");
  const ledgerTotalNode = document.getElementById("pos-ledger-total");
  const allDailySalesNode = document.getElementById("pos-all-daily-sales");
  const allDailySalesLinesNode = document.getElementById("pos-all-daily-sales-lines");
  const foodSalesNode = document.getElementById("pos-food-sales");
  const breadSalesNode = document.getElementById("pos-bread-sales");
  const laundrySalesNode = document.getElementById("pos-laundry-sales");
  const equipmentSalesNode = document.getElementById("pos-equipment-sales");
  const areaLabelNode = document.getElementById("pos-area-label");
  const paymentMixNode = document.getElementById("pos-payment-mix");
  const momoCommissionRibbonNode = document.getElementById("pos-momo-commission-ribbon");
  const momoHandledRibbonNode = document.getElementById("pos-momo-handled-ribbon");
  const paymentLabelNode = document.getElementById("pos-payment-label");
  const summaryDateNode = document.getElementById("pos-summary-date");
  const summaryTotalNode = document.getElementById("pos-summary-total");
  const closeoutMetaNode = document.getElementById("pos-closeout-meta");
  const closeoutButton = document.getElementById("pos-closeout");
  const openingCashInput = document.getElementById("pos-opening-cash");
  const closingCashInput = document.getElementById("pos-closing-cash");
  const cashSalesNode = document.getElementById("pos-cash-sales");
  const creditCashNode = document.getElementById("pos-credit-cash");
  const creditCashRibbonNode = document.getElementById("pos-credit-cash-ribbon");
  const laundryCashNode = document.getElementById("pos-laundry-cash");
  const equipmentCashNode = document.getElementById("pos-equipment-cash");
  const laundryCollectionsRibbonNode = document.getElementById("pos-laundry-collections-ribbon");
  const equipmentCollectionsRibbonNode = document.getElementById("pos-equipment-collections-ribbon");
  const laundryCollectionsTotalNode = document.getElementById("pos-laundry-collection-total");
  const equipmentCollectionsTotalNode = document.getElementById("pos-equipment-collection-total");
  const laundryCollectionLinesNode = document.getElementById("pos-laundry-collection-lines");
  const equipmentCollectionLinesNode = document.getElementById("pos-equipment-collection-lines");
  const expectedCashNode = document.getElementById("pos-expected-cash");
  const expectedCashRibbonNode = document.getElementById("pos-expected-cash-ribbon");
  const totalCashToCountNode = document.getElementById("pos-total-cash-to-count");
  const cashVarianceNode = document.getElementById("pos-cash-variance");
  const orderDateInput = document.getElementById("pos-order-date");
  const areaFilterInput = document.getElementById("pos-area-filter");
  const paymentMethodInput = document.getElementById("pos-payment-method");
  const customerNameInput = document.getElementById("pos-customer-name");
  const customerPhoneInput = document.getElementById("pos-customer-phone");
  const notesInput = document.getElementById("pos-notes");
  const customerBox = document.querySelector(".pos-customer-box");
  const saveButton = document.getElementById("pos-save");
  const clearButton = document.getElementById("pos-clear");
  const historyBody = document.getElementById("pos-history-body");
  const statusNode = document.getElementById("pos-status");
  const offlineNoteNode = document.getElementById("pos-offline-note");
  const lastOrderNode = document.getElementById("pos-last-order-number");
  const lastReceiptLink = document.getElementById("pos-last-receipt");
  const posDesk = document.querySelector("[data-pos-desk]")?.dataset.posDesk || "general";
  const kitchenIssueMode = document.querySelector("[data-kitchen-issue-mode]")?.dataset.kitchenIssueMode === "yes";
  const kitchenBatchId = document.querySelector("[data-kitchen-batch-id]")?.dataset.kitchenBatchId || "";
  const kitchenMealInput = document.getElementById("pos-kitchen-meal-id");
  const canVoidOrders = document.querySelector("[data-can-void-orders]")?.dataset.canVoidOrders === "yes";
  const posWorkbench = document.querySelector(".pos-workbench");
  let creditCustomerDirectory = [];
  try {
    creditCustomerDirectory = JSON.parse(posWorkbench?.dataset.creditCustomerDirectory || "[]");
  } catch (_error) {
    creditCustomerDirectory = [];
  }

  if (!searchInput || !resultsContainer || !cartContainer || !saveButton) {
    return;
  }

  const state = {
    cart: [],
    searchTimer: null,
    latestResults: [],
    activeSearchRequest: 0,
    searchAbortController: null,
    productSearchCache: new Map(),
    resultPage: 0,
    currentSummary: null,
    isSaving: false,
    isSyncingOfflineSales: false,
    offlineCatalog: [],
    pendingSaleRequestId: "",
    pendingSaleFingerprint: ""
  };
  const RESULTS_PER_PAGE = 8;

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function formatCurrency(value) {
    return new Intl.NumberFormat("en-GH", {
      style: "currency",
      currency: "GHS",
      minimumFractionDigits: 2
    }).format(Number(value || 0)).replace("GHS", "GH₵");
  }

  function parseMoneyInput(input) {
    const value = Number.parseFloat(String(input?.value || "0").trim());
    return Number.isFinite(value) ? value : 0;
  }

  function syncMoneyInput(input, value) {
    if (!input) {
      return;
    }
    if (document.activeElement === input && input.dataset.dirty === "true") {
      return;
    }
    input.value = Number(value || 0).toFixed(2);
    input.dataset.dirty = "false";
  }

  function setStatus(message, type = "info") {
    if (!statusNode) {
      return;
    }
    statusNode.textContent = message || "";
    statusNode.className = type === "error" ? "danger-text" : "muted";
  }

  function getSelectedArea() {
    return areaFilterInput?.value?.trim() || "";
  }

  function getSelectedCategory() {
    return categoryFilterInput?.value?.trim() || "";
  }

  function getOrderDate() {
    return orderDateInput?.value || new Date().toISOString().slice(0, 10);
  }

  function isCreditSale() {
    return (paymentMethodInput?.value || "").trim().toLowerCase() === "credit";
  }

  function normalizeCreditPhone(value) {
    const digits = String(value || "").replace(/\D/g, "");
    return digits.startsWith("233") && digits.length === 12 ? `0${digits.slice(3)}` : digits;
  }

  function matchSavedCreditCustomer() {
    if (!isCreditSale()) {
      return;
    }
    const enteredName = (customerNameInput?.value || "").trim().toLowerCase();
    const enteredPhone = normalizeCreditPhone(customerPhoneInput?.value);
    const byPhone = enteredPhone
      ? creditCustomerDirectory.find((customer) => normalizeCreditPhone(customer.customerPhone) === enteredPhone)
      : null;
    const matchingNames = enteredName
      ? creditCustomerDirectory.filter((customer) => (
        String(customer.display || "").trim().toLowerCase() === enteredName
        || String(customer.customerName || "").trim().toLowerCase() === enteredName
      ))
      : [];
    const matchedCustomer = byPhone || (matchingNames.length === 1 ? matchingNames[0] : null);
    if (!matchedCustomer) {
      return;
    }
    if (customerNameInput) {
      customerNameInput.value = matchedCustomer.customerName || customerNameInput.value;
    }
    if (customerPhoneInput) {
      customerPhoneInput.value = normalizeCreditPhone(matchedCustomer.customerPhone) || customerPhoneInput.value;
    }
  }

  function syncCreditCustomerFields() {
    const requiresCustomer = isCreditSale();
    if (customerNameInput) {
      customerNameInput.required = requiresCustomer;
      customerNameInput.placeholder = requiresCustomer ? "Search saved customer or enter full name" : "Only if needed";
    }
    if (customerPhoneInput) {
      customerPhoneInput.required = requiresCustomer;
      customerPhoneInput.placeholder = requiresCustomer ? "Required for credit account" : "Optional contact";
    }
    if (requiresCustomer && customerBox) {
      customerBox.open = true;
    }
    if (customerBox) {
      customerBox.hidden = !requiresCustomer;
    }
    if (requiresCustomer) {
      matchSavedCreditCustomer();
    }
  }

  function setActiveButton(buttons, predicate) {
    buttons.forEach((button) => {
      button.classList.toggle("is-active", Boolean(predicate(button)));
    });
  }

  function syncCategoryPills() {
    const selectedCategory = getSelectedCategory();
    setActiveButton(categoryPillNodes, (button) => (button.dataset.categoryValue || "") === selectedCategory);
  }

  function getCartTotal() {
    return promotionTotals().reduce((sum, value) => sum + value, 0) / 100;
  }

  function promotionTotals() {
    const config = JSON.parse(document.getElementById('black-friday-config')?.textContent || '{}');
    const round = (n) => Math.round((Number(n) + Number.EPSILON) * 100);
    const totals = state.cart.map(x => round(x.quantity * x.unitPrice));
    const today = new Date().toLocaleDateString('en-CA', {timeZone:'Africa/Accra'});
    if (kitchenIssueMode || !['Cash','Mobile Money','Bank Transfer','Card'].includes(paymentMethodInput?.value)) return totals;
    state.cart.forEach((x, i) => {
      const offer = config.monthlyOffers?.[x.productId];
      if (offer && today >= offer.start && today <= offer.end && getOrderDate() >= offer.start && getOrderDate() <= offer.end && round(x.unitPrice) === round(offer.regular) && Number(x.costPrice) > 0 && offer.price >= Number(x.costPrice)) totals[i] = round(offer.price * x.quantity);
    });
    if (today < config.start || today > config.end || getOrderDate() < config.start || getOrderDate() > config.end) return totals;
    state.cart.forEach((x,i) => {
      if ((config.excludedProductIds || []).includes(x.productId)) return;
      const clearance = config.clearance;
      const day = getOrderDate();
      const offer = x.businessAreaId === 'groceries' && clearance &&
        today >= clearance.start && today <= clearance.end &&
        day >= clearance.start && day <= clearance.end &&
        Object.hasOwn(clearance.offers, x.sku) && clearance.offers[x.sku];
      if (offer) {
        const [regular, price] = offer;
        if (Number(x.costPrice) > 0 && price >= Number(x.costPrice) && price < x.unitPrice && round(x.unitPrice) === round(regular)) totals[i] = round(price*x.quantity);
        return;
      }
      const price = config.prices?.[x.name];
      if (Number(x.costPrice) > 0 && price >= Number(x.costPrice) && price < x.unitPrice && round(x.unitPrice) === round(config.normalPrices?.[x.name])) totals[i] = round(price*x.quantity);
    });
    (config.bundles || []).forEach(bundle => {
      const names = Object.keys(bundle.items);
      const indices = names.map(name => state.cart.map((x,i) => x.name === name && !(config.excludedProductIds || []).includes(x.productId) ? i : -1).filter(i => i >= 0));
      if (indices.some(list => list.length !== 1)) return;
      const packs = Math.min(...names.map((name,i) => Math.floor(state.cart[indices[i][0]].quantity / bundle.items[name])));
      const saving = (names.reduce((sum,name,i) => sum + round(state.cart[indices[i][0]].unitPrice * bundle.items[name]),0) - round(bundle.price))*packs;
      const first = indices[0][0], item = state.cart[first];
      if (packs > 0 && saving > 0 && totals[first]-saving > round(Number(item.costPrice || 0)*item.quantity)) totals[first] -= saving;
    });
    return totals;
  }

  function getCartItemCount() {
    return state.cart.reduce((sum, item) => sum + item.quantity, 0);
  }

  function saleFingerprint() {
    return JSON.stringify({
      orderDate: getOrderDate(),
      areaId: getSelectedArea(),
      desk: posDesk,
      transactionMode: kitchenIssueMode ? "kitchen-stock-issue" : "",
      kitchenBatchId: kitchenIssueMode ? kitchenBatchId : "",
      kitchenMealId: kitchenIssueMode ? (kitchenMealInput?.value || "") : "",
      paymentMethod: paymentMethodInput?.value || "Cash",
      customerName: customerNameInput?.value || "",
      customerPhone: customerPhoneInput?.value || "",
      notes: notesInput?.value || "",
      items: state.cart.map((item) => ({ productId: item.productId, quantity: item.quantity, unitPrice: item.unitPrice }))
    });
  }

  function nextSaleRequestId(fingerprint) {
    if (state.pendingSaleRequestId && state.pendingSaleFingerprint === fingerprint) {
      return state.pendingSaleRequestId;
    }
    const generatedId = window.crypto?.randomUUID?.()
      || `pos-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    state.pendingSaleRequestId = generatedId;
    state.pendingSaleFingerprint = fingerprint;
    return generatedId;
  }

  async function readApiResponse(response) {
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      return response.json();
    }
    await response.text();
    if (response.status === 503 || response.status === 504) {
      return { ok: false, error: "The server is reconnecting and could not confirm this sale. Check Recent POS Orders before pressing Save again." };
    }
    return { ok: false, error: "The sale could not be confirmed. Check Recent POS Orders before trying again." };
  }

  function getSelectedQuantity(productId) {
    const productKey = String(productId || "");
    if (!productKey) {
      return 0;
    }
    const match = state.cart.find((item) => String(item.productId || "") === productKey);
    return match ? Number(match.quantity || 0) : 0;
  }

  function setLastReceipt(order) {
    if (lastOrderNode) {
      lastOrderNode.textContent = order?.orderNumber || "No receipt yet";
    }
    if (!lastReceiptLink) {
      return;
    }
    if (order?.receiptUrl) {
      lastReceiptLink.href = order.receiptUrl;
      lastReceiptLink.classList.remove("is-disabled");
      lastReceiptLink.removeAttribute("aria-disabled");
    } else {
      lastReceiptLink.href = "#";
      lastReceiptLink.classList.add("is-disabled");
      lastReceiptLink.setAttribute("aria-disabled", "true");
    }
  }

  function shouldAutoPrintReceipt() {
    // Any customer credit POS sale needs a receipt, regardless of the selling area.
    // Retail cash/card/MoMo sales print automatically from GH₵20 upward.
    // Kitchen stock issues are internal movements, not customer sales receipts.
    if (kitchenIssueMode) {
      return false;
    }
    if (isCreditSale()) {
      return true;
    }
    return ["groceries", "food"].includes(posDesk) && getCartTotal() >= 20;
  }

  function openAutomaticReceiptWindow() {
    const receiptWindow = window.open("about:blank", "_blank", "popup=yes,width=420,height=760");
    if (receiptWindow) {
      receiptWindow.document.title = "Preparing OneRoot receipt";
      receiptWindow.document.body.textContent = "Preparing receipt...";
    }
    return receiptWindow;
  }

  function sendReceiptToAutomaticPrint(receiptWindow, receiptUrl) {
    if (!receiptWindow || receiptWindow.closed || !receiptUrl) {
      return false;
    }
    const separator = receiptUrl.includes("?") ? "&" : "?";
    receiptWindow.location.replace(`${receiptUrl}${separator}autoprint=1`);
    return true;
  }

  function renderCart() {
    const total = getCartTotal();
    const itemCount = getCartItemCount();

    totalNodes.forEach((node) => {
      node.textContent = formatCurrency(total);
    });
    if (cartItemCountDuplicateNode) {
      cartItemCountDuplicateNode.textContent = String(itemCount);
    }
    if (saveButton) {
      saveButton.disabled = state.cart.length === 0 || state.isSaving;
    }

    cartContainer.innerHTML = "";
    if (!state.cart.length) {
      cartContainer.innerHTML = "<div class='muted'>No items in cart yet.</div>";
      if (state.latestResults.length) {
        renderResults(state.latestResults, { resetPage: false });
      }
      return;
    }

    const quotedTotals = promotionTotals();
    state.cart.forEach((item, index) => {
      const line = document.createElement("div");
      line.className = "stack-list-item pos-cart-line";
      line.innerHTML = `
        <div class="pos-cart-line-head">
          <div>
            <strong>${escapeHtml(item.name)}</strong>
            <div class="muted">${escapeHtml(item.businessAreaLabel)}${item.category ? ` · ${escapeHtml(item.category)}` : ""}</div>
          </div>
          <strong>${formatCurrency(quotedTotals[index] / 100)}</strong>
        </div>
        <div class="pos-cart-line-controls">
          <div class="pos-qty-cluster">
            <button class="button subtle pos-qty-btn" type="button" data-action="decrease">-</button>
            <input type="number" min="1" step="1" value="${escapeHtml(item.quantity)}">
            <button class="button subtle pos-qty-btn" type="button" data-action="increase">+</button>
          </div>
          <span class="muted">${quotedTotals[index] < Math.round(item.quantity * item.unitPrice * 100) ? 'December offer applied · ' : ''}${formatCurrency(item.unitPrice)} regular unit price</span>
          <button class="text-button danger-text" type="button" data-action="remove">Remove</button>
        </div>
      `;

      line.querySelectorAll("button").forEach((button) => {
        button.addEventListener("click", () => {
          const action = button.getAttribute("data-action");
          if (action === "remove") {
            state.cart = state.cart.filter((entry) => entry.productId !== item.productId);
          }
          if (action === "increase") {
            item.quantity += 1;
          }
          if (action === "decrease") {
            item.quantity = Math.max(item.quantity - 1, 1);
          }
          renderCart();
        });
      });

      line.querySelector("input").addEventListener("input", (event) => {
        const nextQuantity = Math.max(Number(event.target.value || 1), 1);
        item.quantity = Number.isFinite(nextQuantity) ? nextQuantity : 1;
        renderCart();
      });

      cartContainer.appendChild(line);
    });

    if (state.latestResults.length) {
      renderResults(state.latestResults, { resetPage: false });
    }
  }

  function addProduct(product, quantity = 1) {
    const existing = state.cart.find((item) => item.productId === product.id);
    if (existing) {
      existing.quantity += quantity;
    } else {
      state.cart.push({
        productId: product.id,
        sku: product.sku,
        businessAreaId: product.businessAreaId,
        name: product.name,
        category: product.category,
        businessAreaLabel: product.businessAreaLabel,
        quantity,
        costPrice: Number(product.costPrice) || 0,
        unitPrice: Number(kitchenIssueMode ? product.costPrice : product.salesPrice) || 0
      });
    }
    renderCart();
    setStatus(`${product.name} added to cart.`);
  }

  function renderResults(products, { resetPage = true } = {}) {
    state.latestResults = Array.isArray(products) ? products : [];
    if (resetPage) {
      state.resultPage = 0;
    }
    const totalResults = state.latestResults.length;
    const totalPages = Math.max(1, Math.ceil(totalResults / RESULTS_PER_PAGE));
    state.resultPage = Math.min(state.resultPage, totalPages - 1);
    const startIndex = state.resultPage * RESULTS_PER_PAGE;
    const visibleResults = state.latestResults.slice(startIndex, startIndex + RESULTS_PER_PAGE);

    if (resultCountNode) {
      resultCountNode.textContent = totalResults
        ? `${totalResults} item${totalResults === 1 ? "" : "s"}`
        : "No items";
    }
    if (resultsPageNode) {
      resultsPageNode.textContent = totalResults ? `${state.resultPage + 1}/${totalPages}` : "No matches";
    }
    if (resultsHelperNode) {
      resultsHelperNode.textContent = totalResults
        ? `${startIndex + 1}-${Math.min(startIndex + visibleResults.length, totalResults)} of ${totalResults}.`
        : "Try another search.";
    }
    if (resultsPrevButton) {
      resultsPrevButton.disabled = state.resultPage <= 0;
    }
    if (resultsNextButton) {
      resultsNextButton.disabled = state.resultPage >= totalPages - 1 || totalResults === 0;
    }

    if (!totalResults) {
      resultsContainer.innerHTML = "<div class='mini-card'><strong>No item found</strong><small>Try another search.</small></div>";
      return;
    }

    resultsContainer.innerHTML = visibleResults
      .map((product) => {
        const selectedQuantity = getSelectedQuantity(product.id);
        return `
          <button class="pos-product-tile" type="button" data-product='${JSON.stringify(product).replaceAll("'", "&apos;")}'>
            <span class="pos-product-top">
              <img class="product-thumb pos-product-thumb" src="${escapeHtml(product.imageUrl || "/assets/oneroot-icon-transparent.png")}" alt="${escapeHtml(product.name)}" onerror="this.onerror=null;this.src='/assets/oneroot-icon-transparent.png'">
              <span class="pos-product-meta">
                <small class="pos-product-stock">${escapeHtml(product.stockLabel || (product.trackInventory ? `Stock ${product.quantityOnHand ?? 0}` : "Service"))}</small>
                <small class="pos-product-area">${escapeHtml(product.category || "General")}</small>
                ${selectedQuantity > 0 ? `<small class="pos-product-selected">In Cart x${escapeHtml(String(selectedQuantity))}</small>` : ""}
              </span>
            </span>
            <strong class="pos-product-name">${escapeHtml(product.name)}</strong>
            <span class="pos-product-footer">
              <strong class="pos-product-price">${formatCurrency(kitchenIssueMode ? product.costPrice : product.salesPrice)}${kitchenIssueMode ? " cost" : ""}</strong>
              <span class="pos-product-add">Add</span>
            </span>
          </button>
        `;
      })
      .join("");

    resultsContainer.querySelectorAll("[data-product]").forEach((button) => {
      button.addEventListener("click", () => {
        const product = JSON.parse(button.getAttribute("data-product").replaceAll("&apos;", "'"));
        addProduct(product);
      });
    });
  }

  function offlineStore() {
    return window.OneRootOffline?.isAvailable?.() ? window.OneRootOffline : null;
  }

  function searchableProductText(product) {
    return [
      product?.name,
      product?.sku,
      product?.barcode,
      product?.category,
      product?.businessAreaLabel,
      product?.businessAreaId
    ].join(" ").toLowerCase();
  }

  function filterOfflineCatalog(products, query) {
    const needle = String(query || "").trim().toLowerCase();
    const selectedArea = getSelectedArea();
    const selectedCategory = getSelectedCategory();
    return (products || []).filter((product) => {
      if (selectedArea && String(product.businessAreaId || "") !== selectedArea) return false;
      if (selectedCategory && String(product.category || "") !== selectedCategory) return false;
      return !needle || searchableProductText(product).includes(needle);
    });
  }

  async function loadOfflineCatalog() {
    const store = offlineStore();
    if (!store || kitchenIssueMode) return [];
    if (state.offlineCatalog.length) return state.offlineCatalog;
    try {
      state.offlineCatalog = await store.getCatalog(posDesk);
    } catch (_error) {
      state.offlineCatalog = [];
    }
    return state.offlineCatalog;
  }

  async function cacheOfflineCatalog() {
    const store = offlineStore();
    if (!store || kitchenIssueMode || !navigator.onLine) return;
    const url = new URL("/app/api/pos/products", window.location.origin);
    url.searchParams.set("desk", posDesk);
    url.searchParams.set("offline", "1");
    try {
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok || !Array.isArray(payload.products)) return;
      state.offlineCatalog = payload.products;
      await store.putCatalog(posDesk, payload.products);
    } catch (_error) {
      // A failed refresh must not remove the last known catalogue.
    }
  }

  async function renderOfflineStatus() {
    const store = offlineStore();
    if (!offlineNoteNode || !store || kitchenIssueMode) return;
    let pendingSales = [];
    try {
      pendingSales = await store.pendingSales(posDesk);
    } catch (_error) {
      pendingSales = [];
    }
    const waiting = pendingSales.length;
    const needsAttention = pendingSales.filter((sale) => sale.status === "needs-attention").length;
    offlineNoteNode.hidden = navigator.onLine && waiting === 0;
    if (offlineNoteNode.hidden) return;
    if (!navigator.onLine) {
      offlineNoteNode.textContent = waiting
        ? `Offline: ${waiting} standard counter sale${waiting === 1 ? " is" : "s are"} waiting to sync. Keep this POS screen open and reconnect when you can.`
        : "Offline: search the saved product catalogue and save standard counter sales. They will sync when the internet returns.";
      return;
    }
    offlineNoteNode.textContent = needsAttention
      ? `${waiting} counter sale${waiting === 1 ? " is" : "s are"} stored on this device. ${needsAttention} needs a live review before it can be posted; the rest will retry automatically.`
      : `${waiting} counter sale${waiting === 1 ? " is" : "s are"} waiting to sync. OneRoot is retrying automatically.`;
  }

  function canQueueOfflineSale(payload) {
    const method = String(payload?.paymentMethod || "").trim().toLowerCase();
    return !kitchenIssueMode && ["cash", "mobile money", "bank transfer", "card", "credit"].includes(method);
  }

  async function queueOfflineSale(payload, reason) {
    if (getCartTotal() < state.cart.reduce((sum,x) => sum+x.quantity*x.unitPrice,0)-0.005) {
      setStatus('Promotional offers require an online checkout. Reconnect before collecting payment.', 'error');
      return false;
    }
    if (String(payload.paymentMethod || "").trim().toLowerCase() === "credit" && !paymentMethodInput?.querySelector('option[value="Credit"]')) {
      setStatus("Only the owner can enter a credit sale. Ask the owner to complete it.", "error");
      return false;
    }
    const store = offlineStore();
    if (!store || !canQueueOfflineSale(payload)) {
      const explanation = kitchenIssueMode
        ? "Kitchen stock issues require a live connection so production cost and inventory remain correct."
        : "Offline POS can save Cash, Mobile Money, Bank Transfer, Card, or Credit sales only. Unpaid sales require a live connection.";
      setStatus(explanation, "error");
      return false;
    }
    const queuedTotal = getCartTotal();
    await store.queueSale(posDesk, payload);
    state.pendingSaleRequestId = "";
    state.pendingSaleFingerprint = "";
    state.cart = [];
    renderCart();
    resetDraftFields();
    setLastReceipt(null);
    await renderOfflineStatus();
    setStatus(`Saved offline at ${formatCurrency(queuedTotal)}. It has no final receipt yet and will sync automatically when OneRoot reconnects.${reason ? ` ${reason}` : ""}`);
    return true;
  }

  async function syncOfflineSales({ announce = false } = {}) {
    const store = offlineStore();
    if (!store || kitchenIssueMode || !navigator.onLine || state.isSyncingOfflineSales) return;
    const savedSales = await store.pendingSales(posDesk);
    const pendingSales = savedSales.filter((sale) => sale.status !== "needs-attention");
    if (!pendingSales.length) {
      await renderOfflineStatus();
      return;
    }
    state.isSyncingOfflineSales = true;
    let synced = 0;
    let needsAttention = 0;
    try {
      for (const queuedSale of pendingSales) {
        let response;
        let result;
        try {
          response = await fetch("/app/api/pos/orders", {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json", Accept: "application/json" },
            body: JSON.stringify(queuedSale.payload)
          });
          result = await readApiResponse(response);
        } catch (_error) {
          break;
        }
        if (response.ok && result.ok) {
          await store.removeQueuedSale(queuedSale.id);
          synced += 1;
          continue;
        }
        if (response.status >= 400 && response.status < 500) {
          await store.updateQueuedSale(queuedSale.id, {
            status: "needs-attention",
            lastError: result.error || "This sale needs a live review before it can sync."
          });
          needsAttention += 1;
          continue;
        }
        break;
      }
      if (synced) {
        await refreshSummary();
        await cacheOfflineCatalog();
      }
    } finally {
      state.isSyncingOfflineSales = false;
      await renderOfflineStatus();
    }
    if (synced || (announce && needsAttention)) {
      setStatus(
        needsAttention
          ? `${synced} offline sale${synced === 1 ? "" : "s"} synced. ${needsAttention} needs live review before it can be posted.`
          : `${synced} offline sale${synced === 1 ? "" : "s"} synced to the live counter.`
      );
    }
  }

  async function fetchProducts(query) {
    const requestId = state.activeSearchRequest + 1;
    state.activeSearchRequest = requestId;
    state.searchAbortController?.abort();
    state.searchAbortController = new AbortController();
    const url = new URL("/app/api/pos/products", window.location.origin);
    const area = getSelectedArea();
    const category = getSelectedCategory();
    url.searchParams.set("desk", posDesk);
    if (kitchenIssueMode) {
      url.searchParams.set("mode", "kitchen-issue");
    }
    const cacheKey = JSON.stringify({ query, area, category, posDesk, kitchenIssueMode });
    if (query) {
      url.searchParams.set("q", query);
    }
    if (area) {
      url.searchParams.set("area", area);
    }
    if (category) {
      url.searchParams.set("category", category);
    }
    if (state.productSearchCache.has(cacheKey)) {
      return state.productSearchCache.get(cacheKey);
    }

    if (!navigator.onLine && !kitchenIssueMode) {
      const catalogue = await loadOfflineCatalog();
      if (!catalogue.length) {
        setStatus("No saved catalogue is available on this device yet. Reconnect once to prepare offline POS.", "error");
        return [];
      }
      const products = filterOfflineCatalog(catalogue, query);
      state.productSearchCache.set(cacheKey, products);
      setStatus("Offline catalogue in use. Standard sales will wait safely to sync.");
      return products;
    }

    let response;
    let payload;
    try {
      response = await fetch(url, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
        signal: state.searchAbortController.signal
      });
      payload = await response.json();
    } catch (error) {
      if (error?.name === "AbortError") {
        return null;
      }
      if (!kitchenIssueMode) {
        const catalogue = await loadOfflineCatalog();
        if (catalogue.length) {
          const products = filterOfflineCatalog(catalogue, query);
          state.productSearchCache.set(cacheKey, products);
          setStatus("The live product search is unavailable. Showing the saved catalogue while OneRoot reconnects.");
          return products;
        }
      }
      setStatus("Products could not be loaded right now.", "error");
      return null;
    }
    if (requestId !== state.activeSearchRequest) {
      return null;
    }
    if (!response.ok || !payload.ok) {
      setStatus(payload.error || "Products could not be loaded.", "error");
      return null;
    }
    const products = payload.products || [];
    state.productSearchCache.set(cacheKey, products);
    return products;
  }

  async function searchProducts(query) {
    if (resultsHelperNode) {
      resultsHelperNode.textContent = "Searching...";
    }
    const products = await fetchProducts(query);
    if (!products) {
      return;
    }
    renderResults(products);
  }

  async function addByBarcode(rawCode) {
    const code = String(rawCode || "").trim();
    if (!code) {
      return;
    }
    setStatus("Looking up scanned item...");
    const products = await fetchProducts(code);
    renderResults(products);
    const exactMatch = products.find((product) => {
      const barcode = String(product.barcode || "").trim().toLowerCase();
      const sku = String(product.sku || "").trim().toLowerCase();
      const name = String(product.name || "").trim().toLowerCase();
      const needle = code.toLowerCase();
      return barcode === needle || sku === needle || name === needle;
    }) || products[0];

    if (!exactMatch) {
      setStatus(`No product matched ${code}.`, "error");
      return;
    }

    addProduct(exactMatch);
    if (barcodeInput) {
      barcodeInput.value = "";
    }
    if (searchInput) {
      searchInput.focus();
      searchInput.select();
    }
  }

  function paymentMixText(paymentMix) {
    const entries = Object.entries(paymentMix || {});
    return entries.length
      ? entries.map(([label, amount]) => `${label} ${formatCurrency(amount)}`).join(" · ")
      : "No payment mix recorded yet.";
  }

  function renderPaymentMix(paymentMix) {
    if (!paymentMixNode) {
      return;
    }
    paymentMixNode.textContent = paymentMixText(paymentMix);
  }

  function renderAllDailySalesBreakdown(summary) {
    const commissionCashNode = document.getElementById("pos-momo-commission-cash");
    if (commissionCashNode) commissionCashNode.textContent = formatCurrency(summary.momoCommissionCashTotal || 0);
    if (allDailySalesNode) {
      allDailySalesNode.textContent = formatCurrency(summary.allDailySalesTotal ?? summary.dailySalesLedgerTotal);
    }
    if (!allDailySalesLinesNode) {
      return;
    }
    const rows = Array.isArray(summary.allDailySalesBreakdown) ? summary.allDailySalesBreakdown : [];
    allDailySalesLinesNode.innerHTML = rows.length
      ? rows.map((row) => `<li><span>${escapeHtml(row.areaLabel || "Business area")}</span><strong>${formatCurrency(row.salesAmount)}</strong></li>`).join("")
      : "<li><span>No daily sales have been recorded yet.</span></li>";
  }

  function renderServiceCollections(summary) {
    if (laundryCashNode) {
      laundryCashNode.textContent = formatCurrency(summary.laundryCashCollectionsTotal);
    }
    if (laundryCollectionsRibbonNode) {
      laundryCollectionsRibbonNode.textContent = formatCurrency(summary.laundryCollectionsTotal);
    }
    if (equipmentCashNode) {
      equipmentCashNode.textContent = formatCurrency(summary.equipmentCashCollectionsTotal);
    }
    if (equipmentCollectionsRibbonNode) {
      equipmentCollectionsRibbonNode.textContent = formatCurrency(summary.equipmentCollectionsTotal);
    }
    if (laundryCollectionsTotalNode) {
      laundryCollectionsTotalNode.textContent = formatCurrency(summary.laundryCollectionsTotal);
    }
    if (equipmentCollectionsTotalNode) {
      equipmentCollectionsTotalNode.textContent = formatCurrency(summary.equipmentCollectionsTotal);
    }
    const renderRows = (node, rows, emptyMessage) => {
      if (!node) return;
      const safeRows = Array.isArray(rows) ? rows : [];
      node.innerHTML = safeRows.length
        ? safeRows.map((row) => `<li><span>${escapeHtml(row.customerName || "Customer")} · ${escapeHtml(row.serviceItem || "Service")} · ${escapeHtml(row.paymentMethod || "Payment")}</span><strong>${formatCurrency(row.amount)}</strong></li>`).join("")
        : `<li><span>${escapeHtml(emptyMessage)}</span></li>`;
    };
    renderRows(laundryCollectionLinesNode, summary.laundryCollections, "No laundry payment has been received today.");
    renderRows(equipmentCollectionLinesNode, summary.equipmentCollections, "No equipment payment has been received today.");
  }

  function renderMobileMoneyCounter(summary) {
    if (momoCommissionRibbonNode) {
      momoCommissionRibbonNode.textContent = formatCurrency(summary.mobileMoneyCommissionEarned);
    }
    if (momoHandledRibbonNode) {
      momoHandledRibbonNode.textContent = formatCurrency(summary.mobileMoneyHandledValue);
    }
  }

  function buildHistoryRowMarkup(order) {
    return `
      <tr>
        <td>${escapeHtml(order.orderNumber)}</td>
        <td>${escapeHtml(order.orderDate)}</td>
        <td>${escapeHtml(order.customerName || "Walk-in")}</td>
        <td>
          <strong>${escapeHtml(order.itemCount)}</strong>
          <span class="table-secondary">${escapeHtml(order.itemSummary || "Item names will appear here after save.")}</span>
        </td>
        <td>${escapeHtml(order.paymentMethod || "Unspecified")}</td>
        <td>${formatCurrency(order.totalAmount)}</td>
        <td>
          <div class="row-actions pos-history-actions">
            ${order.receiptUrl ? `<a class="table-link" href="${escapeHtml(order.receiptUrl)}" target="_blank" rel="noopener">Receipt</a>` : ""}
            ${order.id && canVoidOrders ? `<button class="text-button danger-text" type="button" data-action="delete-order" data-order-id="${escapeHtml(order.id)}" data-order-number="${escapeHtml(order.orderNumber)}">Void</button>` : ""}
          </div>
        </td>
      </tr>
    `;
  }

  function renderHistory(orders) {
    if (!historyBody) {
      return;
    }
    if (!orders || !orders.length) {
      historyBody.innerHTML = "<tr><td colspan='7' class='history-empty'>No POS orders saved yet.</td></tr>";
      return;
    }
    historyBody.innerHTML = orders.map(buildHistoryRowMarkup).join("");
  }

  function renderSummary(summary) {
    if (!summary) {
      return;
    }
    state.currentSummary = summary;
    if (counterTotalNode) {
      counterTotalNode.textContent = formatCurrency(summary.deskSalesTotal ?? summary.counterCollectionsTotal ?? summary.totalAmount);
    }
    if (counterOrderCountNode) {
      counterOrderCountNode.textContent = String(summary.orderCount || 0);
    }
    if (creditCollectedNode) {
      creditCollectedNode.textContent = formatCurrency(summary.creditCollectionsTotal);
    }
    if (counterProfitNode) {
      counterProfitNode.textContent = formatCurrency(summary.deskProfitTotal ?? (Number(summary.profitAmount || 0) + Number(summary.breadSalesProfit || 0)));
    }
    if (ledgerTotalNode) {
      ledgerTotalNode.textContent = formatCurrency(summary.dailySalesLedgerTotal);
    }
    if (foodSalesNode) {
      foodSalesNode.textContent = formatCurrency(summary.foodSalesTotal);
    }
    if (breadSalesNode) {
      breadSalesNode.textContent = formatCurrency(summary.breadSalesTotal);
    }
    if (laundrySalesNode) {
      laundrySalesNode.textContent = formatCurrency(summary.laundrySalesTotal);
    }
    if (equipmentSalesNode) {
      equipmentSalesNode.textContent = formatCurrency(summary.equipmentSalesTotal);
    }
    renderMobileMoneyCounter(summary);
    if (areaLabelNode) {
      areaLabelNode.textContent = summary.areaLabel || "All POS Areas";
    }
    if (summaryDateNode) {
      summaryDateNode.textContent = summary.orderDate;
    }
    if (summaryTotalNode) {
      summaryTotalNode.textContent = formatCurrency(summary.totalAmount);
    }
    if (cashSalesNode) {
      cashSalesNode.textContent = formatCurrency(summary.cashSalesTotal);
    }
    if (creditCashNode) {
      creditCashNode.textContent = formatCurrency(summary.creditCashCollectionsTotal);
    }
    if (creditCashRibbonNode) {
      creditCashRibbonNode.textContent = formatCurrency(summary.creditCashCollectionsTotal);
    }
    renderServiceCollections(summary);
    syncMoneyInput(openingCashInput, summary.openingCash);
    syncMoneyInput(closingCashInput, summary.closingCashCounted);
    renderCloseoutPreview(summary);
    if (closeoutMetaNode) {
      closeoutMetaNode.textContent = summary.lastCloseout
        ? `Last closeout saved ${String(summary.lastCloseout.closedAt || "").slice(0, 16).replace("T", " ")} by ${summary.lastCloseout.closedBy || "staff"}. POS ${formatCurrency(summary.lastCloseout.totalAmount)} · Credit collected ${formatCurrency(summary.lastCloseout.creditCollectionsTotal)} · All business sales ${formatCurrency(summary.lastCloseout.allDailySalesTotal ?? summary.lastCloseout.dailySalesLedgerTotal)}.`
        : "No closeout has been saved for this counter day yet.";
    }
    if (closeoutButton) {
      closeoutButton.textContent = summary.lastCloseout ? "Update Close Counter" : "Close Counter";
    }
    renderPaymentMix(summary.paymentMix);
    renderAllDailySalesBreakdown(summary);
    renderHistory(summary.orders || []);
  }

  function renderCloseoutPreview(summary = state.currentSummary) {
    if (!summary) {
      return;
    }
    const openingCash = parseMoneyInput(openingCashInput);
    const countedClose = parseMoneyInput(closingCashInput);
    const salesAndServiceCash = Number(summary.salesAndServiceCashTotal ?? summary.cashSalesTotal ?? 0);
    const creditCash = Number(summary.creditCashCollectionsTotal ?? 0);
    const salesCashExpected = openingCash + salesAndServiceCash;
    const totalCashToCount = salesCashExpected + creditCash;
    const variance = countedClose - totalCashToCount;
    if (expectedCashNode) {
      expectedCashNode.textContent = formatCurrency(salesCashExpected);
    }
    if (expectedCashRibbonNode) {
      expectedCashRibbonNode.textContent = formatCurrency(salesCashExpected);
    }
    if (totalCashToCountNode) {
      totalCashToCountNode.textContent = formatCurrency(totalCashToCount);
    }
    if (cashVarianceNode) {
      cashVarianceNode.textContent = formatCurrency(variance);
      cashVarianceNode.classList.toggle("danger-text", Math.abs(variance) > 0.009);
    }
  }

  async function refreshSummary() {
    if (!navigator.onLine) {
      await renderOfflineStatus();
      return;
    }
    const url = new URL("/app/api/pos/summary", window.location.origin);
    url.searchParams.set("orderDate", getOrderDate());
    const area = getSelectedArea();
    url.searchParams.set("desk", posDesk);
    if (area) {
      url.searchParams.set("area", area);
    }

    try {
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });
      const payload = await readApiResponse(response);
      if (!response.ok || !payload.ok) {
        setStatus(payload.error || "POS summary could not be loaded.", "error");
        return;
      }
      renderSummary(payload.summary);
    } catch (_error) {
      await renderOfflineStatus();
      setStatus("Live totals cannot be refreshed right now. Your queued counter sales remain safe on this device.", "error");
    }
  }

  function resetDraftFields() {
    if (customerNameInput) {
      customerNameInput.value = "";
    }
    if (customerPhoneInput) {
      customerPhoneInput.value = "";
    }
    if (notesInput) {
      notesInput.value = "";
    }
  }

  function queueProductSearch() {
    window.clearTimeout(state.searchTimer);
    state.searchTimer = window.setTimeout(() => {
      void searchProducts(searchInput.value.trim());
    }, 80);
  }

  async function deleteSavedOrder(orderId, orderNumber, reason) {
    const response = await fetch(`/app/api/pos/orders/${encodeURIComponent(orderId)}`, {
      method: "DELETE",
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "X-OneRoot-Area": getSelectedArea(),
        "X-OneRoot-Desk": posDesk
      },
      body: JSON.stringify({ reason })
    });
    const result = await response.json();
    if (!response.ok || !result.ok) {
      setStatus(result.error || "The POS order could not be deleted.", "error");
      return;
    }
    if (lastOrderNode?.textContent === orderNumber) {
      setLastReceipt(null);
    }
    if (result.summary) {
      renderSummary(result.summary);
    } else {
      await refreshSummary();
    }
    setStatus(`${result.deleted.orderNumber} voided and added to the audit trail.`);
  }

  searchInput.addEventListener("input", queueProductSearch);

  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && state.latestResults.length === 1) {
      event.preventDefault();
      addProduct(state.latestResults[0]);
      searchInput.select();
    }
  });

  barcodeInput?.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") {
      return;
    }
    event.preventDefault();
    void addByBarcode(barcodeInput.value);
  });

  clearSearchButton?.addEventListener("click", () => {
    searchInput.value = "";
    if (barcodeInput) {
      barcodeInput.value = "";
    }
    void searchProducts("");
    searchInput.focus();
  });

  areaFilterInput?.addEventListener("change", () => {
    void searchProducts(searchInput.value.trim());
    void refreshSummary();
  });

  categoryFilterInput?.addEventListener("change", () => {
    syncCategoryPills();
    void searchProducts(searchInput.value.trim());
  });

  categoryStrip?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-category-value]");
    if (!button || !categoryFilterInput) {
      return;
    }
    const nextCategory = button.dataset.categoryValue || "";
    categoryFilterInput.value = nextCategory;
    syncCategoryPills();
    void searchProducts(searchInput.value.trim());
  });

  resultsPrevButton?.addEventListener("click", () => {
    if (state.resultPage <= 0) {
      return;
    }
    state.resultPage -= 1;
    renderResults(state.latestResults, { resetPage: false });
  });

  resultsNextButton?.addEventListener("click", () => {
    const totalPages = Math.max(1, Math.ceil(state.latestResults.length / RESULTS_PER_PAGE));
    if (state.resultPage >= totalPages - 1) {
      return;
    }
    state.resultPage += 1;
    renderResults(state.latestResults, { resetPage: false });
  });

  orderDateInput?.addEventListener("change", () => {
    void refreshSummary();
  });

  paymentMethodInput?.addEventListener("change", () => {
    if (paymentLabelNode) {
      paymentLabelNode.textContent = paymentMethodInput.value || "Cash";
    }
    setActiveButton(paymentButtonNodes, (button) => button.dataset.paymentMethod === paymentMethodInput.value);
    syncCreditCustomerFields();
    renderCart();
  });

  customerNameInput?.addEventListener("change", matchSavedCreditCustomer);
  customerNameInput?.addEventListener("blur", matchSavedCreditCustomer);
  customerPhoneInput?.addEventListener("change", matchSavedCreditCustomer);
  customerPhoneInput?.addEventListener("blur", matchSavedCreditCustomer);

  paymentButtonNodes.forEach((button) => {
    button.addEventListener("click", () => {
      const paymentMethod = button.dataset.paymentMethod || "Cash";
      if (paymentMethodInput) {
        paymentMethodInput.value = paymentMethod;
        paymentMethodInput.dispatchEvent(new Event("change"));
      }
    });
  });

  clearButton?.addEventListener("click", () => {
    state.cart = [];
    renderCart();
    setStatus("Cart cleared.");
  });

  [openingCashInput, closingCashInput].forEach((input) => {
    input?.addEventListener("input", () => {
      input.dataset.dirty = "true";
      renderCloseoutPreview();
    });
  });

  closeoutButton?.addEventListener("click", async () => {
    if (!navigator.onLine) {
      setStatus("Reconnect before closing the counter so all live sales and cash controls are confirmed.", "error");
      return;
    }
    closeoutButton.disabled = true;
    setStatus("Saving counter closeout...");
    const response = await fetch("/app/api/pos/closeout", {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json"
      },
      body: JSON.stringify({
        orderDate: getOrderDate(),
        areaId: getSelectedArea(),
        desk: posDesk,
        openingCash: parseMoneyInput(openingCashInput),
        closingCashCounted: parseMoneyInput(closingCashInput)
      })
    });
    const result = await response.json();
    closeoutButton.disabled = false;
    if (!response.ok || !result.ok) {
      setStatus(result.error || "The closeout could not be saved.", "error");
      return;
    }
    renderSummary(result.summary);
    const attendanceNote = result.attendanceMessage ? ` ${result.attendanceMessage}` : "";
    setStatus(`Counter closeout saved for ${result.closeout.areaLabel} at ${formatCurrency(result.closeout.totalAmount)}. Variance ${formatCurrency(result.closeout.cashVariance)}.${attendanceNote}`);
    if (result.attendanceRedirect) {
      window.setTimeout(() => {
        window.location.href = result.attendanceRedirect;
      }, 900);
    }
  });

  historyBody?.addEventListener("click", async (event) => {
    const button = event.target.closest('[data-action="delete-order"]');
    if (!button) {
      return;
    }
    const orderId = button.getAttribute("data-order-id") || "";
    const orderNumber = button.getAttribute("data-order-number") || "This POS order";
    if (!orderId) {
      return;
    }
    const reason = window.prompt(`Enter the reason for voiding ${orderNumber}. This will be saved in the audit trail.`);
    if (!reason || !reason.trim()) {
      return;
    }
    button.disabled = true;
    setStatus(`Deleting ${orderNumber}...`);
    try {
      await deleteSavedOrder(orderId, orderNumber, reason.trim());
    } finally {
      button.disabled = false;
    }
  });

  saveButton.addEventListener("click", async () => {
    if (!state.cart.length) {
      setStatus("Add at least one item before saving.", "error");
      return;
    }
    if (isCreditSale() && !customerNameInput?.value?.trim()) {
      if (customerBox) {
        customerBox.open = true;
      }
      setStatus("Enter the customer name before saving a credit sale.", "error");
      customerNameInput?.focus();
      return;
    }
    if (isCreditSale() && !normalizeCreditPhone(customerPhoneInput?.value)) {
      if (customerBox) {
        customerBox.open = true;
      }
      setStatus("Enter the customer's mobile number. It keeps their credit balance and later payments together.", "error");
      customerPhoneInput?.focus();
      return;
    }

    if (isCreditSale() && !paymentMethodInput?.querySelector('option[value="Credit"]')) {
      setStatus("Only the owner can enter a credit sale. Ask the owner to complete it.", "error");
      return;
    }
    state.isSaving = true;
    saveButton.disabled = true;
    setStatus(kitchenIssueMode ? "Issuing ingredients to kitchen..." : "Saving sale...");

    const fingerprint = saleFingerprint();
    const payload = {
      orderDate: getOrderDate(),
      areaId: getSelectedArea(),
      desk: posDesk,
      transactionMode: kitchenIssueMode ? "kitchen-stock-issue" : "",
      kitchenBatchId: kitchenIssueMode ? kitchenBatchId : "",
      kitchenMealId: kitchenIssueMode ? (kitchenMealInput?.value || "") : "",
      paymentMethod: paymentMethodInput?.value,
      customerName: customerNameInput?.value,
      customerPhone: customerPhoneInput?.value,
      notes: notesInput?.value,
      requestId: nextSaleRequestId(fingerprint),
      items: state.cart.map((item) => ({
        productId: item.productId,
        quantity: item.quantity,
        unitPrice: item.unitPrice
      }))
    };

    let saved = false;
    let automaticPrintRequested = false;
    let automaticReceiptWindow = null;
    try {
      if (!navigator.onLine) {
        await queueOfflineSale(payload);
        return;
      }

      // Open the receipt tab while this click still has browser user activation.
      // It is filled and printed only after the sale is confirmed by the server.
      automaticPrintRequested = shouldAutoPrintReceipt();
      automaticReceiptWindow = automaticPrintRequested ? openAutomaticReceiptWindow() : null;
      const response = await fetch("/app/api/pos/orders", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json"
        },
        body: JSON.stringify(payload)
      });
      const result = await readApiResponse(response);

      if (!response.ok || !result.ok) {
        automaticReceiptWindow?.close();
        if (response.status >= 500 || !navigator.onLine) {
          const queued = await queueOfflineSale(payload, "The live server did not confirm it yet.");
          if (queued) return;
        }
        setStatus(result.error || "The sale could not be saved.", "error");
        return;
      }

      saved = true;
      state.pendingSaleRequestId = "";
      state.pendingSaleFingerprint = "";
      state.cart = [];
      renderCart();
      resetDraftFields();
      setLastReceipt(kitchenIssueMode ? null : (result.order || null));
      if (result.summary) {
        renderSummary(result.summary);
      } else {
        await refreshSummary();
      }
      const retryNote = result.alreadySaved ? " It was already saved and was not duplicated." : "";
      const automaticPrintStarted = automaticPrintRequested
        && sendReceiptToAutomaticPrint(automaticReceiptWindow, result.order?.receiptUrl);
      const printNote = automaticPrintRequested
        ? (automaticPrintStarted
          ? " Receipt print opened automatically."
          : " Receipt is ready. The print window was blocked, so use Last receipt to print it.")
        : "";
      setStatus(
        kitchenIssueMode
          ? `${result.orderNumber} issued to ${kitchenMealInput?.selectedOptions?.[0]?.textContent || "the selected meal"} at ${formatCurrency(result.totalAmount)} cost. Food cost has been updated.${retryNote}`
          : `${result.orderNumber} saved at ${formatCurrency(result.totalAmount)}. Receipt is ready.${printNote}${retryNote}`
      );
      if (searchInput) {
        searchInput.focus();
        searchInput.select();
      }
    } catch (error) {
      automaticReceiptWindow?.close();
      if (!saved) {
        try {
          const queued = await queueOfflineSale(payload, "The connection dropped before live confirmation.");
          if (queued) return;
        } catch (_queueError) {
          // Preserve the normal error message below when device storage is unavailable.
        }
      }
      setStatus(
        saved
          ? "The sale was saved, but the counter summary could not refresh. Refresh the page when convenient."
          : "The server could not confirm this sale. Check Recent POS Orders before pressing Save again.",
        "error"
      );
    } finally {
      state.isSaving = false;
      renderCart();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "/") {
      return;
    }
    const tagName = String(document.activeElement?.tagName || "").toLowerCase();
    if (["input", "textarea", "select"].includes(tagName)) {
      return;
    }
    event.preventDefault();
    searchInput.focus();
    searchInput.select();
  });

  if (paymentLabelNode && paymentMethodInput) {
    paymentLabelNode.textContent = paymentMethodInput.value || "Cash";
  }
  syncCreditCustomerFields();
  kitchenMealInput?.addEventListener("change", () => {
    if (state.cart.length) {
      setStatus(`Current ingredient cart will be issued to ${kitchenMealInput.selectedOptions?.[0]?.textContent || "the selected meal"}.`);
    }
  });
  if (paymentMethodInput) {
    setActiveButton(paymentButtonNodes, (button) => button.dataset.paymentMethod === paymentMethodInput.value);
  }
  syncCategoryPills();

  document.addEventListener("oneroot:connection", (event) => {
    void renderOfflineStatus();
    if (event.detail?.online) {
      void syncOfflineSales();
    }
  });
  document.addEventListener("oneroot:sync-request", () => {
    void syncOfflineSales({ announce: true });
  });
  window.addEventListener("focus", () => {
    if (navigator.onLine) {
      void syncOfflineSales();
      void cacheOfflineCatalog();
    }
  });

  setLastReceipt(null);
  renderCart();
  void searchProducts(searchInput.value.trim());
  void refreshSummary();
  void loadOfflineCatalog();
  void cacheOfflineCatalog();
  void renderOfflineStatus();
  void syncOfflineSales();
})();
