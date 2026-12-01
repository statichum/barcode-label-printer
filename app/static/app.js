const themeStorageKey = "prv-label-station-theme";

const state = {
  mode: "po",
  resultMode: null,
  items: [],
  reference: null,
  sortMode: "natural",
  printEnabled: false,
  largePrintEnabled: false,
  manualStockFresh: false,
  manualStockStoredAt: null,
  busy: false,
  barcodeAdminToken: "",
  assignmentItems: [],
  assignmentVisibleLimit: 250,
  assignmentSelected: new Set(),
  assignmentPreview: null,
  assignmentSending: false,
  assignmentStoredAt: null,
  assignmentLargeBatchUnlocked: false,
  lastAssignedItems: [],
  barcodeEntryItems: [],
  barcodeEntryVisibleLimit: 250,
  barcodeEntryStoredAt: null,
  barcodeEntryStockStoredAt: null,
  barcodeEntryStockFresh: false,
  barcodeEntrySelected: null,
  barcodeEntryPending: new Map(),
  outerPackPending: new Map(),
  barcodeEntryLoadId: 0,
  barcodeEntrySending: false,
  barcodeEntryConflicts: [],
  stockLabelRefreshRequested: false,
  barcodeCheckRequestId: 0,
  printSending: false,
};

const elements = {
  tabs: [...document.querySelectorAll(".mode-tab")],
  panels: [...document.querySelectorAll(".panel")],
  poForm: document.querySelector("#po-form"),
  manualForm: document.querySelector("#manual-form"),
  poNumber: document.querySelector("#po-number"),
  itemCode: document.querySelector("#item-code"),
  manualQuantity: document.querySelector("#manual-quantity"),
  manualUseStock: document.querySelector("#manual-use-stock"),
  manualStockLabel: document.querySelector("#manual-stock-label"),
  manualStockStatus: document.querySelector("#manual-stock-status"),
  refreshManualStock: document.querySelector("#refresh-manual-stock"),
  workspace: document.querySelector(".workspace"),
  message: document.querySelector("#message"),
  results: document.querySelector("#results"),
  resultKicker: document.querySelector("#result-kicker"),
  resultTitle: document.querySelector("#result-title"),
  resultMeta: document.querySelector("#result-meta"),
  itemList: document.querySelector("#item-list"),
  template: document.querySelector("#item-template"),
  selectAll: document.querySelector("#select-all"),
  selectNone: document.querySelector("#select-none"),
  labelCount: document.querySelector("#label-count"),
  itemCount: document.querySelector("#item-count"),
  printButton: document.querySelector("#print-button"),
  printButtonLabel: document.querySelector("#print-button-label"),
  largePrintButton: document.querySelector("#large-print-button"),
  largePrintConfirmDialog: document.querySelector("#large-print-confirm-dialog"),
  largePrintConfirmSummary: document.querySelector("#large-print-confirm-summary"),
  largePrinterCheck: document.querySelector("#large-printer-check"),
  largePrintConfirm: document.querySelector("#large-print-confirm"),
  printerStatus: document.querySelector("#printer-status"),
  toast: document.querySelector("#toast"),
  sortControl: document.querySelector("#sort-control"),
  barcodeEntrySearch: document.querySelector("#barcode-entry-search"),
  barcodeEntryMissingOnly: document.querySelector("#barcode-entry-missing-only"),
  barcodeEntryInStockOnly: document.querySelector("#barcode-entry-in-stock-only"),
  barcodeEntryInStockLabel: document.querySelector("#barcode-entry-in-stock-label"),
  barcodeEntryMeta: document.querySelector("#barcode-entry-meta"),
  barcodeEntryItemList: document.querySelector("#barcode-entry-item-list"),
  barcodeEntryLoading: document.querySelector("#barcode-entry-loading"),
  barcodeEntryLoadingTitle: document.querySelector("#barcode-entry-loading-title"),
  barcodeEntryLoadingDetail: document.querySelector("#barcode-entry-loading-detail"),
  refreshBarcodeEntryItems: document.querySelector("#refresh-barcode-entry-items"),
  refreshBarcodeEntryStock: document.querySelector("#refresh-barcode-entry-stock"),
  clearBarcodeEntryBatch: document.querySelector("#clear-barcode-entry-batch"),
  barcodeEntryQueue: document.querySelector("#barcode-entry-queue"),
  barcodeEntryCount: document.querySelector("#barcode-entry-count"),
  sendEnteredBarcodes: document.querySelector("#send-entered-barcodes"),
  barcodeEntryDialog: document.querySelector("#barcode-entry-dialog"),
  barcodeEntryForm: document.querySelector("#barcode-entry-form"),
  barcodeEntryItemCode: document.querySelector("#barcode-entry-item-code"),
  barcodeEntryDescription: document.querySelector("#barcode-entry-description"),
  barcodeEntryValue: document.querySelector("#barcode-entry-value"),
  outerPackQuantity: document.querySelector("#outer-pack-quantity"),
  barcodeEntryError: document.querySelector("#barcode-entry-error"),
  barcodeEntrySendDialog: document.querySelector("#barcode-entry-send-dialog"),
  barcodeEntrySendMessage: document.querySelector("#barcode-entry-send-message"),
  barcodeEntrySendProgress: document.querySelector("#barcode-entry-send-progress"),
  barcodeEntryResultDialog: document.querySelector("#barcode-entry-result-dialog"),
  barcodeEntryResultKicker: document.querySelector("#barcode-entry-result-kicker"),
  barcodeEntryResultTitle: document.querySelector("#barcode-entry-result-title"),
  barcodeEntryResultMessage: document.querySelector("#barcode-entry-result-message"),
  barcodeEntryConflicts: document.querySelector("#barcode-entry-conflicts"),
  barcodeEntryReassign: document.querySelector("#barcode-entry-reassign"),
  assignLocked: document.querySelector("#assign-locked"),
  assignWorkspace: document.querySelector("#assign-workspace"),
  assignSearch: document.querySelector("#assign-search"),
  assignMissingOnly: document.querySelector("#assign-missing-only"),
  assignMeta: document.querySelector("#assign-meta"),
  assignItemList: document.querySelector("#assign-item-list"),
  assignLoading: document.querySelector("#assign-loading"),
  assignLoadingTitle: document.querySelector("#assign-loading-title"),
  refreshAssignItems: document.querySelector("#refresh-assign-items"),
  selectFilteredAssignItems: document.querySelector("#select-filtered-assign-items"),
  assignCount: document.querySelector("#assign-count"),
  reviewAssignments: document.querySelector("#review-assignments"),
  assignmentLimitCopy: document.querySelector("#assignment-limit-copy"),
  unlockLargeAssignments: document.querySelector("#unlock-large-assignments"),
  largeAssignmentsUnlocked: document.querySelector("#large-assignments-unlocked"),
  largeBatchPinDialog: document.querySelector("#large-batch-pin-dialog"),
  largeBatchPinError: document.querySelector("#large-batch-pin-error"),
  assignPinDialog: document.querySelector("#assign-pin-dialog"),
  assignmentPreviewDialog: document.querySelector("#assignment-preview-dialog"),
  assignmentPreviewList: document.querySelector("#assignment-preview-list"),
  assignmentWriteWarning: document.querySelector("#assignment-write-warning"),
  assignmentSendProgress: document.querySelector("#assignment-send-progress"),
  assignmentSendMessage: document.querySelector("#assignment-send-message"),
  assignmentSendMeter: document.querySelector("#assignment-send-meter"),
  commitAssignments: document.querySelector("#commit-assignments"),
  assignmentCompleteDialog: document.querySelector("#assignment-complete-dialog"),
  assignmentCompleteSummary: document.querySelector("#assignment-complete-summary"),
  prepareStockLabels: document.querySelector("#prepare-stock-labels"),
  refreshAndPrepareStockLabels: document.querySelector("#refresh-and-prepare-stock-labels"),
  stockLabelProgress: document.querySelector("#stock-label-progress"),
  stockLabelProgressTitle: document.querySelector("#stock-label-progress-title"),
  stockLabelProgressDetail: document.querySelector("#stock-label-progress-detail"),
  stockLabelError: document.querySelector("#stock-label-error"),
  stockLabelReauth: document.querySelector("#stock-label-reauth"),
  stockLabelReauthCopy: document.querySelector("#stock-label-reauth-copy"),
  stockLabelReauthError: document.querySelector("#stock-label-reauth-error"),
  printResultDialog: document.querySelector("#print-result-dialog"),
  printResultKicker: document.querySelector("#print-result-kicker"),
  printResultTitle: document.querySelector("#print-result-title"),
  printResultMessage: document.querySelector("#print-result-message"),
  printProgressDialog: document.querySelector("#print-progress-dialog"),
  printProgressMessage: document.querySelector("#print-progress-message"),
  stockRefreshDialog: document.querySelector("#stock-refresh-dialog"),
  stockRefreshMessage: document.querySelector("#stock-refresh-message"),
  stockRefreshMeter: document.querySelector("#stock-refresh-meter"),
  stockRefreshCount: document.querySelector("#stock-refresh-count"),
  themeToggle: document.querySelector("#theme-toggle"),
  themeColor: document.querySelector("meta[name='theme-color']"),
  barcodeCheckIdle: document.querySelector("#barcode-check-idle"),
  barcodeCheckLoading: document.querySelector("#barcode-check-loading"),
  barcodeCheckLoadingCode: document.querySelector("#barcode-check-loading-code"),
  barcodeCheckMatch: document.querySelector("#barcode-check-match"),
  barcodeCheckScanned: document.querySelector("#barcode-check-scanned"),
  barcodeCheckItemCode: document.querySelector("#barcode-check-item-code"),
  barcodeCheckDescription: document.querySelector("#barcode-check-description"),
  barcodeCheckSupplierCode: document.querySelector("#barcode-check-supplier-code"),
  barcodeCheckMissing: document.querySelector("#barcode-check-missing"),
  barcodeCheckMissingTitle: document.querySelector("#barcode-check-missing-title"),
  barcodeCheckMissingMessage: document.querySelector("#barcode-check-missing-message"),
  barcodeCheckMissingCode: document.querySelector("#barcode-check-missing-code"),
};

function storedTheme() {
  try {
    const theme = localStorage.getItem(themeStorageKey);
    return theme === "light" || theme === "dark" ? theme : null;
  } catch {
    return null;
  }
}

