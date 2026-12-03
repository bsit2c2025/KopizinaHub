(() => {
  const app = document.querySelector("[data-booking-app]");
  const form = document.querySelector("[data-booking-form]");
  if (!app || !form) return;
  document.documentElement.classList.add("has-booking-js");

  const $ = (selector, root = app) => root.querySelector(selector);
  const $$ = (selector, root = app) => [...root.querySelectorAll(selector)];
  const value = (name) => form.elements[name]?.value || "";
  const byName = (name) => form.elements[name];
  const calendarGrid = $("[data-calendar-grid]");
  const dateInput = byName("visit_date");
  const startInput = byName("start_time");
  const endInput = byName("end_time");
  const seatInput = byName("seat");
  const holdInput = byName("hold_token");
  const partyInput = byName("party_size");
  const dialog = $("[data-review-dialog]");
  let viewMonth = new Date();
  let holdDeadline = 0;
  let countdownTimer = null;
  let requestSequence = 0;
  const draftKey = `kopizina-booking-${app.dataset.draftKey || "member"}`;

  const dateString = (date) => {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  };
  const currentRate = () => $("input[name='pass_type']:checked")?.value || "";
  const rateCard = () => $("input[name='pass_type']:checked")?.closest("[data-pass-option]");
  const formatMoney = (amount) => `₱${Number(amount).toFixed(2)}`;
  const prettyDate = (raw) => {
    if (!raw) return "Choose a date";
    const [year, month, day] = raw.split("-").map(Number);
    return new Intl.DateTimeFormat("en-PH", { weekday: "short", month: "short", day: "numeric", year: "numeric" }).format(new Date(year, month - 1, day));
  };
  const prettyTime = (raw) => {
    if (!raw) return "Choose a time";
    const [hour, minute] = raw.split(":").map(Number);
    const date = new Date();
    date.setHours(hour, minute, 0, 0);
    return new Intl.DateTimeFormat("en-PH", { hour: "numeric", minute: "2-digit" }).format(date);
  };
  const queryParams = (extras = {}) => {
    const params = new URLSearchParams({ pass_type: currentRate(), party_size: partyInput.value || "1", ...extras });
    if (app.dataset.excludeId) params.set("exclude_reservation_id", app.dataset.excludeId);
    return params;
  };
  const csrfToken = () => form.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

  async function fetchJson(url, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    const response = await fetch(url, { ...options, headers });
    const contentType = response.headers.get("content-type") || "";
    if (!contentType.toLowerCase().includes("application/json")) {
      if (response.redirected) {
        throw new Error("Your sign-in session may have expired. Sign in again, then reload this booking page.");
      }
      throw new Error(`The server returned an unexpected response (HTTP ${response.status}). Please refresh and try again.`);
    }

    let data;
    try {
      data = await response.json();
    } catch (_) {
      throw new Error(`The server returned invalid JSON (HTTP ${response.status}). Please refresh and try again.`);
    }
    if (!response.ok) throw new Error(data.error || `The request failed (HTTP ${response.status}).`);
    return data;
  }

  function setTicket(name, text) {
    $$(`[data-ticket-value='${name}']`).forEach((node) => { node.textContent = text; });
    $$(`[data-review-value='${name}']`).forEach((node) => { node.textContent = text; });
  }

  function updateTicket() {
    $$("[data-pass-option]").forEach((card) => {
      const radio = card.querySelector("input[type=radio]");
      card.classList.toggle("is-selected", radio.checked);
    });
    const card = rateCard();
    const price = card ? Number(card.dataset.price) : 0;
    const literati = app.dataset.literatiActive === "true" && card?.dataset.discount === "true";
    const discount = literati ? Math.round(price * 10) / 100 : 0;
    const total = price - discount;
    setTicket("plan", card?.dataset.optionTitle || "Choose a rate");
    setTicket("subtotal", formatMoney(price));
    setTicket("discount", `−${formatMoney(discount)}`);
    setTicket("total", formatMoney(total));
    const discountRow = $("[data-discount-row]");
    discountRow.hidden = !discount;
    setTicket("date", prettyDate(dateInput.value));
    setTicket("time", startInput.value ? `${prettyTime(startInput.value)}–${prettyTime(endInput.value)}` : "Choose a time");
    const selectedSeat = seatInput.selectedOptions?.[0];
    const seat = selectedSeat?.value ? selectedSeat.textContent.trim() : "No seat requested";
    setTicket("seat", seat);
    setTicket("party", `${partyInput.value || 1} ${(Number(partyInput.value || 1) === 1) ? "guest" : "guests"}`);
    const dateLabel = $("[data-selected-date-label]");
    if (dateLabel) dateLabel.textContent = dateInput.value ? prettyDate(dateInput.value) : "Select a date first";

    const isFlexible = currentRate() === "all_day_flexible";
    $("[data-seat-policy]").textContent = isFlexible
      ? "Flexible All-Day does not guarantee a seat. You may request one; staff will confirm availability."
      : "Seat requests stay pending until a floor manager confirms them. A selection is temporarily held for five minutes.";
    $("[data-party-help]").textContent = currentRate() === "barkada_3_hour"
      ? "Barkada Bundle covers up to five guests and requires a group table."
      : "This rate is for one guest. Choose Barkada Bundle for a group.";
    updateProgress();
  }

  function updateProgress() {
    const card = rateCard();
    const seatNeeded = card?.dataset.seatRequired === "true";
    let currentStep = currentRate() ? 1 : 0;
    if (dateInput.value && startInput.value) currentStep = 2;
    if (dateInput.value && startInput.value && (!seatNeeded || seatInput.value)) currentStep = 3;
    $$(".booking-progress span").forEach((step, index) => {
      step.classList.toggle("is-current", index === currentStep);
      step.classList.toggle("is-done", index < currentStep);
      step.setAttribute("aria-current", index === currentStep ? "step" : "false");
    });
  }

  function saveDraft() {
    const draft = { rate: currentRate(), date: dateInput.value, start: startInput.value, party: partyInput.value };
    try { sessionStorage.setItem(draftKey, JSON.stringify(draft)); } catch (_) { /* storage may be disabled */ }
  }

  function restoreDraft() {
    if (dateInput.value || startInput.value) return;
    try {
      const draft = JSON.parse(sessionStorage.getItem(draftKey) || "null");
      if (!draft) return;
      const radio = form.querySelector(`input[name='pass_type'][value='${CSS.escape(draft.rate)}']`);
      if (radio) radio.checked = true;
      if (draft.party && Number(draft.party) >= 1 && Number(draft.party) <= 5) partyInput.value = draft.party;
      if (draft.date) dateInput.value = draft.date;
      if (draft.start) startInput.value = draft.start;
      sessionStorage.removeItem(draftKey);
    } catch (_) { /* ignore stale or unavailable storage */ }
  }

  function clearHoldUI() {
    if (countdownTimer) clearInterval(countdownTimer);
    countdownTimer = null;
    holdDeadline = 0;
    holdInput.value = "";
    $("[data-hold-status]").hidden = true;
  }

  async function releaseHold(announce = false) {
    const hadHold = Boolean(holdInput.value);
    clearHoldUI();
    if (hadHold) {
      try {
        await fetch(app.dataset.releaseUrl, { method: "POST", headers: { "X-CSRFToken": csrfToken() }, credentials: "same-origin" });
      } catch (_) { /* server expiry remains the safety net */ }
    }
    if (announce && hadHold) setSeatMessage("Your temporary seat hold was released.");
  }

  function setSeatMessage(message, error = false) {
    const node = $("[data-seat-message]");
    if (!node) return;
    node.textContent = message;
    node.classList.toggle("is-error", error);
    node.hidden = false;
  }

  function updateCountdown() {
    const remaining = Math.max(0, Math.ceil((holdDeadline - Date.now()) / 1000));
    const min = String(Math.floor(remaining / 60));
    const sec = String(remaining % 60).padStart(2, "0");
    $("[data-hold-countdown]").textContent = `${min}:${sec}`;
    if (!remaining) {
      releaseHold();
      seatInput.value = "";
      setTicket("seat", "Choose from floor plan");
      setSeatMessage("Your five-minute seat hold expired. Choose the seat again to continue.", true);
      fetchSeats();
    }
  }

  async function loadMonth() {
    const year = viewMonth.getFullYear();
    const month = viewMonth.getMonth();
    const monthString = `${year}-${String(month + 1).padStart(2, "0")}`;
    $("[data-calendar-title]").textContent = new Intl.DateTimeFormat("en-PH", { month: "long", year: "numeric" }).format(viewMonth);
    calendarGrid.replaceChildren();
    const offset = (new Date(year, month, 1).getDay() + 6) % 7;
    for (let i = 0; i < offset; i += 1) {
      const blank = document.createElement("span");
      blank.className = "calendar-day calendar-day--blank";
      blank.setAttribute("aria-hidden", "true");
      calendarGrid.append(blank);
    }
    const last = new Date(year, month + 1, 0).getDate();
    const buttons = [];
    for (let day = 1; day <= last; day += 1) {
      const date = new Date(year, month, day);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "calendar-day";
      button.textContent = String(day);
      button.dataset.date = dateString(date);
      button.disabled = date < new Date(new Date().setHours(0, 0, 0, 0)) || date.getDay() === 0;
      button.setAttribute("aria-label", prettyDate(button.dataset.date));
      button.addEventListener("click", async () => {
        await releaseHold();
        dateInput.value = button.dataset.date;
        startInput.value = "";
        endInput.value = "";
        seatInput.value = "";
        startTimesView([]);
        $$(".calendar-day.is-selected").forEach((item) => item.classList.remove("is-selected"));
        button.classList.add("is-selected");
        updateTicket();
        saveDraft();
        await loadSlots();
      });
      if (button.dataset.date === dateInput.value) button.classList.add("is-selected");
      buttons.push(button);
      calendarGrid.append(button);
    }
    if (!currentRate()) {
      $("[data-calendar-status]").textContent = "Choose a rate to load availability.";
      return;
    }
    $("[data-calendar-status]").textContent = "Loading available dates…";
    try {
      const params = queryParams({ month: monthString });
      const data = await fetchJson(`${app.dataset.availabilityUrl}?${params}`, { credentials: "same-origin" });
      buttons.forEach((button) => {
        const available = Boolean(data.available_dates?.[button.dataset.date]);
        button.disabled = button.disabled || !available;
        button.classList.toggle("is-available", available && !button.disabled);
        if (!available) button.title = "No available times for this date";
      });
      const selectedButton = buttons.find((button) => button.dataset.date === dateInput.value);
      if (selectedButton?.disabled) {
        const nextAvailable = buttons.find((button) => !button.disabled && button.classList.contains("is-available"));
        if (nextAvailable) {
          dateInput.value = nextAvailable.dataset.date;
          $$(".calendar-day.is-selected").forEach((item) => item.classList.remove("is-selected"));
          nextAvailable.classList.add("is-selected");
          saveDraft();
        }
      }
      $("[data-calendar-status]").textContent = "Unavailable dates are disabled. Choose an open date.";
    } catch (error) {
      $("[data-calendar-status]").textContent = error.message;
    }
  }

  function startTimesView(slots) {
    const area = $("[data-time-slots]");
    area.replaceChildren();
    if (!slots.length) {
      const message = document.createElement("p");
      message.className = "muted";
      message.textContent = dateInput.value ? "No start times available. Choose another date." : "Choose an available date to see times.";
      area.append(message);
      return;
    }
    const flexible = currentRate() === "all_day_flexible";
    slots.forEach((slot) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "time-slot";
      button.dataset.start = slot.start;
      button.dataset.end = slot.end;
      button.disabled = slot.available_count === 0 && !flexible;
      button.classList.toggle("is-selected", startInput.value === slot.start);
      button.innerHTML = `<strong>${prettyTime(slot.start)}</strong><small>${slot.available_count} ${slot.available_count === 1 ? "seat" : "seats"} open</small>`;
      button.addEventListener("click", async () => {
        await releaseHold();
        startInput.value = slot.start;
        endInput.value = slot.end;
        seatInput.value = "";
        $$(".time-slot.is-selected").forEach((item) => item.classList.remove("is-selected"));
        button.classList.add("is-selected");
        updateTicket();
        saveDraft();
        await fetchSeats();
      });
      area.append(button);
    });
  }

  async function loadSlots() {
    if (!dateInput.value || !currentRate()) return;
    const sequence = ++requestSequence;
    try {
      const params = queryParams({ date: dateInput.value });
      const data = await fetchJson(`${app.dataset.availabilityUrl}?${params}`, { credentials: "same-origin" });
      if (sequence !== requestSequence) return;
      startTimesView(data.slots || []);
      if (startInput.value) {
        const selected = (data.slots || []).find((slot) => slot.start === startInput.value);
        if (selected) {
          endInput.value = selected.end;
          await fetchSeats();
        } else {
          startInput.value = "";
          endInput.value = "";
        }
      }
    } catch (error) {
      startTimesView([]);
      $("[data-calendar-status]").textContent = error.message;
    }
  }

  async function fetchSeats() {
    const selected = currentRate();
    if (!selected || !dateInput.value || !startInput.value) {
      $$(".floor-seat").forEach((button) => { button.disabled = true; button.dataset.state = "loading"; button.querySelector("small").textContent = "Choose a time"; });
      return;
    }
    try {
      const params = queryParams({ date: dateInput.value, start_time: startInput.value });
      const data = await fetchJson(`${app.dataset.availabilityUrl}?${params}`, { credentials: "same-origin" });
      const statusMap = new Map(data.seats.map((seat) => [String(seat.id), seat]));
      $$(".floor-seat").forEach((button) => {
        const seat = statusMap.get(button.dataset.seatId);
        if (!seat) return;
        button.dataset.state = seat.state;
        const canSelect = ["open", "yours"].includes(seat.state);
        button.disabled = !canSelect;
        button.classList.toggle("is-selected", seatInput.value === button.dataset.seatId);
        button.querySelector("small").textContent = seat.state === "open" ? "Open" : seat.state === "yours" ? "Held for you" : seat.state === "held" ? "Held" : seat.state === "occupied" ? "Reserved" : "Unavailable";
        button.setAttribute("aria-label", `${seat.code}, ${button.querySelector("small").textContent}, capacity ${seat.capacity}`);
        button.setAttribute("aria-pressed", String(seatInput.value === button.dataset.seatId));
      });
    } catch (error) {
      setSeatMessage(error.message, true);
    }
  }

  async function selectSeat(button) {
    if (!dateInput.value || !startInput.value) {
      setSeatMessage("Choose a visit date and time first.", true);
      return;
    }
    if (holdInput.value && seatInput.value === button.dataset.seatId) return;
    const payload = {
      pass_type: currentRate(), date: dateInput.value, start_time: startInput.value,
      seat_id: button.dataset.seatId, party_size: Number(partyInput.value || 1),
      exclude_reservation_id: app.dataset.excludeId,
    };
    button.disabled = true;
    try {
      const data = await fetchJson(app.dataset.holdUrl, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
        body: JSON.stringify(payload),
      });
      seatInput.value = button.dataset.seatId;
      holdInput.value = data.token;
      holdDeadline = Date.parse(data.expires_at);
      $("[data-hold-seat]").textContent = data.seat;
      $("[data-hold-status]").hidden = false;
      $("[data-seat-message]").hidden = true;
      if (countdownTimer) clearInterval(countdownTimer);
      updateCountdown();
      countdownTimer = setInterval(updateCountdown, 1000);
      await fetchSeats();
      updateTicket();
    } catch (error) {
      seatInput.value = "";
      setSeatMessage(error.message, true);
      await fetchSeats();
    }
  }

  function validateBeforeReview() {
    const errors = [];
    if (!currentRate()) errors.push("Choose an access rate.");
    if (!dateInput.value) errors.push("Choose an available date.");
    if (!startInput.value) errors.push("Choose an available start time.");
    if (Number(partyInput.value) < 1 || Number(partyInput.value) > 5) errors.push("Guest count must be between one and five.");
    else if (currentRate() !== "barkada_3_hour" && Number(partyInput.value) !== 1) errors.push("This rate is for one guest. Choose Barkada Bundle for a group.");
    const card = rateCard();
    if (card?.dataset.seatRequired === "true" && !seatInput.value) errors.push("Choose and hold a seat on the floor plan.");
    if (seatInput.value && !holdInput.value) errors.push("Your seat hold expired. Select the seat again.");
    const node = $("[data-seat-message]");
    if (errors.length) {
      if (node) { node.textContent = errors[0]; node.hidden = false; node.classList.add("is-error"); }
      const target = !currentRate() ? $("[data-pass-option]") : !dateInput.value ? $("[data-calendar]") : !startInput.value ? $("[data-time-slots]") : $("[data-floor-plan]");
      target?.scrollIntoView({ behavior: "smooth", block: "center" });
      return false;
    }
    return true;
  }

  function fillReview() {
    ["plan", "date", "time", "seat", "party", "total"].forEach((name) => {
      const source = $(`[data-ticket-value='${name}']`);
      const target = $(`[data-review-value='${name}']`);
      if (source && target) target.textContent = source.textContent;
    });
  }

  app.addEventListener("change", async (event) => {
    if (event.target.matches("input[name='pass_type']")) {
      await releaseHold();
      startInput.value = "";
      endInput.value = "";
      seatInput.value = "";
      updateTicket();
      saveDraft();
      await loadMonth();
      if (dateInput.value) await loadSlots();
    } else if (event.target === partyInput) {
      const n = Number(partyInput.value);
      if (n < 1 || n > 5) {
        partyInput.setCustomValidity("Enter a guest count from one to five.");
      } else if (currentRate() !== "barkada_3_hour" && n !== 1) {
        partyInput.setCustomValidity("This rate is for one guest. Choose Barkada Bundle for a group.");
      } else partyInput.setCustomValidity("");
      await releaseHold();
      seatInput.value = "";
      updateTicket();
      saveDraft();
      await loadMonth();
      if (dateInput.value) await loadSlots();
    } else if (event.target.matches("[data-seat-fallback]") && seatInput.value) {
      const button = $(`.floor-seat[data-seat-id='${CSS.escape(seatInput.value)}']`);
      if (button) await selectSeat(button);
    }
  });
  app.addEventListener("input", (event) => {
    if (event.target === partyInput) updateTicket();
  });

  $$("[data-month-shift]").forEach((button) => button.addEventListener("click", () => {
    viewMonth = new Date(viewMonth.getFullYear(), viewMonth.getMonth() + Number(button.dataset.monthShift), 1);
    loadMonth();
  }));
  $$(".floor-seat").forEach((button) => button.addEventListener("click", () => selectSeat(button)));
  $("[data-open-review]").addEventListener("click", () => {
    if (!validateBeforeReview()) return;
    updateTicket();
    fillReview();
    dialog.showModal();
  });
  $("[data-close-review]").addEventListener("click", () => dialog.close());
  $("[data-release-hold]").addEventListener("click", async () => {
    await releaseHold(true);
    seatInput.value = "";
    setTicket("seat", "Choose from floor plan");
    await fetchSeats();
  });
  $("[data-confirm-submit]").addEventListener("click", (event) => {
    if (!validateBeforeReview()) {
      event.preventDefault();
      dialog.close();
    } else {
      try { sessionStorage.removeItem(draftKey); } catch (_) { /* ignore */ }
      event.currentTarget.disabled = true;
      event.currentTarget.textContent = "Sending request…";
    }
  });
  form.addEventListener("submit", (event) => {
    if (!validateBeforeReview()) event.preventDefault();
  });

  restoreDraft();
  if (dateInput.value) {
    const [year, month] = dateInput.value.split("-").map(Number);
    viewMonth = new Date(year, month - 1, 1);
  }
  updateTicket();
  loadMonth().then(() => {
    if (dateInput.value) loadSlots().then(() => {
      if (seatInput.value && !holdInput.value) {
        const existingSeat = $(`.floor-seat[data-seat-id='${CSS.escape(seatInput.value)}']`);
        if (existingSeat && !existingSeat.disabled) selectSeat(existingSeat);
      }
    });
  });
})();
