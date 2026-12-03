(() => {
  const form = document.querySelector("[data-booking-form]");
  if (!form) return;

  const ticket = form.querySelector(".ticket-card");
  const ticketValue = (name) => ticket.querySelector(`[data-ticket-value="${name}"]`);
  const setValue = (name, value) => {
    const element = ticketValue(name);
    if (element && value) element.textContent = value;
  };
  const selectedRadio = (name) => form.querySelector(`input[type="radio"][name="${name}"]:checked`);
  const selectedText = (name) => {
    const field = form.querySelector(`[name="${name}"]`);
    if (!field || field.tagName !== "SELECT") return "";
    const option = field.selectedOptions[0];
    return field.value && option ? option.textContent.trim() : "";
  };
  const currency = (amount) => `₱${Number(amount).toFixed(2)}`;

  function updateTicket() {
    form.querySelectorAll("[data-choice-card]").forEach((card) => {
      const input = card.querySelector('input[type="radio"]');
      card.classList.toggle("is-selected", Boolean(input && input.checked));
    });

    const customerName = selectedText("customer");
    if (customerName) setValue("guest", customerName);
    else if (form.querySelector('[name="customer"]')) setValue("guest", "Select a customer");

    const pass = selectedRadio("pass_type");
    const passCard = pass && pass.closest("[data-pass-option]");
    if (passCard) {
      setValue("plan", passCard.dataset.optionTitle);
      const amount = Number(passCard.dataset.price || 0);
      setValue("amount", currency(amount));
      setValue("total", currency(amount));
    }

    const dateField = form.querySelector('[name="visit_date"]');
    if (dateField && dateField.value) {
      const [year, month, day] = dateField.value.split("-").map(Number);
      const date = new Date(year, month - 1, day);
      setValue("date", new Intl.DateTimeFormat(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
      }).format(date));
    } else {
      setValue("date", "Choose a date");
    }

    const partyField = form.querySelector('[name="party_size"]');
    if (partyField && partyField.value) {
      const count = Number(partyField.value);
      setValue("party", `${count} ${count === 1 ? "guest" : "guests"}`);
    }

    const preference = selectedRadio("seating_preference");
    const preferenceLabel = preference && preference.closest("[data-choice-card]")?.querySelector("[data-preference-label]");
    if (preferenceLabel) setValue("preference", preferenceLabel.textContent.trim());

    const seat = form.querySelector('[name="seat"]');
    if (seat) setValue("seat", selectedText("seat") || "To be assigned");

    const status = selectedText("status");
    if (status) setValue("status", status);

    const payment = selectedText("payment_status");
    if (payment) setValue("payment", payment);
  }

  form.addEventListener("input", updateTicket);
  form.addEventListener("change", updateTicket);
  updateTicket();
})();