function applyTheme(theme, persist = true) {
  const dark = theme === "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  const label = dark ? "Switch to light mode" : "Switch to dark mode";
  elements.themeToggle.setAttribute("aria-label", label);
  elements.themeToggle.setAttribute("title", label);
  elements.themeToggle.setAttribute("aria-pressed", String(dark));
  elements.themeColor.setAttribute("content", dark ? "#101815" : "#17483e");
  if (persist) {
    try {
      localStorage.setItem(themeStorageKey, dark ? "dark" : "light");
    } catch {
      // Theme persistence is optional when browser storage is unavailable.
    }
  }
}

const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");
applyTheme(storedTheme() || (systemTheme.matches ? "dark" : "light"), false);
elements.themeToggle.addEventListener("click", () => {
  applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});
systemTheme.addEventListener?.("change", (event) => {
  if (!storedTheme()) applyTheme(event.matches ? "dark" : "light", false);
});

const naturalCollator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
const defaultMaxAssignmentItems = 350;
const catalogueRenderBatchSize = 250;
const stockCacheSeconds = 24 * 60 * 60;
const assignedItemRecoveryKey = "prv-label-station:last-assigned-items";

function rememberAssignedItems(items) {
  try {
    sessionStorage.setItem(
      assignedItemRecoveryKey,
      JSON.stringify(items.map((item) => ({ item_code: item.item_code })))
    );
  } catch {
    // In-memory recovery still works when browser storage is unavailable.
  }
}

function forgetAssignedItems() {
  try {
    sessionStorage.removeItem(assignedItemRecoveryKey);
  } catch {
    // Nothing else is required when browser storage is unavailable.
  }
}

function restoreAssignedItems() {
  try {
    const items = JSON.parse(sessionStorage.getItem(assignedItemRecoveryKey) || "[]");
    if (!Array.isArray(items) || items.length > 20_000) return [];
    return items.filter((item) => item && typeof item.item_code === "string" && item.item_code);
  } catch {
    return [];
  }
}

async function api(path, options = {}) {
  const { barcodeAdmin = false, ...requestOptions } = options;
  const response = await fetch(path, {
    ...requestOptions,
    headers: {
      "Content-Type": "application/json",
      ...(barcodeAdmin && state.barcodeAdminToken
        ? { Authorization: `Bearer ${state.barcodeAdminToken}` }
        : {}),
      ...(requestOptions.headers || {}),
    },
  });
  let data;
  try {
    data = await response.json();
  } catch {
    data = {};
  }
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg).join("; ")
      : data.detail;
    const message = detail && typeof detail === "object"
      ? detail.message
      : detail;
    const error = new Error(message || "The request could not be completed");
    error.status = response.status;
    error.detail = detail;
    if (barcodeAdmin && response.status === 401) {
      state.barcodeAdminToken = "";
      state.assignmentLargeBatchUnlocked = false;
    }
    throw error;
  }
  return data;
}

function updateStockRefreshProgress(job) {
  const total = Math.max(0, Number(job.total) || 0);
  const completed = Math.min(total, Math.max(0, Number(job.completed) || 0));
  elements.stockRefreshMeter.max = Math.max(1, total);
  elements.stockRefreshMeter.value = completed;
  elements.stockRefreshMessage.textContent = job.message || "Refreshing stock from MYOB…";
  elements.stockRefreshCount.textContent = total
    ? `${completed.toLocaleString("en-NZ")} of approximately ${total.toLocaleString("en-NZ")} stock items`
    : "Waiting for the last-known item count…";
}

async function refreshStockWithProgress() {
  elements.stockRefreshMeter.max = 1;
  elements.stockRefreshMeter.value = 0;
  elements.stockRefreshMessage.textContent = "Requesting MAIN availability from MYOB.";
  elements.stockRefreshCount.textContent = "Starting…";
  if (!elements.stockRefreshDialog.open) elements.stockRefreshDialog.showModal();
  let displayedSamples = 0;
  try {
    const started = await api("/api/stock-on-hand/refresh-jobs", { method: "POST" });
    while (true) {
      const job = await api(`/api/stock-on-hand/refresh-jobs/${encodeURIComponent(started.job_id)}`);
      const samples = Array.isArray(job.samples) ? job.samples : [];
      while (displayedSamples < samples.length) {
        updateStockRefreshProgress(samples[displayedSamples]);
        displayedSamples += 1;
        if (displayedSamples < samples.length) {
          await new Promise((resolve) => window.setTimeout(resolve, 45));
        }
      }
      if (job.status === "complete") {
        updateStockRefreshProgress(job);
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        return job.result;
      }
      if (job.status === "failed") {
        const error = new Error(job.error || "The stock refresh failed");
        error.status = job.http_status || 502;
        throw error;
      }
      await new Promise((resolve) => window.setTimeout(resolve, 150));
    }
  } finally {
    if (elements.stockRefreshDialog.open) elements.stockRefreshDialog.close();
  }
}

elements.stockRefreshDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
});

function applyStockRefreshResult(response) {
  state.barcodeEntryItems.forEach((item) => {
    const itemCode = item.item_code.toLocaleUpperCase();
    item.stock_on_hand = Object.hasOwn(response.quantities, itemCode)
      ? response.quantities[itemCode]
      : null;
  });
  state.barcodeEntryStockStoredAt = response.stored_at;
  state.barcodeEntryStockFresh = true;
  state.manualStockStoredAt = response.stored_at;
  state.manualStockFresh = true;
  syncManualStockControls();
}

function setBusy(busy) {
  state.busy = busy;
  elements.workspace.classList.toggle("loading", busy);
  document.querySelectorAll("form button").forEach((button) => {
    button.disabled = busy;
  });
  updateSummary();
}

function showMessage(text, type = "error") {
  elements.message.textContent = text;
  elements.message.className = `message ${type === "info" ? "info" : ""}`;
  elements.message.hidden = false;
}

function clearMessage() {
  elements.message.hidden = true;
  elements.message.textContent = "";
}

let toastTimer;
function showToast(text) {
  clearTimeout(toastTimer);
  elements.toast.textContent = text;
  elements.toast.hidden = false;
  toastTimer = setTimeout(() => {
    elements.toast.hidden = true;
  }, 5000);
}

function showPrintResult({ success, title, message, kicker = null }) {
  elements.printResultKicker.textContent = kicker || (success ? "PRINT COMPLETE" : "PRINT ERROR");
  elements.printResultTitle.textContent = title;
  elements.printResultMessage.textContent = message;
  if (!elements.printResultDialog.open) elements.printResultDialog.showModal();
}

