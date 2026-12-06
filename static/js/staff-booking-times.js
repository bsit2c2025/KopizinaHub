(() => {
  const form = document.querySelector("[data-staff-time-picker]");
  if (!form) return;

  const $ = (selector) => form.querySelector(selector);
  const customer = form.elements.customer;
  const date = form.elements.visit_date;
  const rate = form.elements.pass_type;
  const start = form.elements.start_time;
  const end = form.elements.end_time;
  const party = form.elements.party_size;
  const list = $("[data-staff-time-slots]");
  let availableSlots = [];
  let requestId = 0;

  const prettyTime = (value) => {
    if (!value) return "Choose a time";
    const [hour, minute] = value.split(":").map(Number);
    const time = new Date();
    time.setHours(hour, minute, 0, 0);
    return new Intl.DateTimeFormat("en-PH", { hour: "numeric", minute: "2-digit" }).format(time);
  };

  function showMessage(message, error = false) {
    const paragraph = document.createElement("p");
    paragraph.className = error ? "form-error" : "muted";
    paragraph.textContent = message;
    list.replaceChildren(paragraph);
  }

  function updateSummary() {
    const selected = availableSlots.find((slot) => slot.start === start.value);
    $("[data-staff-selected-time]").textContent = start.value && end.value
      ? `${prettyTime(start.value)}–${prettyTime(end.value)}`
      : "Choose a time";
    $("[data-staff-selected-count]").textContent = selected
      ? `${selected.available_count} seat${selected.available_count === 1 ? "" : "s"}`
      : "—";
    form.querySelectorAll(".staff-time-slot").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.start === start.value));
    });
  }

  function renderSlots() {
    list.replaceChildren();
    if (!availableSlots.length) {
      showMessage("No start times are available. Choose another date or rate.");
      updateSummary();
      return;
    }

    const groups = [
      { key: "morning", label: "Morning", from: 0, until: 12 },
      { key: "afternoon", label: "Afternoon", from: 12, until: 17 },
      { key: "evening", label: "Evening", from: 17, until: 24 },
    ];
    groups.forEach((group) => {
      const slots = availableSlots.filter((slot) => {
        const hour = Number(slot.start.split(":")[0]);
        return hour >= group.from && hour < group.until;
      });
      if (!slots.length) return;

      const section = document.createElement("section");
      section.className = "staff-time-period";
      section.dataset.period = group.key;
      const heading = document.createElement("div");
      heading.className = "staff-time-period__heading";
      const title = document.createElement("h3");
      title.textContent = group.label;
      const range = document.createElement("span");
      range.textContent = `Starts ${prettyTime(slots[0].start)}–${prettyTime(slots[slots.length - 1].start)}`;
      heading.append(title, range);

      const grid = document.createElement("div");
      grid.className = "staff-time-slot-grid";
      slots.forEach((slot) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "staff-time-slot";
        button.dataset.start = slot.start;
        button.setAttribute("aria-pressed", String(slot.start === start.value));
        button.classList.toggle("is-selected", slot.start === start.value);
        button.disabled = slot.available_count === 0 && rate.value !== "all_day_flexible";
        const label = document.createElement("strong");
        label.textContent = prettyTime(slot.start);
        const availability = document.createElement("small");
        availability.textContent = `${slot.available_count} ${slot.available_count === 1 ? "seat" : "seats"} open`;
        button.append(label, availability);
        button.addEventListener("click", () => {
          start.value = slot.start;
          end.value = slot.end;
          updateSummary();
        });
        grid.append(button);
      });
      section.append(heading, grid);
      list.append(section);
    });
    updateSummary();
  }

  async function loadSlots() {
    const currentRequest = ++requestId;
    availableSlots = [];
    if (!customer?.value || !date?.value || !rate?.value) {
      showMessage("Choose a customer, rate, and date to load available start times.");
      updateSummary();
      return;
    }

    showMessage("Loading available start times…");
    $("[data-staff-time-date]").textContent = new Intl.DateTimeFormat("en-PH", {
      weekday: "short", month: "short", day: "numeric", year: "numeric",
    }).format(new Date(`${date.value}T00:00:00`));
    try {
      const params = new URLSearchParams({
        customer_id: customer.value,
        pass_type: rate.value,
        party_size: party.value || "1",
        date: date.value,
      });
      const response = await fetch(`${form.dataset.availabilityUrl}?${params}`, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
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
      if (currentRequest !== requestId) return;
      if (!response.ok) throw new Error(data.error || "Could not load start times.");
      availableSlots = data.slots || [];
      renderSlots();
      const selected = availableSlots.find((slot) => slot.start === start.value);
      if (selected) end.value = selected.end;
      else if (start.value) {
        start.value = "";
        end.value = "";
      }
      updateSummary();
    } catch (error) {
      if (currentRequest !== requestId) return;
      showMessage(error.message || "Could not load start times. Please try again.", true);
      updateSummary();
    }
  }

  customer?.addEventListener("change", () => {
    start.value = "";
    end.value = "";
    loadSlots();
  });
  date?.addEventListener("change", () => {
    start.value = "";
    end.value = "";
    loadSlots();
  });
  rate?.addEventListener("change", () => {
    start.value = "";
    end.value = "";
    loadSlots();
  });
  party?.addEventListener("change", loadSlots);
  start?.addEventListener("change", () => {
    const selected = availableSlots.find((slot) => slot.start === start.value);
    end.value = selected?.end || "";
    updateSummary();
  });

  updateSummary();
  if (customer?.value && date?.value && rate?.value) loadSlots();
})();
