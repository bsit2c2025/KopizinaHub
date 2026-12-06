(() => {
  const app = document.querySelector("[data-booking-app]");
  const form = document.querySelector("[data-booking-form]");
  if (!app || !form) return;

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
  const customerInput = byName("customer");
  const staffMode = app.dataset.staffMode === "true";
  const dialog = $("[data-review-dialog]");
  const stages = $$("[data-booking-stage]");
  const stageAnnouncement = $("[data-stage-announcement]");
  const stageError = $("[data-booking-error]");
  let activeStage = 0;
  let viewMonth = new Date();
  let holdDeadline = 0;
  let countdownTimer = null;
  let requestSequence = 0;
  let selectionVersion = 0;
  let customerContextSequence = 0;
  let holdRequestInProgress = false;
  let draftKey = `kopizina-booking-${app.dataset.draftKey || "member"}`;

  const dateString = (date) => {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  };
  const currentRate = () => $("input[name='pass_type']:checked")?.value || "";
  const excludeReservationId = () => (
    app.dataset.excludeId
    && (!staffMode || customerInput.value === app.dataset.excludeCustomerId)
      ? app.dataset.excludeId : ""
  );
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
    if (excludeReservationId()) params.set("exclude_reservation_id", excludeReservationId());
    if (staffMode && customerInput.value) params.set("customer_id", customerInput.value);
    return params;
  };
  const stageIndex = (name) => stages.findIndex((stage) => stage.dataset.bookingStage === name);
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
    const selectedTime = $("[data-selected-time]");
    const selectedSeatCount = $("[data-selected-seat-count]");
    if (selectedTime) {
      selectedTime.textContent = startInput.value
        ? `${prettyTime(startInput.value)}–${prettyTime(endInput.value)}`
        : "Choose a time";
    }
    if (selectedSeatCount) {
      const selectedSlot = $$(".time-slot").find((item) => item.dataset.start === startInput.value);
      const count = selectedSlot?.dataset.availableCount;
      selectedSeatCount.textContent = count && Number(count) > 0
        ? `${count} seat${Number(count) === 1 ? "" : "s"} available`
        : "—";
    }
    setTicket("guest", app.dataset.customerName || "Select a customer");
    if (staffMode) {
      $("[data-booking-guest-name]").textContent = app.dataset.customerName || "Select a customer";
      $("[data-booking-guest-email]").textContent = app.dataset.customerEmail || "Reservation will be created for this customer.";
    }
    const statusInput = byName("status");
    if (statusInput?.selectedOptions?.[0]) setTicket("status", statusInput.selectedOptions[0].textContent);
    const paymentInput = byName("payment_status");
    if (paymentInput?.selectedOptions?.[0]) setTicket("payment", paymentInput.selectedOptions[0].textContent);
    const selectedSeat = seatInput.selectedOptions?.[0];
    const seat = selectedSeat?.value ? selectedSeat.textContent.trim() : "No seat requested";
    setTicket("seat", seat);
    const selectedSeatButton = seatInput.value
      ? $(`.floor-seat[data-seat-id='${CSS.escape(seatInput.value)}']`)
      : null;
    $("[data-selected-seat-label]").textContent = selectedSeatButton
      ? `${selectedSeatButton.dataset.seatCode} selected`
      : "No seat selected";
    setTicket("party", `${partyInput.value || 1} ${(Number(partyInput.value || 1) === 1) ? "guest" : "guests"}`);
    const dateLabel = $("[data-selected-date-label]");
    if (dateLabel) dateLabel.textContent = dateInput.value ? prettyDate(dateInput.value) : "Select a date first";

    const isFlexible = currentRate() === "all_day_flexible";
    $("[data-seat-policy]").textContent = isFlexible
      ? "Flexible All-Day does not guarantee a seat. You may request one; staff will confirm availability."
      : "Seat requests stay pending until a floor manager confirms them. A selection is temporarily held for five minutes.";
    $("[data-seat-required-hint]").textContent = card?.dataset.seatRequired === "true"
      ? "A seat is required for this rate. Select an open seat to hold it for five minutes."
      : "This rate does not require a seat. You may request an open seat, or continue without one.";
    $("[data-party-help]").textContent = currentRate() === "barkada_3_hour"
      ? "Barkada Bundle covers up to five guests and requires a group table."
      : "This rate is for one guest. Choose Barkada Bundle for a group.";
    updateProgress();
  }

  function updateProgress() {
    $$(".booking-progress__step").forEach((step, index) => {
      step.classList.toggle("is-current", index === activeStage);
      step.classList.toggle("is-done", index < activeStage);
      step.disabled = index >= activeStage;
      if (index === activeStage) step.setAttribute("aria-current", "step");
      else step.removeAttribute("aria-current");
    });
  }

  function scrollToProgress() {
    const progress = $(".booking-progress");
    const headerHeight = document.querySelector(".site-header")?.getBoundingClientRect().height || 0;
    const top = window.scrollY + progress.getBoundingClientRect().top - headerHeight - 12;
    const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    window.scrollTo({ top, behavior });
  }

  function showStage(index, focus = true) {
    activeStage = Math.max(0, Math.min(index, stages.length - 1));
    stages.forEach((stage, stageIndex) => {
      stage.hidden = stageIndex !== activeStage;
    });
    const heading = $("h2", stages[activeStage]);
    stageAnnouncement.textContent = `Step ${activeStage + 1} of ${stages.length}: ${heading.textContent.trim()}`;
    stageError.hidden = true;
    updateProgress();
    if (focus) {
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
      scrollToProgress();
    }
  }

  function showStageError(message, index = activeStage) {
    showStage(index, false);
    stageError.textContent = message;
    stageError.hidden = false;
    stageError.focus?.({ preventScroll: true });
    scrollToProgress();
  }

  function advanceStage() {
    const current = stages[activeStage].dataset.bookingStage;
    if (current === "customer" && !customerInput.value) {
      showStageError("Choose an active customer before continuing.");
      customerInput.focus();
      return;
    }
    if (current === "rate" && !currentRate()) {
      showStageError("Choose an access rate before continuing.");
      return;
    }
    if (current === "visit") {
      if (!dateInput.value || !startInput.value) {
        showStageError("Choose an available visit date and start time.", activeStage);
        return;
      }
      const guests = Number(partyInput.value);
      if (guests < 1 || guests > 5 || (currentRate() !== "barkada_3_hour" && guests !== 1)) {
        showStageError("Choose a guest count allowed for this rate.", activeStage);
        partyInput.focus();
        return;
      }
    }
    if (current === "seat") {
      const seatRequired = rateCard()?.dataset.seatRequired === "true";
      if (seatRequired && !seatInput.value) {
        showStageError("Choose and hold an available seat before continuing.", activeStage);
        return;
      }
      if (seatInput.value && !holdInput.value) {
        showStageError("Your seat hold has expired. Select an open seat again.", activeStage);
        return;
      }
    }
    showStage(activeStage + 1);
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

  async function releaseServerHold(customerId = app.dataset.customerId) {
    try {
      const headers = { "X-CSRFToken": csrfToken() };
      const options = { method: "POST", headers, credentials: "same-origin" };
      if (staffMode) {
        headers["Content-Type"] = "application/json";
        options.body = JSON.stringify({ customer_id: customerId });
      }
      await fetch(app.dataset.releaseUrl, options);
    } catch (_) { /* server expiry remains the safety net */ }
  }

  async function releaseHold(announce = false) {
    const hadHold = Boolean(holdInput.value);
    clearHoldUI();
    if (hadHold) await releaseServerHold();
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
      updateTicket();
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
        selectionVersion += 1;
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
    if (!currentRate() || (staffMode && !customerInput.value)) {
      $("[data-calendar-status]").textContent = staffMode && !customerInput.value
        ? "Choose a customer before loading availability."
        : "Choose a rate to load availability.";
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
      updateTicket();
      return;
    }
    const flexible = currentRate() === "all_day_flexible";
    const groups = [
      { key: "morning", label: "Morning", beforeHour: 12 },
      { key: "afternoon", label: "Afternoon", beforeHour: 17 },
      { key: "evening", label: "Evening", beforeHour: 24 },
    ];
    groups.forEach((group, groupIndex) => {
      const previousHour = groupIndex === 0 ? 0 : groups[groupIndex - 1].beforeHour;
      const groupedSlots = slots.filter((slot) => {
        const hour = Number(slot.start.split(":")[0]);
        return hour >= previousHour && hour < group.beforeHour;
      });
      if (!groupedSlots.length) return;
      const section = document.createElement("section");
      section.className = "time-period";
      section.dataset.period = group.key;
      const startRange = groupedSlots[0];
      const endRange = groupedSlots[groupedSlots.length - 1];
      const heading = document.createElement("header");
      heading.className = "time-period__heading";
      heading.innerHTML = `<h4>${group.label}</h4><span>${prettyTime(startRange.start)}–${prettyTime(endRange.start)}</span>`;
      const grid = document.createElement("div");
      grid.className = "time-slot-grid";
      groupedSlots.forEach((slot) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "time-slot";
        button.dataset.start = slot.start;
        button.dataset.end = slot.end;
        button.dataset.availableCount = String(slot.available_count);
        button.disabled = slot.available_count === 0 && !flexible;
        button.classList.toggle("is-selected", startInput.value === slot.start);
        button.innerHTML = `<strong>${prettyTime(slot.start)}</strong><small>${slot.available_count} ${slot.available_count === 1 ? "seat" : "seats"} open</small>`;
        button.addEventListener("click", async () => {
          selectionVersion += 1;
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
        grid.append(button);
      });
      section.append(heading, grid);
      area.append(section);
    });
    updateTicket();
  }

  async function loadSlots() {
    if (!dateInput.value || !currentRate() || (staffMode && !customerInput.value)) return;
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
        } else {
          startInput.value = "";
          endInput.value = "";
        }
        updateTicket();
        if (selected) await fetchSeats();
      }
    } catch (error) {
      startTimesView([]);
      $("[data-calendar-status]").textContent = error.message;
    }
  }

  async function fetchSeats() {
    const selected = currentRate();
    if (!selected || !dateInput.value || !startInput.value || (staffMode && !customerInput.value)) {
      $$(".floor-seat").forEach((button) => {
        button.disabled = true;
        button.dataset.state = "loading";
        button.querySelector("[data-seat-status]").textContent = "Choose a time";
      });
      $("[data-seat-availability]").textContent = "Choose a date and start time to check seat availability.";
      $$(".floor-zone").forEach((zone) => {
        zone.querySelector("[data-zone-availability]").textContent = "Choose a time";
      });
      return;
    }
    $("[data-seat-availability]").textContent = "Checking seat availability…";
    $$(".floor-seat").forEach((button) => {
      button.disabled = true;
      button.dataset.state = "loading";
      button.querySelector("[data-seat-status]").textContent = "Checking";
    });
    try {
      const params = queryParams({ date: dateInput.value, start_time: startInput.value });
      const data = await fetchJson(`${app.dataset.availabilityUrl}?${params}`, { credentials: "same-origin" });
      const statusMap = new Map(data.seats.map((seat) => [String(seat.id), seat]));
      let openCount = 0;
      let heldForYouCount = 0;
      let heldCount = 0;
      let unavailableCount = 0;
      $$(".floor-seat").forEach((button) => {
        const seat = statusMap.get(button.dataset.seatId);
        const status = button.querySelector("[data-seat-status]");
        if (!seat) {
          button.disabled = true;
          button.dataset.state = "unavailable";
          status.textContent = "Unavailable";
          return;
        }
        button.dataset.state = seat.state;
        const canSelect = ["open", "yours"].includes(seat.state);
        button.disabled = !canSelect;
        button.classList.toggle("is-selected", seatInput.value === button.dataset.seatId);
        status.textContent = seat.state === "open" ? "Available" : seat.state === "yours" ? "Held for you" : seat.state === "held" ? "Held" : seat.state === "occupied" ? "Reserved" : "Unavailable";
        button.setAttribute("aria-label", `${seat.code}, ${status.textContent}, capacity ${seat.capacity} ${seat.capacity === 1 ? "guest" : "guests"}`);
        button.setAttribute("aria-pressed", String(seatInput.value === button.dataset.seatId));
        if (seat.state === "open") openCount += 1;
        else if (seat.state === "yours") heldForYouCount += 1;
        else if (seat.state === "held" || seat.state === "occupied") heldCount += 1;
        else unavailableCount += 1;
      });
      const summaryParts = [];
      if (openCount) summaryParts.push(`${openCount} available`);
      if (heldForYouCount) summaryParts.push(`${heldForYouCount} held for you`);
      if (heldCount) summaryParts.push(`${heldCount} held or reserved`);
      if (unavailableCount) summaryParts.push(`${unavailableCount} unavailable for this visit`);
      const summary = $("[data-seat-availability]");
      if (openCount) {
        summary.textContent = `${summaryParts.join(" · ")} for this visit.`;
      } else {
        summary.textContent = summaryParts.length
          ? `No open seats. ${summaryParts.join(" · ")}. Try another time or reduce the guest count.`
          : "No seats are available for this visit. Try another date or time.";
      }
      $$(".floor-zone").forEach((zone) => {
        const zoneSeats = data.seats.filter((seat) => seat.zone === zone.dataset.zone);
        const zoneOpen = zoneSeats.filter((seat) => seat.state === "open").length;
        const zoneHeldForYou = zoneSeats.filter((seat) => seat.state === "yours").length;
        zone.querySelector("[data-zone-availability]").textContent = zoneHeldForYou
          ? `${zoneOpen} available · ${zoneHeldForYou} held for you`
          : `${zoneOpen} available`;
      });
    } catch (error) {
      $$(".floor-seat").forEach((button) => {
        button.disabled = true;
        button.dataset.state = "unavailable";
        button.querySelector("[data-seat-status]").textContent = "Unavailable";
      });
      $("[data-seat-availability]").textContent = "Could not load seat availability. Please retry.";
      $$(".floor-zone").forEach((zone) => {
        zone.querySelector("[data-zone-availability]").textContent = "Unavailable";
      });
      setSeatMessage(error.message, true);
    }
  }

  async function selectSeat(button) {
    if (holdRequestInProgress) return;
    if (!dateInput.value || !startInput.value) {
      setSeatMessage("Choose a visit date and time first.", true);
      return;
    }
    if (holdInput.value && seatInput.value === button.dataset.seatId) return;
    const version = selectionVersion;
    const customerId = staffMode ? customerInput.value : "";
    const payload = {
      pass_type: currentRate(), date: dateInput.value, start_time: startInput.value,
      seat_id: button.dataset.seatId, party_size: Number(partyInput.value || 1),
    };
    if (excludeReservationId()) payload.exclude_reservation_id = excludeReservationId();
    if (staffMode) payload.customer_id = customerId;
    holdRequestInProgress = true;
    button.disabled = true;
    try {
      const data = await fetchJson(app.dataset.holdUrl, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
        body: JSON.stringify(payload),
      });
      if (version !== selectionVersion) {
        await releaseServerHold(customerId);
        await fetchSeats();
        return;
      }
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
      if (version !== selectionVersion) return;
      seatInput.value = "";
      setSeatMessage(error.message, true);
      await fetchSeats();
      updateTicket();
    } finally {
      holdRequestInProgress = false;
    }
  }

  function validateBeforeReview() {
    if (staffMode && !customerInput.value) {
      showStageError("Choose an active customer.", stageIndex("customer"));
      return false;
    }
    if (!currentRate()) {
      showStageError("Choose an access rate.", stageIndex("rate"));
      return false;
    }
    if (!dateInput.value || !startInput.value) {
      showStageError("Choose an available date and start time.", stageIndex("visit"));
      return false;
    }
    const guests = Number(partyInput.value);
    if (guests < 1 || guests > 5 || (currentRate() !== "barkada_3_hour" && guests !== 1)) {
      showStageError("Choose a guest count allowed for this rate.", stageIndex("visit"));
      partyInput.focus();
      return false;
    }
    const card = rateCard();
    if (card?.dataset.seatRequired === "true" && !seatInput.value) {
      showStageError("Choose and hold a seat before continuing.", stageIndex("seat"));
      return false;
    }
    if (seatInput.value && !holdInput.value) {
      showStageError("Your seat hold expired. Select the seat again.", stageIndex("seat"));
      return false;
    }
    stageError.hidden = true;
    return true;
  }

  function fillReview() {
    ["guest", "plan", "date", "time", "seat", "party", "status", "payment", "total"].forEach((name) => {
      const source = $(`[data-ticket-value='${name}']`);
      const target = $(`[data-review-value='${name}']`);
      if (source && target) target.textContent = source.textContent;
    });
  }

  app.addEventListener("change", async (event) => {
    if (event.target.matches("input[name='pass_type']")) {
      selectionVersion += 1;
      await releaseHold();
      startInput.value = "";
      endInput.value = "";
      seatInput.value = "";
      updateTicket();
      saveDraft();
      await loadMonth();
    } else if (staffMode && ["status", "payment_status"].includes(event.target.name)) {
      updateTicket();
      if (dateInput.value) await loadSlots();
    } else if (event.target === partyInput) {
      selectionVersion += 1;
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
    } else if (staffMode && event.target === customerInput) {
      selectionVersion += 1;
      const customerId = customerInput.value;
      const sequence = ++customerContextSequence;
      await releaseHold();
      if (sequence !== customerContextSequence) return;
      dateInput.value = "";
      startInput.value = "";
      endInput.value = "";
      seatInput.value = "";
      holdInput.value = "";
      app.dataset.customerId = customerId;
      app.dataset.customerName = "";
      app.dataset.customerEmail = "";
      app.dataset.literatiActive = "false";
      draftKey = `kopizina-booking-${app.dataset.bookingActor}-${customerId || "none"}`;
      if (customerId) {
        try {
          const params = new URLSearchParams({ customer_id: customerId });
          const data = await fetchJson(`${app.dataset.customerContextUrl}?${params}`, { credentials: "same-origin" });
          if (sequence !== customerContextSequence) return;
          app.dataset.customerName = data.name;
          app.dataset.customerEmail = data.email;
          app.dataset.literatiActive = String(data.literati_active);
        } catch (error) {
          if (sequence !== customerContextSequence) return;
          showStageError(error.message, stageIndex("customer"));
          return;
        }
      }
      updateTicket();
      saveDraft();
      await loadMonth();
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
  $$("[data-stage-next]").forEach((button) => button.addEventListener("click", advanceStage));
  $$("[data-stage-back]").forEach((button) => button.addEventListener("click", () => showStage(activeStage - 1)));
  $$("[data-stage-jump]").forEach((button) => button.addEventListener("click", () => {
    const target = stageIndex(button.dataset.stageJump);
    if (target >= 0 && target < activeStage) showStage(target);
  }));
  $("[data-open-review]").addEventListener("click", (event) => {
    event.preventDefault();
    if (!validateBeforeReview()) return;
    updateTicket();
    fillReview();
    dialog.showModal();
  });
  $("[data-close-review]").addEventListener("click", () => dialog.close());
  $("[data-release-hold]").addEventListener("click", async () => {
    selectionVersion += 1;
    await releaseHold(true);
    seatInput.value = "";
    updateTicket();
    await fetchSeats();
  });
  $("[data-confirm-submit]").addEventListener("click", (event) => {
    if (!validateBeforeReview()) {
      event.preventDefault();
      dialog.close();
    } else {
      try { sessionStorage.removeItem(draftKey); } catch (_) { /* ignore */ }
      const button = event.currentTarget;
      window.setTimeout(() => {
        button.disabled = true;
        button.textContent = "Sending request…";
      }, 0);
    }
  });
  form.addEventListener("submit", (event) => {
    if (!validateBeforeReview()) event.preventDefault();
  });

  restoreDraft();
  const invalidStage = stages.findIndex((stage) => stage.querySelector(".form-error"));
  showStage(invalidStage >= 0 ? invalidStage : 0, false);
  if (dateInput.value) {
    const [year, month] = dateInput.value.split("-").map(Number);
    viewMonth = new Date(year, month - 1, 1);
  }
  updateTicket();
  document.documentElement.classList.add("has-booking-js");
  loadMonth().then(() => {
    if (dateInput.value) loadSlots().then(() => {
      if (seatInput.value && !holdInput.value) {
        const existingSeat = $(`.floor-seat[data-seat-id='${CSS.escape(seatInput.value)}']`);
        if (existingSeat && !existingSeat.disabled) selectSeat(existingSeat);
      }
    });
  });
})();