function switchMode(mode) {
  if (state.barcodeEntrySending || state.printSending) return;
  const previousMode = state.mode;
  state.mode = mode;
  elements.tabs.forEach((tab) => {
    const active = tab.dataset.mode === mode;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  elements.panels.forEach((panel) => {
    const active = panel.id === `${mode}-panel` || (mode === "outer" && panel.id === "entry-panel");
    panel.classList.toggle("active", active);
    panel.hidden = !active;
  });
  clearMessage();
  if (mode === "assign") {
    elements.results.hidden = true;
    showAssignmentAccess();
  } else if (mode === "entry" || mode === "outer") {
    elements.results.hidden = true;
    const outer = mode === "outer";
    document.querySelector("#entry-panel").setAttribute("aria-labelledby", `${mode}-tab`);
    document.querySelector("#barcode-entry-missing-copy").textContent = outer
      ? "Only items without an outer-pack barcode" : "Only items without a barcode";
    document.querySelector("#barcode-entry-column").textContent = outer
      ? "Outer-pack barcodes" : "Current barcode";
    document.querySelector("#barcode-entry-help").textContent = outer
      ? "Tap an item, enter units per outer pack, then scan the carton barcode and send the batch to MYOB."
      : "Tap an item, scan its product barcode, then send the completed batch to MYOB.";
    if (mode !== previousMode) {
      elements.barcodeEntryMissingOnly.checked = !outer;
      state.barcodeEntryVisibleLimit = catalogueRenderBatchSize;
      elements.barcodeEntryItemList.scrollTop = 0;
    }
    showBarcodeEntry();
  } else if (mode === "check") {
    elements.results.hidden = true;
  } else {
    if (state.items.length) elements.results.hidden = false;
    if (mode === "manual") checkManualStockStatus();
    (mode === "po" ? elements.poNumber : elements.itemCode).focus();
  }
}

function showBarcodeCheckState(activeState) {
  elements.barcodeCheckIdle.hidden = activeState !== "idle";
  elements.barcodeCheckLoading.hidden = activeState !== "loading";
  elements.barcodeCheckMatch.hidden = activeState !== "match";
  elements.barcodeCheckMissing.hidden = activeState !== "missing";
}

async function checkBarcode(rawBarcode) {
  const barcode = String(rawBarcode || "").trim();
  if (!barcode) return;
  const requestId = ++state.barcodeCheckRequestId;
  clearMessage();
  elements.barcodeCheckLoadingCode.textContent = barcode;
  showBarcodeCheckState("loading");
  try {
    const response = await api("/api/barcodes/check", {
      method: "POST",
      body: JSON.stringify({ barcode }),
    });
    if (requestId !== state.barcodeCheckRequestId) return;
    if (!response.found) {
      elements.barcodeCheckMissingTitle.textContent = "No item found.";
      elements.barcodeCheckMissingMessage.textContent = "No MYOB Barcode row is linked to this scan.";
      elements.barcodeCheckMissingCode.textContent = barcode;
      showBarcodeCheckState("missing");
      return;
    }
    elements.barcodeCheckScanned.textContent = response.barcode;
    elements.barcodeCheckItemCode.textContent = response.item_code;
    elements.barcodeCheckDescription.textContent = response.description;
    elements.barcodeCheckSupplierCode.textContent = response.supplier_codes.length
      ? response.supplier_codes.join(" · ")
      : "Not recorded in MYOB";
    showBarcodeCheckState("match");
  } catch (error) {
    if (requestId !== state.barcodeCheckRequestId) return;
    elements.barcodeCheckMissingTitle.textContent = "Barcode check failed.";
    elements.barcodeCheckMissingMessage.textContent = error.message;
    elements.barcodeCheckMissingCode.textContent = barcode;
    showBarcodeCheckState("missing");
  }
}

let barcodeScanBuffer = "";
let barcodeScanLastKeyAt = 0;
document.addEventListener("keydown", (event) => {
  if (state.mode !== "check" || event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
  if (document.querySelector("dialog[open]")) return;
  const buttonAction = event.target instanceof HTMLButtonElement
    && !barcodeScanBuffer
    && (event.key === "Enter" || event.key === " ");
  if (buttonAction) return;
  const now = performance.now();
  if (event.key === "Enter" || event.key === "Tab") {
    const barcode = barcodeScanBuffer;
    barcodeScanBuffer = "";
    barcodeScanLastKeyAt = 0;
    if (!barcode) return;
    event.preventDefault();
    checkBarcode(barcode);
    return;
  }
  if (event.key.length !== 1) return;
  if (now - barcodeScanLastKeyAt > 180) barcodeScanBuffer = "";
  barcodeScanBuffer += event.key;
  barcodeScanLastKeyAt = now;
  event.preventDefault();
});

function quantityValue(value) {
  return Math.max(1, Math.min(999, Number.parseInt(value, 10) || 1));
}

function renderResults({ title, kicker, meta }) {
  elements.resultTitle.textContent = title;
  elements.resultKicker.textContent = kicker;
  elements.resultMeta.textContent = meta;
  elements.itemList.replaceChildren();

  elements.sortControl.hidden = state.resultMode !== "po";
  elements.sortControl.querySelectorAll("button").forEach((button) => {
    button.classList.toggle("active", button.dataset.sort === state.sortMode);
  });

  state.items.forEach((item, index) => {
    const row = elements.template.content.firstElementChild.cloneNode(true);
    const checkbox = row.querySelector(".item-check");
    const quantity = row.querySelector(".item-quantity");
    const warning = row.querySelector(".item-warning");
    const barcodeCell = row.querySelector(".barcode-cell");

    row.dataset.index = String(index);
    checkbox.checked = Boolean(item.selected && item.printable);
    checkbox.disabled = !item.printable;
    checkbox.nextElementSibling.nextElementSibling.textContent = `Select ${item.item_code}`;
    row.querySelector(".item-description").textContent = item.description;
    row.querySelector(".item-code").textContent = item.item_code;
    row.querySelector(".barcode-value").textContent = item.barcode || "No barcode";
    quantity.value = quantityValue(item.quantity);
    quantity.disabled = !item.printable;

    if (!item.printable) {
      barcodeCell.classList.add("missing");
    }
    if (item.warning || !item.printable) {
      warning.textContent = item.warning || "This item cannot be printed";
      warning.hidden = false;
    }

    checkbox.addEventListener("change", () => {
      state.items[index].selected = checkbox.checked;
      updateSummary();
    });
    quantity.addEventListener("change", () => {
      quantity.value = quantityValue(quantity.value);
      state.items[index].quantity = quantityValue(quantity.value);
      updateSummary();
    });
    row.querySelector(".qty-minus").addEventListener("click", () => {
      quantity.value = quantityValue(Number(quantity.value) - 1);
      quantity.dispatchEvent(new Event("change"));
    });
    row.querySelector(".qty-plus").addEventListener("click", () => {
      quantity.value = quantityValue(Number(quantity.value) + 1);
      quantity.dispatchEvent(new Event("change"));
    });

    elements.itemList.append(row);
  });

  elements.results.hidden = false;
  updateSummary();
}

function applyResultSort() {
  state.items.sort((left, right) => {
    if (state.sortMode === "po") {
      return Number(left.po_position ?? 0) - Number(right.po_position ?? 0);
    }
    return naturalCollator.compare(left.item_code, right.item_code)
      || Number(left.po_position ?? 0) - Number(right.po_position ?? 0);
  });
}

function rerenderCurrentResults() {
  applyResultSort();
  renderResults({
    kicker: elements.resultKicker.textContent,
    title: elements.resultTitle.textContent,
    meta: elements.resultMeta.textContent,
  });
}

function updateSummary() {
  const selected = state.items.filter((item) => item.selected && item.printable);
  const labels = selected.reduce((total, item) => total + quantityValue(item.quantity), 0);
  elements.labelCount.textContent = String(labels);
  elements.itemCount.textContent = `${selected.length} item${selected.length === 1 ? "" : "s"} selected`;
  elements.printButton.disabled = state.busy || labels === 0;
  elements.largePrintButton.disabled = state.busy || labels === 0;
  elements.printButtonLabel.textContent = state.printEnabled ? "Print labels" : "Create test job";
}

async function checkPrinter() {
  const dot = elements.printerStatus.querySelector(".status-dot");
  const title = elements.printerStatus.querySelector("b");
  const detail = elements.printerStatus.querySelector("small");
  try {
    const status = await api("/api/printer/status");
    state.printEnabled = Boolean(status.print_enabled);
    dot.className = `status-dot ${status.online ? "online" : "offline"}`;
    title.textContent = status.online
      ? status.print_enabled ? "Printer ready" : "Printer found · test mode"
      : "Printer offline";
    detail.textContent = status.online
      ? `${status.model || status.name} · ${status.ip}:${status.port}`
      : status.message || status.name;
  } catch (error) {
    dot.className = "status-dot offline";
    title.textContent = "Printer check failed";
    detail.textContent = error.message;
  }
  updateSummary();
}

elements.tabs.forEach((tab) => {
  tab.addEventListener("click", () => switchMode(tab.dataset.mode));
});

elements.poForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearMessage();
  setBusy(true);
  const poNumber = elements.poNumber.value.trim();
  try {
    const order = await api("/api/purchase-orders/lookup", {
      method: "POST",
      body: JSON.stringify({ po_number: poNumber }),
    });
    state.items = order.lines;
    state.resultMode = "po";
    state.sortMode = "natural";
    applyResultSort();
    state.reference = order.po_number || poNumber;
    if (!state.items.length) {
      elements.results.hidden = true;
      showMessage(`Purchase order ${poNumber} has no inventory lines.`);
      return;
    }
    const missingCount = state.items.filter((item) => !item.printable).length;
    renderResults({
      kicker: "PURCHASE ORDER",
      title: `PO ${state.reference}`,
      meta: `${state.items.length} line${state.items.length === 1 ? "" : "s"} found${missingCount ? ` · ${missingCount} missing a barcode` : ""}`,
    });
    if (missingCount) {
      showMessage(`${missingCount} item${missingCount === 1 ? " is" : "s are"} unavailable for printing because no barcode was found.`);
    }
    elements.results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    elements.results.hidden = true;
    showMessage(error.message);
  } finally {
    setBusy(false);
  }
});

function syncManualStockControls() {
  const fresh = Boolean(
    state.manualStockFresh
    && state.manualStockStoredAt
    && Date.now() / 1000 - state.manualStockStoredAt < stockCacheSeconds
  );
  state.manualStockFresh = fresh;
  elements.manualUseStock.disabled = !fresh;
  elements.manualStockLabel.classList.toggle("unavailable", !fresh);
  elements.manualStockLabel.title = fresh
    ? "Use the stored MAIN QtyAvailable as the label quantity"
    : "Refresh available stock to use this quantity";
  if (!fresh) elements.manualUseStock.checked = false;
  elements.manualStockStatus.textContent = fresh
    ? `Stored stock from ${new Date(state.manualStockStoredAt * 1000).toLocaleString("en-NZ", { dateStyle: "medium", timeStyle: "short" })}; valid for 24 hours.`
    : state.manualStockStoredAt
    ? "The stored stock snapshot has expired. Refresh it to use stock quantities."
    : "Stock has not been refreshed yet.";
}

async function checkManualStockStatus() {
  try {
    const response = await api("/api/stock-on-hand/status");
    state.manualStockStoredAt = response.stored_at;
    state.manualStockFresh = response.stock_cache_fresh;
    syncManualStockControls();
  } catch {
    state.manualStockFresh = false;
    syncManualStockControls();
  }
}

async function refreshManualStock() {
  if (state.busy) return;
  clearMessage();
  state.busy = true;
  elements.refreshManualStock.disabled = true;
  elements.refreshManualStock.textContent = "Refreshing MAIN stock…";
  elements.manualStockStatus.textContent = "Loading available stock from MYOB…";
  try {
    const response = await refreshStockWithProgress();
    applyStockRefreshResult(response);
    elements.manualUseStock.checked = true;
    syncManualStockControls();
    showToast("MAIN available stock refreshed from MYOB.");
  } catch (error) {
    showMessage(error.message);
  } finally {
    state.busy = false;
    elements.refreshManualStock.disabled = false;
    elements.refreshManualStock.textContent = "↻ Update stock from MYOB";
    syncManualStockControls();
    updateSummary();
  }
}

elements.refreshManualStock.addEventListener("click", refreshManualStock);

elements.manualForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearMessage();
  setBusy(true);
  const code = elements.itemCode.value.trim();
  try {
    const response = await api("/api/items/lookup", {
      method: "POST",
      body: JSON.stringify({ item_codes: [code] }),
    });
    const item = response.items[0];
    state.manualStockStoredAt = response.stock_stored_at;
    state.manualStockFresh = response.stock_cache_fresh;
    syncManualStockControls();
    let requestedQuantity = quantityValue(elements.manualQuantity.value);
    if (elements.manualUseStock.checked) {
      const stockQuantity = Math.max(0, Number(item.qty_on_hand) || 0);
      requestedQuantity = Math.min(999, stockQuantity);
      if (!requestedQuantity) {
        showMessage(`${item.item_code} has no available stock in MAIN.`, "info");
        return;
      }
      if (stockQuantity > 999) {
        item.warning = `MAIN QtyAvailable is ${stockQuantity.toLocaleString("en-NZ")}; label quantity is limited to 999`;
      }
    }
    if (state.resultMode !== "manual") {
      state.items = [];
      state.resultMode = "manual";
      state.sortMode = "natural";
    }
    const existingIndex = state.items.length
      ? state.items.findIndex((entry) => entry.item_code === item.item_code)
      : -1;
    if (existingIndex >= 0) {
      state.items[existingIndex].quantity = elements.manualUseStock.checked
        ? requestedQuantity
        : quantityValue(state.items[existingIndex].quantity + requestedQuantity);
      state.items[existingIndex].selected = state.items[existingIndex].printable;
    } else {
      item.quantity = requestedQuantity;
      state.items.push(item);
    }
    applyResultSort();
    state.reference = null;
    renderResults({
      kicker: "MANUAL LABELS",
      title: "Label list",
      meta: `${state.items.length} item${state.items.length === 1 ? "" : "s"} added manually${elements.manualUseStock.checked ? " · quantities from stored MAIN stock" : ""}`,
    });
    if (!item.printable) showMessage(item.warning);
    elements.itemCode.value = "";
    elements.manualQuantity.value = "1";
    elements.itemCode.focus();
  } catch (error) {
    showMessage(error.message);
  } finally {
    setBusy(false);
  }
});

elements.selectAll.addEventListener("click", () => {
  state.items.forEach((item) => { item.selected = item.printable; });
  renderResults({
    kicker: elements.resultKicker.textContent,
    title: elements.resultTitle.textContent,
    meta: elements.resultMeta.textContent,
  });
});

elements.selectNone.addEventListener("click", () => {
  state.items.forEach((item) => { item.selected = false; });
  renderResults({
    kicker: elements.resultKicker.textContent,
    title: elements.resultTitle.textContent,
    meta: elements.resultMeta.textContent,
  });
});

elements.sortControl.querySelectorAll("button").forEach((button) => {
  button.addEventListener("click", () => {
    state.sortMode = button.dataset.sort;
    rerenderCurrentResults();
  });
});

function selectedPrintItems() {
  return state.items
    .filter((item) => item.selected && item.printable)
    .map((item) => ({ item_code: item.item_code, quantity: quantityValue(item.quantity) }));
}

async function sendPrintJob(labelSize = "standard") {
  clearMessage();
  const selected = selectedPrintItems();
  if (!selected.length) return;

  const labelCount = selected.reduce((total, item) => total + item.quantity, 0);
  const isLarge = labelSize === "large";
  const enabled = isLarge ? state.largePrintEnabled : state.printEnabled;
  state.busy = true;
  state.printSending = true;
  elements.printButton.disabled = true;
  elements.largePrintButton.disabled = true;
  elements.printButtonLabel.textContent = enabled ? "Sending…" : "Saving…";
  elements.printProgressMessage.textContent = enabled
    ? `Sending ${labelCount} ${isLarge ? "large " : ""}label${labelCount === 1 ? "" : "s"} to the ${isLarge ? "Zebra" : "configured"} printer. Large batches can take several minutes to transmit.`
    : `Saving ${labelCount} test label${labelCount === 1 ? "" : "s"} without contacting the printer.`;
  if (!elements.printProgressDialog.open) elements.printProgressDialog.showModal();
  try {
    const result = await api("/api/print", {
      method: "POST",
      body: JSON.stringify({
        items: selected,
        source: elements.resultKicker.textContent === "PURCHASE ORDER" ? "purchase-order" : "manual",
        reference: state.reference,
        label_size: labelSize,
      }),
    });
    const submitted = result.status === "submitted";
    const uncertain = result.status === "delivery-uncertain";
    if (elements.printProgressDialog.open) elements.printProgressDialog.close();
    showPrintResult({
      success: !uncertain,
      kicker: uncertain ? "CHECK PHYSICAL LABELS" : null,
      title: uncertain
        ? "Printer delivery could not be fully confirmed."
        : submitted
        ? `${isLarge ? "Large barcodes" : "Barcodes"} sent to printer successfully.`
        : "Test print job saved successfully.",
      message: uncertain
        ? `The printer accepted ${result.delivery.bytes_sent.toLocaleString("en-NZ")} of ${result.delivery.bytes_total.toLocaleString("en-NZ")} bytes before the connection stopped responding. The job was not retried. Do not print this batch again; count the physical labels and manually print only anything missing. Job ${result.job_id}.`
        : submitted
        ? `${result.label_count} label${result.label_count === 1 ? " was" : "s were"} accepted by the printer connection in ${result.delivery.elapsed_seconds.toLocaleString("en-NZ", { maximumFractionDigits: 1 })} seconds. The printer may continue working through its queued labels.`
        : `${result.label_count} label${result.label_count === 1 ? " was" : "s were"} saved as test job ${result.job_id}. Nothing was printed.`,
    });
    state.items.forEach((item) => { item.selected = false; });
    rerenderCurrentResults();
  } catch (error) {
    if (elements.printProgressDialog.open) elements.printProgressDialog.close();
    showPrintResult({
      success: false,
      title: "Print error",
      message: error.message,
    });
  } finally {
    state.busy = false;
    state.printSending = false;
    if (elements.printProgressDialog.open) elements.printProgressDialog.close();
    updateSummary();
  }
}

elements.printButton.addEventListener("click", () => sendPrintJob("standard"));

async function openLargePrintConfirmation() {
  const selected = selectedPrintItems();
  if (!selected.length || state.busy) return;
  const labelCount = selected.reduce((total, item) => total + item.quantity, 0);
  elements.largePrintConfirmSummary.textContent = `${labelCount} large label${labelCount === 1 ? "" : "s"} will be printed on 100 × 175 mm stock using the Zebra printer.`;
  const dot = elements.largePrinterCheck.querySelector(".status-dot");
  const title = elements.largePrinterCheck.querySelector("b");
  const detail = elements.largePrinterCheck.querySelector("small");
  dot.className = "status-dot checking";
  title.textContent = "Checking Zebra printer…";
  detail.textContent = "Connection is checked only when large printing is requested.";
  elements.largePrintConfirm.disabled = true;
  if (!elements.largePrintConfirmDialog.open) elements.largePrintConfirmDialog.showModal();
  try {
    const status = await api("/api/printer/status?target=large");
    state.largePrintEnabled = Boolean(status.print_enabled);
    dot.className = `status-dot ${status.online ? "online" : "offline"}`;
    title.textContent = status.online
      ? status.print_enabled ? "Zebra ready" : "Zebra found · test mode"
      : "Zebra offline";
    detail.textContent = status.online
      ? `${status.model || status.name} · ${status.ip}:${status.port}`
      : status.message || status.name;
    elements.largePrintConfirm.disabled = !status.online && status.print_enabled;
    elements.largePrintConfirm.textContent = status.print_enabled
      ? "Print large labels"
      : "Create large test job";
  } catch (error) {
    dot.className = "status-dot offline";
    title.textContent = "Zebra check failed";
    detail.textContent = error.message;
  }
}

function closeLargePrintConfirmation() {
  if (elements.largePrintConfirmDialog.open) elements.largePrintConfirmDialog.close();
}

elements.largePrintButton.addEventListener("click", openLargePrintConfirmation);
document.querySelector("#large-print-confirm-close").addEventListener("click", closeLargePrintConfirmation);
document.querySelector("#large-print-cancel").addEventListener("click", closeLargePrintConfirmation);
elements.largePrintConfirm.addEventListener("click", async () => {
  closeLargePrintConfirmation();
  await sendPrintJob("large");
});

elements.printProgressDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
});

function matchesSearchTerms(item, query) {
  const terms = query.split(/\s+/).filter(Boolean);
  if (!terms.length) return true;
  const searchable = [item.item_code, item.description, item.barcode || ""]
    .join(" ")
    .toLocaleLowerCase();
  return terms.every((term) => searchable.includes(term));
}

function hasUsableBarcode(item) {
  const barcode = String(item.barcode || "").trim().toLocaleLowerCase();
  return Boolean(barcode && barcode !== "x");
}

function pendingBarcodeEntries() {
  return state.mode === "outer" ? state.outerPackPending : state.barcodeEntryPending;
}

function barcodeEntryMatches(item, query) {
  if (elements.barcodeEntryMissingOnly.checked) {
    if (state.mode === "outer" ? item.outer_packs?.length : hasUsableBarcode(item)) return false;
    if (String(item.item_code || "").trim().toLocaleUpperCase().startsWith("XCC")) return false;
  }
  if (elements.barcodeEntryInStockOnly.checked && Number(item.stock_on_hand) <= 0) return false;
  return matchesSearchTerms(item, query);
}

function filteredBarcodeEntryItems() {
  const query = elements.barcodeEntrySearch.value.trim().toLocaleLowerCase();
  return state.barcodeEntryItems
    .filter((item) => barcodeEntryMatches(item, query))
    .sort((left, right) => naturalCollator.compare(left.item_code, right.item_code));
}

function updateBarcodeEntrySummary() {
  syncBarcodeEntryStockFilter();
  const count = pendingBarcodeEntries().size;
  elements.barcodeEntryCount.textContent = `${count} barcode${count === 1 ? "" : "s"} ready`;
  elements.sendEnteredBarcodes.disabled = state.busy || count === 0;
  elements.sendEnteredBarcodes.textContent = state.barcodeEntrySending
    ? "Sending to MYOB…"
    : count
    ? `Send ${count} to MYOB`
    : "Send to MYOB";
  elements.clearBarcodeEntryBatch.disabled = state.busy || count === 0;
}

function renderBarcodeEntryQueue() {
  elements.barcodeEntryQueue.replaceChildren();
  const pending = pendingBarcodeEntries();
  const entries = [...pending.values()]
    .sort((left, right) => naturalCollator.compare(left.item_code, right.item_code));
  elements.barcodeEntryQueue.hidden = entries.length === 0;
  for (const entry of entries) {
    const row = document.createElement("div");
    row.className = "barcode-entry-queue-row";
    row.innerHTML = "<div><b></b><small></small></div><code></code><button type=\"button\" class=\"text-button\">Remove</button>";
    row.querySelector("b").textContent = entry.item_code;
    row.querySelector("small").textContent = entry.description;
    row.querySelector("code").textContent = entry.quantity ? `${entry.barcode} · BOX:${entry.quantity}` : entry.barcode;
    row.querySelector("button").addEventListener("click", () => {
      pending.delete(entry.item_code);
      renderBarcodeEntryItems();
    });
    elements.barcodeEntryQueue.append(row);
  }
}

function selectBarcodeEntryItem(item) {
  const outer = state.mode === "outer";
  const packs = item.outer_packs || [];
  if (outer ? packs.length > 1 : !item.barcode_entry_allowed) return;
  state.barcodeEntrySelected = item;
  const pending = pendingBarcodeEntries().get(item.item_code);
  document.querySelector("#barcode-entry-kind").textContent = outer ? "ENTER OUTER-PACK BARCODE" : "ENTER PRODUCT BARCODE";
  document.querySelector("#outer-pack-quantity-field").hidden = !outer;
  elements.outerPackQuantity.disabled = !outer;
  elements.outerPackQuantity.required = outer;
  elements.outerPackQuantity.value = pending?.quantity ?? "";
  elements.barcodeEntryItemCode.textContent = item.item_code;
  elements.barcodeEntryDescription.textContent = item.description;
  const replacementWarning = document.querySelector("#outer-pack-replacement-warning");
  replacementWarning.hidden = !outer || packs.length !== 1;
  replacementWarning.textContent = replacementWarning.hidden ? ""
    : `Sending this batch will replace outer-pack barcode ${packs[0].barcode} (BOX:${packs[0].quantity}).`;
  elements.barcodeEntryValue.value = pending ? pending.barcode : "";
  elements.barcodeEntryError.hidden = true;
  elements.barcodeEntryError.textContent = "";
  if (!elements.barcodeEntryDialog.open) elements.barcodeEntryDialog.showModal();
  setTimeout(() => {
    const firstInput = outer ? elements.outerPackQuantity : elements.barcodeEntryValue;
    firstInput.focus();
    firstInput.select();
  }, 0);
}

function barcodeEntryStockCacheIsFresh() {
  return Boolean(
    state.barcodeEntryStockFresh
    && state.barcodeEntryStockStoredAt
    && Date.now() / 1000 - state.barcodeEntryStockStoredAt < stockCacheSeconds
  );
}

function syncBarcodeEntryStockFilter() {
  const available = barcodeEntryStockCacheIsFresh();
  if (!available) elements.barcodeEntryInStockOnly.checked = false;
  elements.barcodeEntryInStockOnly.disabled = state.busy || !available;
  elements.barcodeEntryInStockLabel.classList.toggle("unavailable", !available);
  elements.barcodeEntryInStockLabel.title = available
    ? "Show only items with MAIN available stock above zero"
    : "Refresh available stock to use this filter";
}

function appendLoadMoreControl(container, total, visibleCount, loadMore) {
  const remaining = total - visibleCount;
  if (remaining <= 0) return;
  const nextCount = Math.min(catalogueRenderBatchSize, remaining);
  const control = document.createElement("div");
  control.className = "catalogue-load-more";
  const button = document.createElement("button");
  button.className = "secondary-button";
  button.type = "button";
  button.textContent = `Load ${nextCount.toLocaleString("en-NZ")} more`;
  const status = document.createElement("small");
  status.textContent = `${remaining.toLocaleString("en-NZ")} item${remaining === 1 ? "" : "s"} remaining`;
  button.addEventListener("click", loadMore);
  control.append(button, status);
  container.append(control);
}

function loadMoreBarcodeEntryItems() {
  const total = filteredBarcodeEntryItems().length;
  if (state.barcodeEntryVisibleLimit >= total) return;
  const scrollTop = elements.barcodeEntryItemList.scrollTop;
  state.barcodeEntryVisibleLimit += catalogueRenderBatchSize;
  renderBarcodeEntryItems();
  elements.barcodeEntryItemList.scrollTop = scrollTop;
}

function renderBarcodeEntryItems() {
  syncBarcodeEntryStockFilter();
  const matches = filteredBarcodeEntryItems();
  const visible = matches.slice(0, state.barcodeEntryVisibleLimit);
  const stockCacheFresh = barcodeEntryStockCacheIsFresh();
  elements.barcodeEntryItemList.replaceChildren();
  const outer = state.mode === "outer";
  const pendingEntries = pendingBarcodeEntries();

  for (const item of visible) {
    const pending = pendingEntries.get(item.item_code);
    const packs = item.outer_packs || [];
    const multipleOuterPacks = outer && packs.length > 1;
    const selectable = outer ? !multipleOuterPacks : item.barcode_entry_allowed;
    const row = document.createElement("article");
    row.className = `assign-item-row barcode-entry-row ${selectable ? "" : "existing"}`;
    row.innerHTML = `
      <div class="entry-action"><span class="secondary-button"></span></div>
      <div><b></b><code></code></div>
      <div class="assign-current-barcode"><code></code><small></small></div>
      <div class="entry-stock"><b></b></div>`;
    const action = row.querySelector(".entry-action .secondary-button");
    action.textContent = multipleOuterPacks ? "MYOB" : pending
      ? "Edit"
      : selectable
      ? outer && packs.length ? "Replace" : !outer && hasUsableBarcode(item) ? "Update" : "Enter"
      : "Unavailable";
    row.querySelector("b").textContent = item.description;
    row.querySelectorAll("code")[0].textContent = item.item_code;
    const barcode = row.querySelector(".assign-current-barcode code");
    const hasBarcode = outer ? packs.length > 0 : Boolean(item.barcode);
    barcode.textContent = outer
      ? pending && !multipleOuterPacks ? `${pending.barcode} · BOX:${pending.quantity}`
        : packs.map((pack) => `${pack.barcode} · BOX:${pack.quantity}`).join("\n") || "No outer-pack barcode"
      : pending?.barcode || item.barcode || "No barcode";
    barcode.classList.toggle("outer-pack-list", outer);
    barcode.classList.toggle("missing-barcode", !hasBarcode && !pending);
    const warning = row.querySelector("small");
    warning.textContent = multipleOuterPacks
      ? "Multiple outer-pack barcodes. Manage them directly in MYOB."
      : pending ? "Ready to send" : outer ? "" : item.warning || "";
    warning.hidden = !warning.textContent;
    const stock = row.querySelector(".entry-stock b");
    stock.textContent = stockCacheFresh && Number.isInteger(item.stock_on_hand)
      ? item.stock_on_hand.toLocaleString("en-NZ")
      : "—";
    stock.title = stockCacheFresh && Number.isInteger(item.stock_on_hand)
      ? "MAIN warehouse available stock"
      : state.barcodeEntryStockStoredAt
      ? "The available-stock cache has expired; refresh it to view stock"
      : "Available stock has not been refreshed for this item";
    if (selectable) {
      row.classList.add("selectable");
      row.tabIndex = 0;
      row.setAttribute("role", "button");
      row.setAttribute("aria-label", `${action.textContent} barcode for ${item.item_code}`);
      row.addEventListener("click", () => selectBarcodeEntryItem(item));
      row.addEventListener("keydown", (event) => {
        if (event.target !== row) return;
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectBarcodeEntryItem(item);
        }
      });
    }
    elements.barcodeEntryItemList.append(row);
  }

  if (!visible.length) {
    const empty = document.createElement("p");
    empty.className = "assign-empty";
    empty.textContent = "No active stock items match this search.";
    elements.barcodeEntryItemList.append(empty);
  }
  appendLoadMoreControl(
    elements.barcodeEntryItemList,
    matches.length,
    visible.length,
    loadMoreBarcodeEntryItems
  );
  const limitCopy = matches.length > visible.length ? ` · showing ${visible.length}` : "";
  const storedCopy = state.barcodeEntryStoredAt
    ? ` · refreshed ${new Date(state.barcodeEntryStoredAt * 1000).toLocaleString("en-NZ", { dateStyle: "medium", timeStyle: "short" })}`
    : "";
  const stockCopy = stockCacheFresh && state.barcodeEntryStockStoredAt
    ? ` · stock ${new Date(state.barcodeEntryStockStoredAt * 1000).toLocaleString("en-NZ", { dateStyle: "medium", timeStyle: "short" })}`
    : state.barcodeEntryStockStoredAt
    ? " · stock cache expired — refresh required"
    : " · stock not refreshed";
  elements.barcodeEntryMeta.textContent = `${matches.length} matching of ${state.barcodeEntryItems.length} active items${limitCopy}${storedCopy}${stockCopy}`;
  renderBarcodeEntryQueue();
  updateBarcodeEntrySummary();
}

async function loadBarcodeEntryItems(refresh = false) {
  const loadId = ++state.barcodeEntryLoadId;
  const params = new URLSearchParams();
  if (refresh) params.set("refresh", "true");
  if (state.mode === "outer") params.set("outer", "true");
  const query = params.toString();
  state.busy = true;
  elements.barcodeEntryLoading.hidden = false;
  elements.barcodeEntryLoadingTitle.textContent = refresh
    ? "Refreshing stock items from MYOB…"
    : "Loading the stock-item catalogue…";
  elements.barcodeEntryLoadingDetail.textContent = "MYOB returns the catalogue in pages. This can take a few minutes.";
  elements.refreshBarcodeEntryItems.disabled = true;
  elements.refreshBarcodeEntryItems.textContent = refresh ? "Refreshing…" : "Loading…";
  updateBarcodeEntrySummary();
  try {
    const hadItems = state.barcodeEntryItems.length > 0;
    const response = await api(`/api/barcode-entry/items${query ? `?${query}` : ""}`);
    if (loadId !== state.barcodeEntryLoadId) return;
    state.barcodeEntryItems = response.items;
    state.barcodeEntryStoredAt = response.stored_at;
    state.barcodeEntryStockStoredAt = response.stock_stored_at;
    state.barcodeEntryStockFresh = response.stock_cache_fresh;
    if (refresh || !hadItems) state.barcodeEntryVisibleLimit = catalogueRenderBatchSize;
    renderBarcodeEntryItems();
  } catch (error) {
    if (loadId === state.barcodeEntryLoadId) showMessage(error.message);
  } finally {
    if (loadId === state.barcodeEntryLoadId) {
      state.busy = false;
      elements.barcodeEntryLoading.hidden = true;
      elements.refreshBarcodeEntryItems.disabled = false;
      elements.refreshBarcodeEntryItems.textContent = "↻ Refresh from MYOB";
      updateBarcodeEntrySummary();
    }
  }
}

async function refreshBarcodeEntryStock() {
  if (state.busy) return;
  state.busy = true;
  elements.refreshBarcodeEntryItems.disabled = true;
  elements.refreshBarcodeEntryStock.disabled = true;
  elements.refreshBarcodeEntryStock.textContent = "Refreshing stock…";
  updateBarcodeEntrySummary();
  try {
    const response = await refreshStockWithProgress();
    applyStockRefreshResult(response);
    renderBarcodeEntryItems();
    showToast("MAIN available stock refreshed from MYOB.");
  } catch (error) {
    showMessage(error.message);
  } finally {
    state.busy = false;
    elements.refreshBarcodeEntryItems.disabled = false;
    elements.refreshBarcodeEntryStock.disabled = false;
    elements.refreshBarcodeEntryStock.textContent = "↻ Refresh available stock";
    updateBarcodeEntrySummary();
  }
}

function showBarcodeEntry() {
  renderBarcodeEntryItems();
  loadBarcodeEntryItems(false);
}

elements.barcodeEntrySearch.addEventListener("input", () => {
  state.barcodeEntryVisibleLimit = catalogueRenderBatchSize;
  elements.barcodeEntryItemList.scrollTop = 0;
  renderBarcodeEntryItems();
});
elements.barcodeEntryMissingOnly.addEventListener("change", () => {
  state.barcodeEntryVisibleLimit = catalogueRenderBatchSize;
  elements.barcodeEntryItemList.scrollTop = 0;
  renderBarcodeEntryItems();
});
elements.barcodeEntryInStockOnly.addEventListener("change", () => {
  state.barcodeEntryVisibleLimit = catalogueRenderBatchSize;
  elements.barcodeEntryItemList.scrollTop = 0;
  renderBarcodeEntryItems();
});
elements.barcodeEntryItemList.addEventListener("scroll", () => {
  const list = elements.barcodeEntryItemList;
  if (list.scrollTop + list.clientHeight >= list.scrollHeight - 140) {
    loadMoreBarcodeEntryItems();
  }
});
elements.refreshBarcodeEntryItems.addEventListener("click", () => loadBarcodeEntryItems(true));
elements.refreshBarcodeEntryStock.addEventListener("click", refreshBarcodeEntryStock);
elements.clearBarcodeEntryBatch.addEventListener("click", () => {
  pendingBarcodeEntries().clear();
  renderBarcodeEntryItems();
});
document.querySelector("#barcode-entry-close").addEventListener("click", () => {
  elements.barcodeEntryDialog.close();
});
elements.barcodeEntryValue.addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  elements.barcodeEntryForm.requestSubmit();
});
elements.outerPackQuantity.addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  if (elements.outerPackQuantity.reportValidity()) elements.barcodeEntryValue.focus();
});
elements.barcodeEntryForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const item = state.barcodeEntrySelected;
  if (!item) return;
  const barcode = elements.barcodeEntryValue.value.trim();
  const pending = pendingBarcodeEntries();
  const duplicate = [...pending.values()].find(
    (entry) => entry.item_code !== item.item_code
      && entry.barcode.toLocaleLowerCase() === barcode.toLocaleLowerCase()
  );
  if (duplicate) {
    elements.barcodeEntryError.textContent = `That barcode is already queued for ${duplicate.item_code}.`;
    elements.barcodeEntryError.hidden = false;
    elements.barcodeEntryValue.select();
    return;
  }
  pending.set(item.item_code, {
    item_code: item.item_code,
    description: item.description,
    barcode,
    ...(state.mode === "outer" ? { quantity: elements.outerPackQuantity.valueAsNumber } : {}),
  });
  elements.barcodeEntryDialog.close();
  state.barcodeEntrySelected = null;
  renderBarcodeEntryItems();
});

function openBarcodeEntrySendDialog(count) {
  const kind = state.mode === "outer" ? "outer-pack" : "product";
  elements.barcodeEntrySendMessage.textContent = `Preparing ${count} ${kind} barcode${count === 1 ? "" : "s"}…`;
  elements.barcodeEntrySendProgress.max = count;
  elements.barcodeEntrySendProgress.value = 0;
  if (!elements.barcodeEntrySendDialog.open) elements.barcodeEntrySendDialog.showModal();
}

function applyConfirmedBarcodeChanges(updatedItems, removedItems = []) {
  const changes = new Map();
  removedItems.forEach((item) => changes.set(item.item_code.toLocaleUpperCase(), null));
  updatedItems.forEach((item) => changes.set(item.item_code.toLocaleUpperCase(), item.barcode));
  const updateList = (items) => items.forEach((item) => {
    const key = item.item_code.toLocaleUpperCase();
    if (!changes.has(key)) return;
    const barcode = changes.get(key);
    item.barcode = barcode;
    if (Object.hasOwn(item, "barcode_entry_allowed")) {
      item.barcode_entry_allowed = true;
      item.warning = barcode ? `Current barcode ${barcode} will be replaced` : null;
    }
    if (Object.hasOwn(item, "assignable")) {
      item.assignable = true;
      item.warning = null;
    }
    if (Object.hasOwn(item, "printable")) {
      item.printable = Boolean(barcode);
      if (!barcode) item.selected = false;
      item.warning = barcode ? null : "No barcode cross-reference found in MYOB";
    }
  });
  updateList(state.barcodeEntryItems);
  updateList(state.assignmentItems);
  updateList(state.items);
}

function wait(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

async function waitForBarcodeEntryJob(jobId, pollInterval = 400) {
  let pollingFailures = 0;
  while (true) {
    let job;
    try {
      job = await api(`/api/barcode-entry/jobs/${encodeURIComponent(jobId)}`);
      pollingFailures = 0;
    } catch (error) {
      pollingFailures += 1;
      if (pollingFailures > 10 || (error.status && error.status < 500)) throw error;
      elements.barcodeEntrySendMessage.textContent = "Reconnecting to update status…";
      await wait(1000);
      continue;
    }
    elements.barcodeEntrySendMessage.textContent = job.message;
    elements.barcodeEntrySendProgress.max = Math.max(1, job.total);
    elements.barcodeEntrySendProgress.value = job.completed;
    if (job.status === "complete") return job.result;
    if (job.status === "failed") {
      const error = new Error(job.error || "The MYOB barcode update failed.");
      error.status = job.http_status;
      error.detail = job.detail;
      throw error;
    }
    await wait(pollInterval);
  }
}

function showBarcodeEntryResult({ success, title, message, conflicts = [] }) {
  state.barcodeEntryConflicts = conflicts;
  elements.barcodeEntryResultKicker.textContent = success
    ? "MYOB UPDATE COMPLETE"
    : conflicts.length
    ? "BARCODE CLASH"
    : "MYOB UPDATE ERROR";
  elements.barcodeEntryResultTitle.textContent = title;
  elements.barcodeEntryResultMessage.textContent = message;
  elements.barcodeEntryConflicts.replaceChildren();
  elements.barcodeEntryConflicts.hidden = conflicts.length === 0;
  for (const conflict of conflicts) {
    const row = document.createElement("div");
    row.className = "barcode-entry-conflict";
    const owners = conflict.owner_item_codes.join(", ");
    row.innerHTML = "<b></b><small></small>";
    row.querySelector("b").textContent = `${conflict.barcode}: ${conflict.item_code}`;
    row.querySelector("small").textContent = `Currently linked to ${owners}`;
    elements.barcodeEntryConflicts.append(row);
  }
  elements.barcodeEntryReassign.hidden = conflicts.length === 0;
  if (conflicts.length === 1 && conflicts[0].owner_item_codes.length === 1) {
    elements.barcodeEntryReassign.textContent =
      `Sync and remove from ${conflicts[0].owner_item_codes[0]}`;
  } else {
    const ownerCount = conflicts.reduce(
      (count, conflict) => count + conflict.owner_item_codes.length,
      0
    );
    elements.barcodeEntryReassign.textContent =
      `Sync and remove from ${ownerCount} conflicting items`;
  }
  if (!elements.barcodeEntryResultDialog.open) {
    elements.barcodeEntryResultDialog.showModal();
  }
}

function closeBarcodeEntryResult() {
  if (elements.barcodeEntryResultDialog.open) {
    elements.barcodeEntryResultDialog.close();
  }
}

elements.barcodeEntrySendDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
});
window.addEventListener("beforeunload", (event) => {
  if (!state.barcodeEntrySending && !state.assignmentSending && !state.printSending) return;
  event.preventDefault();
  event.returnValue = "";
});

async function sendEnteredBarcodeBatch(reassignments = []) {
  const pending = pendingBarcodeEntries();
  if (!pending.size || state.busy) return;
  const outer = state.mode === "outer";
  const sendingCount = pending.size;
  clearMessage();
  state.busy = true;
  state.barcodeEntrySending = true;
  openBarcodeEntrySendDialog(sendingCount);
  updateBarcodeEntrySummary();
  try {
    const entries = [...pending.values()].map(({ item_code, barcode, quantity }) =>
      outer ? { item_code, barcode, quantity } : { item_code, barcode }
    );
    const started = await api(outer ? "/api/outer-pack-barcode-entry/jobs" : "/api/barcode-entry/jobs", {
      method: "POST",
      body: JSON.stringify(outer ? { entries } : { entries, reassignments }),
    });
    const result = await waitForBarcodeEntryJob(started.job_id, outer ? 2000 : undefined);
    if (outer) {
      const saved = new Map(result.entered.map((item) => [item.item_code, item.outer_packs]));
      for (const item of state.barcodeEntryItems) {
        if (saved.has(item.item_code)) item.outer_packs = saved.get(item.item_code);
      }
      saved.forEach((_packs, code) => pending.delete(code));
    } else {
      applyConfirmedBarcodeChanges(result.entered, result.removed);
      pending.clear();
    }
    renderBarcodeEntryItems();
    if (elements.barcodeEntrySendDialog.open) elements.barcodeEntrySendDialog.close();
    if (outer && result.unconfirmed.length) {
      showBarcodeEntryResult({
        success: false,
        title: "Some outer-pack barcodes could not be confirmed.",
        message: `MYOB confirmed ${result.count} of ${sendingCount}. Still queued: ${result.unconfirmed.join(", ")}. Check MYOB before trying these again.`,
      });
      return;
    }
    const reassignmentCopy = result.reassigned_count
      ? ` ${result.reassigned_count} conflicting link${result.reassigned_count === 1 ? " was" : "s were"} removed.`
      : "";
    showBarcodeEntryResult({
      success: true,
      title: outer ? "Outer-pack barcodes saved." : "Barcodes saved.",
      message: `${result.count} ${outer ? "outer-pack" : "product"} barcode${result.count === 1 ? " was" : "s were"} confirmed in MYOB.${reassignmentCopy}`,
    });
  } catch (error) {
    if (elements.barcodeEntrySendDialog.open) elements.barcodeEntrySendDialog.close();
    const conflicts = error.detail?.code === "barcode_ownership_conflict"
      && Array.isArray(error.detail.conflicts)
      ? error.detail.conflicts
      : [];
    if (conflicts.length) {
      showBarcodeEntryResult({
        success: false,
        title: "Barcode clash found.",
        message: "Nothing was changed. Check the clash below. If the scanned barcode is correct, use the red button to remove it from the incorrect item and sync this batch.",
        conflicts,
      });
    } else {
      showBarcodeEntryResult({
        success: false,
        title: outer ? "Outer-pack barcode update could not be completed." : "Barcodes were not saved.",
        message: outer ? error.message : `${error.message} Check the error and retry the batch.`,
      });
    }
  } finally {
    state.busy = false;
    state.barcodeEntrySending = false;
    if (elements.barcodeEntrySendDialog.open) elements.barcodeEntrySendDialog.close();
    renderBarcodeEntryItems();
  }
}

elements.sendEnteredBarcodes.addEventListener("click", () => {
  sendEnteredBarcodeBatch();
});

document.querySelector("#barcode-entry-result-close").addEventListener(
  "click",
  closeBarcodeEntryResult
);
document.querySelector("#barcode-entry-result-done").addEventListener(
  "click",
  closeBarcodeEntryResult
);
elements.barcodeEntryReassign.addEventListener("click", () => {
  const reassignments = state.barcodeEntryConflicts.flatMap((conflict) =>
    conflict.owner_item_codes.map((fromItemCode) => ({
      item_code: conflict.item_code,
      barcode: conflict.barcode,
      from_item_code: fromItemCode,
    }))
  );
  closeBarcodeEntryResult();
  sendEnteredBarcodeBatch(reassignments);
});

function showAssignmentAccess() {
  const unlocked = Boolean(state.barcodeAdminToken);
  elements.assignLocked.hidden = unlocked;
  elements.assignWorkspace.hidden = !unlocked;
  if (!unlocked) {
    if (!elements.assignPinDialog.open) elements.assignPinDialog.showModal();
    return;
  }
  if (!state.assignmentItems.length) loadAssignmentItems(false);
  else renderAssignmentItems();
}

function assignmentMatches(item, query) {
  if (elements.assignMissingOnly.checked && hasUsableBarcode(item)) return false;
  return matchesSearchTerms(item, query);
}

function updateAssignmentSummary() {
  const count = state.assignmentSelected.size;
  elements.assignCount.textContent = `${count} item${count === 1 ? "" : "s"} selected`;
  elements.reviewAssignments.disabled = state.busy || count === 0;
  elements.assignmentLimitCopy.hidden = state.assignmentLargeBatchUnlocked;
  elements.unlockLargeAssignments.hidden = state.assignmentLargeBatchUnlocked;
  elements.largeAssignmentsUnlocked.hidden = !state.assignmentLargeBatchUnlocked;
}

function filteredAssignmentItems() {
  const query = elements.assignSearch.value.trim().toLocaleLowerCase();
  return state.assignmentItems
    .filter((item) => assignmentMatches(item, query))
    .sort((left, right) => naturalCollator.compare(left.item_code, right.item_code));
}

function loadMoreAssignmentItems() {
  const total = filteredAssignmentItems().length;
  if (state.assignmentVisibleLimit >= total) return;
  const scrollTop = elements.assignItemList.scrollTop;
  state.assignmentVisibleLimit += catalogueRenderBatchSize;
  renderAssignmentItems();
  elements.assignItemList.scrollTop = scrollTop;
}

function renderAssignmentItems() {
  const matches = filteredAssignmentItems();
  const visible = matches.slice(0, state.assignmentVisibleLimit);
  elements.assignItemList.replaceChildren();

  for (const item of visible) {
    const row = document.createElement("article");
    row.className = `assign-item-row ${item.assignable ? "" : "existing"}`;
    row.innerHTML = `
      <div class="assign-check"><label class="check-control"><input type="checkbox" /><span aria-hidden="true">✓</span><span class="sr-only"></span></label></div>
      <div><b></b><code></code></div>
      <div class="assign-current-barcode"><code></code></div>`;
    const checkbox = row.querySelector("input");
    checkbox.checked = state.assignmentSelected.has(item.item_code);
    checkbox.disabled = !item.assignable;
    row.querySelector(".sr-only").textContent = `Assign a barcode to ${item.item_code}`;
    row.querySelector("b").textContent = item.description;
    row.querySelectorAll("code")[0].textContent = item.item_code;
    const barcode = row.querySelector(".assign-current-barcode code");
    barcode.textContent = item.barcode || "No barcode";
    barcode.classList.toggle("missing-barcode", !item.barcode || item.barcode.toLocaleLowerCase() === "x");
    if (item.warning) barcode.title = item.warning;
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        if (
          !state.assignmentLargeBatchUnlocked
          && state.assignmentSelected.size >= defaultMaxAssignmentItems
        ) {
          checkbox.checked = false;
          showMessage(
            `A barcode assignment batch is limited to ${defaultMaxAssignmentItems} items unless a larger batch is unlocked.`,
            "info"
          );
          return;
        }
        state.assignmentSelected.add(item.item_code);
      } else state.assignmentSelected.delete(item.item_code);
      updateAssignmentSummary();
    });
    elements.assignItemList.append(row);
  }

  if (!visible.length) {
    const empty = document.createElement("p");
    empty.className = "assign-empty";
    empty.textContent = "No active stock items match this search.";
    elements.assignItemList.append(empty);
  }
  appendLoadMoreControl(
    elements.assignItemList,
    matches.length,
    visible.length,
    loadMoreAssignmentItems
  );
  const limitCopy = matches.length > visible.length ? ` · showing ${visible.length}` : "";
  const storedCopy = state.assignmentStoredAt
    ? ` · stored ${new Date(state.assignmentStoredAt * 1000).toLocaleString("en-NZ", { dateStyle: "medium", timeStyle: "short" })}`
    : "";
  elements.assignMeta.textContent = `${matches.length} matching of ${state.assignmentItems.length} active items${limitCopy}${storedCopy}`;
  updateAssignmentSummary();
}

async function loadAssignmentItems(refresh = false) {
  state.busy = true;
  elements.assignLoading.hidden = false;
  elements.assignLoadingTitle.textContent = refresh
    ? "Refreshing stock items from MYOB…"
    : "Loading the stock-item catalogue…";
  elements.assignWorkspace.setAttribute("aria-busy", "true");
  elements.refreshAssignItems.disabled = true;
  elements.refreshAssignItems.textContent = refresh ? "Refreshing…" : "Loading…";
  elements.assignMeta.textContent = refresh ? "Refreshing active stock items from MYOB…" : "Loading active stock items…";
  elements.reviewAssignments.disabled = true;
  try {
    const response = await api(`/api/barcode-admin/items${refresh ? "?refresh=true" : ""}`, { barcodeAdmin: true });
    state.assignmentItems = response.items;
    state.assignmentStoredAt = response.stored_at;
    state.assignmentVisibleLimit = catalogueRenderBatchSize;
    elements.assignItemList.scrollTop = 0;
    state.assignmentSelected = new Set(
      [...state.assignmentSelected].filter((code) => response.items.some((item) => item.item_code === code && item.assignable))
    );
    renderAssignmentItems();
  } catch (error) {
    if (error.status === 401) showAssignmentAccess();
    showMessage(error.message);
  } finally {
    state.busy = false;
    elements.assignLoading.hidden = true;
    elements.assignWorkspace.removeAttribute("aria-busy");
    elements.refreshAssignItems.disabled = false;
    elements.refreshAssignItems.textContent = "↻ Refresh from MYOB";
    updateAssignmentSummary();
  }
}

function renderAssignmentPreview(preview) {
  elements.assignmentPreviewList.replaceChildren();
  const visibleAssignments = preview.assignments.slice(0, 500);
  for (const assignment of visibleAssignments) {
    const row = document.createElement("div");
    row.className = "assignment-preview-row";
    row.innerHTML = "<div><b></b><small></small></div><code></code>";
    row.querySelector("b").textContent = assignment.item_code;
    const action = assignment.action === "replace"
      ? `Replace ${assignment.previous_barcode || "existing Barcode row"}`
      : "Create new Barcode row";
    row.querySelector("small").textContent = `${assignment.description} · ${action}`;
    row.querySelector("code").textContent = assignment.barcode;
    elements.assignmentPreviewList.append(row);
  }
  if (preview.assignments.length > visibleAssignments.length) {
    const remainder = document.createElement("p");
    remainder.className = "assignment-preview-remainder";
    remainder.textContent = `${preview.assignments.length - visibleAssignments.length} additional assignments are selected and will also be written.`;
    elements.assignmentPreviewList.append(remainder);
  }
  elements.assignmentWriteWarning.hidden = preview.writes_enabled;
  elements.commitAssignments.disabled = !preview.writes_enabled;
  elements.commitAssignments.textContent = `Assign ${preview.assignments.length} barcode${preview.assignments.length === 1 ? "" : "s"} in MYOB`;
  if (!elements.assignmentPreviewDialog.open) elements.assignmentPreviewDialog.showModal();
}

document.querySelector("#unlock-assign").addEventListener("click", () => {
  if (!elements.assignPinDialog.open) elements.assignPinDialog.showModal();
});

document.querySelector("#assign-pin-close").addEventListener("click", () => elements.assignPinDialog.close());
document.querySelector("#assign-pin-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  clearMessage();
  const pinInput = document.querySelector("#assign-pin");
  try {
    const response = await api("/api/barcode-admin/login", {
      method: "POST",
      body: JSON.stringify({ pin: pinInput.value }),
    });
    state.barcodeAdminToken = response.token;
    state.assignmentLargeBatchUnlocked = false;
    pinInput.value = "";
    elements.assignPinDialog.close();
    showAssignmentAccess();
  } catch (error) {
    showMessage(error.message);
    pinInput.select();
  }
});

elements.assignSearch.addEventListener("input", () => {
  state.assignmentVisibleLimit = catalogueRenderBatchSize;
  elements.assignItemList.scrollTop = 0;
  renderAssignmentItems();
});
elements.assignMissingOnly.addEventListener("change", () => {
  state.assignmentVisibleLimit = catalogueRenderBatchSize;
  elements.assignItemList.scrollTop = 0;
  renderAssignmentItems();
});
elements.assignItemList.addEventListener("scroll", () => {
  const list = elements.assignItemList;
  if (list.scrollTop + list.clientHeight >= list.scrollHeight - 140) {
    loadMoreAssignmentItems();
  }
});
elements.refreshAssignItems.addEventListener("click", () => loadAssignmentItems(true));
elements.unlockLargeAssignments.addEventListener("click", () => {
  elements.largeBatchPinError.hidden = true;
  if (!elements.largeBatchPinDialog.open) elements.largeBatchPinDialog.showModal();
  document.querySelector("#large-batch-pin").focus();
});
document.querySelector("#large-batch-pin-close").addEventListener("click", () => {
  elements.largeBatchPinDialog.close();
});
document.querySelector("#large-batch-pin-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const pinInput = document.querySelector("#large-batch-pin");
  elements.largeBatchPinError.hidden = true;
  try {
    await api("/api/barcode-admin/unlock-large-batches", {
      method: "POST",
      barcodeAdmin: true,
      body: JSON.stringify({ pin: pinInput.value }),
    });
    state.assignmentLargeBatchUnlocked = true;
    pinInput.value = "";
    elements.largeBatchPinDialog.close();
    updateAssignmentSummary();
    showMessage("Larger barcode batches are unlocked for this administration session.", "info");
  } catch (error) {
    elements.largeBatchPinError.textContent = error.message;
    elements.largeBatchPinError.hidden = false;
    pinInput.select();
  }
});
elements.selectFilteredAssignItems.addEventListener("click", () => {
  clearMessage();
  const filtered = filteredAssignmentItems().filter((item) => item.assignable);
  let skipped = 0;
  for (const item of filtered) {
    if (state.assignmentSelected.has(item.item_code)) continue;
    if (
      !state.assignmentLargeBatchUnlocked
      && state.assignmentSelected.size >= defaultMaxAssignmentItems
    ) {
      skipped += 1;
      continue;
    }
    state.assignmentSelected.add(item.item_code);
  }
  if (skipped) {
    showMessage(
      `${defaultMaxAssignmentItems} items selected—the normal safe batch limit. Re-enter the PIN to unlock the remaining ${skipped}.`,
      "info"
    );
  }
  renderAssignmentItems();
});
document.querySelector("#clear-assign-selection").addEventListener("click", () => {
  state.assignmentSelected.clear();
  renderAssignmentItems();
});

elements.reviewAssignments.addEventListener("click", async () => {
  if (!state.assignmentSelected.size || state.busy) return;
  state.busy = true;
  updateAssignmentSummary();
  elements.reviewAssignments.textContent = "Reserving barcode numbers…";
  showMessage(
    "Reserving permanent, unique barcode numbers. The first reservation after this upgrade scans all MYOB items and can take a few minutes.",
    "info"
  );
  try {
    const preview = await api("/api/barcode-admin/assignments/preview", {
      method: "POST",
      barcodeAdmin: true,
      body: JSON.stringify({ item_codes: [...state.assignmentSelected] }),
    });
    state.assignmentPreview = preview;
    clearMessage();
    renderAssignmentPreview(preview);
  } catch (error) {
    if (error.status === 401) showAssignmentAccess();
    showMessage(error.message);
  } finally {
    state.busy = false;
    elements.reviewAssignments.textContent = "Review assignments";
    updateAssignmentSummary();
  }
});

document.querySelector("#assignment-preview-close").addEventListener("click", () => {
  if (!state.assignmentSending) elements.assignmentPreviewDialog.close();
});
elements.assignmentPreviewDialog.addEventListener("cancel", (event) => {
  if (state.assignmentSending) event.preventDefault();
});

async function waitForBarcodeAssignmentJob(jobId) {
  let pollingFailures = 0;
  while (true) {
    let job;
    try {
      job = await api(
        `/api/barcode-admin/assignments/jobs/${encodeURIComponent(jobId)}`,
        { barcodeAdmin: true }
      );
      pollingFailures = 0;
    } catch (error) {
      pollingFailures += 1;
      if (pollingFailures > 10 || (error.status && error.status < 500)) throw error;
      elements.assignmentSendMessage.textContent = "Reconnecting to update status…";
      elements.commitAssignments.textContent = "Reconnecting to update status…";
      await wait(1000);
      continue;
    }
    elements.assignmentSendMessage.textContent = job.message;
    elements.assignmentSendMeter.max = Math.max(1, job.total);
    elements.assignmentSendMeter.value = job.completed;
    elements.commitAssignments.textContent = job.message;
    if (job.status === "complete") return job.result;
    if (job.status === "failed") {
      const error = new Error(job.error || "The MYOB barcode assignment failed.");
      error.status = job.http_status;
      error.detail = job.detail;
      throw error;
    }
    await wait(400);
  }
}

elements.commitAssignments.addEventListener("click", async () => {
  if (!state.assignmentPreview || state.busy) return;
  state.busy = true;
  state.assignmentSending = true;
  elements.commitAssignments.disabled = true;
  elements.commitAssignments.textContent = "Preparing MYOB update…";
  elements.assignmentSendProgress.hidden = false;
  elements.assignmentSendMessage.textContent = "Preparing barcode assignments…";
  elements.assignmentSendMeter.max = state.assignmentPreview.assignments.length;
  elements.assignmentSendMeter.value = 0;
  try {
    const started = await api("/api/barcode-admin/assignments/jobs", {
      method: "POST",
      barcodeAdmin: true,
      body: JSON.stringify({ preview_token: state.assignmentPreview.preview_token }),
    });
    const result = await waitForBarcodeAssignmentJob(started.job_id);
    applyConfirmedBarcodeChanges(result.assigned);
    result.assigned.forEach((item) => state.assignmentSelected.delete(item.item_code));
    elements.assignmentPreviewDialog.close();
    state.assignmentPreview = null;
    renderAssignmentItems();
    showToast(`${result.count} barcode${result.count === 1 ? "" : "s"} assigned in MYOB.`);
    state.lastAssignedItems = result.assigned;
    state.stockLabelRefreshRequested = false;
    rememberAssignedItems(result.assigned);
    elements.assignmentCompleteSummary.textContent = `${result.count} barcode${result.count === 1 ? " was" : "s were"} assigned successfully.`;
    elements.stockLabelError.hidden = true;
    elements.stockLabelReauth.hidden = true;
    if (!elements.assignmentCompleteDialog.open) elements.assignmentCompleteDialog.showModal();
  } catch (error) {
    elements.assignmentPreviewDialog.close();
    state.assignmentPreview = null;
    if (error.status === 401) {
      showAssignmentAccess();
    }
    showMessage(`${error.message} Review the assignments again before retrying.`);
  } finally {
    state.busy = false;
    state.assignmentSending = false;
    elements.assignmentSendProgress.hidden = true;
    if (state.assignmentPreview) renderAssignmentPreview(state.assignmentPreview);
    updateAssignmentSummary();
  }
});

function closeAssignmentCompleteDialog() {
  if (elements.assignmentCompleteDialog.open) elements.assignmentCompleteDialog.close();
}

document.querySelector("#assignment-complete-close").addEventListener("click", closeAssignmentCompleteDialog);
document.querySelector("#assignment-complete-done").addEventListener("click", () => {
  forgetAssignedItems();
  state.lastAssignedItems = [];
  closeAssignmentCompleteDialog();
});

function showStockLabelReauthentication(message = "Your barcode administration session has expired.") {
  elements.stockLabelError.textContent = message;
  elements.stockLabelError.hidden = false;
  elements.stockLabelReauthCopy.textContent = `The ${state.lastAssignedItems.length}-item assigned list is still safely held and will be used after login.`;
  elements.stockLabelReauthError.hidden = true;
  elements.stockLabelReauth.hidden = false;
  elements.prepareStockLabels.disabled = true;
  elements.refreshAndPrepareStockLabels.disabled = true;
  document.querySelector("#stock-label-pin").focus();
}

async function prepareAssignedStockLabels(refreshStock = false) {
  if (!state.lastAssignedItems.length || state.busy) return;
  state.stockLabelRefreshRequested = refreshStock;
  if (!state.barcodeAdminToken) {
    showStockLabelReauthentication("Barcode administration PIN required");
    return;
  }
  state.busy = true;
  clearMessage();
  elements.stockLabelError.hidden = true;
  elements.stockLabelReauth.hidden = true;
  elements.stockLabelProgress.hidden = refreshStock;
  elements.prepareStockLabels.disabled = true;
  elements.refreshAndPrepareStockLabels.disabled = true;
  elements.prepareStockLabels.textContent = refreshStock ? "Waiting for refresh…" : "Checking cache…";
  elements.stockLabelProgressTitle.textContent = refreshStock
    ? "Refreshing MAIN available stock from MYOB…"
    : "Checking stored MAIN stock…";
  elements.stockLabelProgressDetail.textContent = refreshStock
    ? "The StockAvailability GI normally returns the warehouse snapshot in seconds."
    : "A valid stored snapshot is used immediately.";
  try {
    if (refreshStock) {
      const stock = await refreshStockWithProgress();
      applyStockRefreshResult(stock);
      elements.stockLabelProgressTitle.textContent = "Preparing labels from refreshed stock…";
    }
    const response = await api("/api/barcode-admin/stock-labels", {
      method: "POST",
      barcodeAdmin: true,
      body: JSON.stringify({ item_codes: state.lastAssignedItems.map((item) => item.item_code) }),
    });
    forgetAssignedItems();
    closeAssignmentCompleteDialog();
    if (!response.items.length) {
      elements.results.hidden = true;
      showMessage("None of the newly assigned items has QtyAvailable in MAIN.", "info");
      return;
    }
    state.items = response.items;
    state.resultMode = "stock";
    state.sortMode = "natural";
    state.reference = "MAIN stock after barcode assignment";
    applyResultSort();
    const zeroCopy = response.zero_stock.length
      ? ` · ${response.zero_stock.length} with no available stock`
      : "";
    renderResults({
      kicker: "MAIN AVAILABLE STOCK",
      title: "New barcode labels",
      meta: `${response.items.length} item${response.items.length === 1 ? "" : "s"} ready${zeroCopy}`,
    });
    elements.results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    if (error.status === 401) showStockLabelReauthentication(error.message);
    else {
      elements.stockLabelError.textContent = error.message;
      elements.stockLabelError.hidden = false;
    }
  } finally {
    state.busy = false;
    elements.stockLabelProgress.hidden = true;
    elements.prepareStockLabels.disabled = !elements.stockLabelReauth.hidden;
    elements.refreshAndPrepareStockLabels.disabled = !elements.stockLabelReauth.hidden;
    elements.prepareStockLabels.textContent = "Use stored stock";
    elements.refreshAndPrepareStockLabels.textContent = "Refresh stock first";
    updateAssignmentSummary();
    updateSummary();
  }
}

elements.prepareStockLabels.addEventListener("click", () => prepareAssignedStockLabels(false));
elements.refreshAndPrepareStockLabels.addEventListener("click", () => prepareAssignedStockLabels(true));
document.querySelector("#stock-label-reauth").addEventListener("submit", async (event) => {
  event.preventDefault();
  const pinInput = document.querySelector("#stock-label-pin");
  const submitButton = event.currentTarget.querySelector("button[type='submit']");
  elements.stockLabelReauthError.hidden = true;
  submitButton.disabled = true;
  submitButton.textContent = "Logging in…";
  try {
    const response = await api("/api/barcode-admin/login", {
      method: "POST",
      body: JSON.stringify({ pin: pinInput.value }),
    });
    state.barcodeAdminToken = response.token;
    state.assignmentLargeBatchUnlocked = false;
    pinInput.value = "";
    elements.stockLabelReauth.hidden = true;
    elements.stockLabelError.hidden = true;
    elements.prepareStockLabels.disabled = false;
    elements.refreshAndPrepareStockLabels.disabled = false;
    await prepareAssignedStockLabels(state.stockLabelRefreshRequested);
  } catch (error) {
    elements.stockLabelReauthError.textContent = error.message;
    elements.stockLabelReauthError.hidden = false;
    pinInput.select();
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Log in and prepare labels";
  }
});

function closePrintResultDialog() {
  if (elements.printResultDialog.open) elements.printResultDialog.close();
}

document.querySelector("#print-result-close").addEventListener("click", closePrintResultDialog);
document.querySelector("#print-result-done").addEventListener("click", closePrintResultDialog);

const recoveredAssignedItems = restoreAssignedItems();
if (recoveredAssignedItems.length) {
  state.lastAssignedItems = recoveredAssignedItems;
  elements.assignmentCompleteSummary.textContent = `${recoveredAssignedItems.length} assigned barcode${recoveredAssignedItems.length === 1 ? " was" : "s were"} recovered from this browser session.`;
  elements.stockLabelError.hidden = true;
  if (!elements.assignmentCompleteDialog.open) elements.assignmentCompleteDialog.showModal();
}

checkPrinter();
checkManualStockStatus();

if ("serviceWorker" in navigator && (window.isSecureContext || location.hostname === "localhost")) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").catch(() => {
      // The app remains usable if the browser declines offline shell caching.
    });
  });
}
