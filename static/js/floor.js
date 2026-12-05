(() => {
  const page = document.querySelector("[data-floor-board]");
  const liveRegion = page?.querySelector("[data-floor-live]");
  const dateInput = page?.querySelector("input[name=date]");
  const refreshButton = page?.querySelector("[data-floor-refresh]");
  const refreshStatus = page?.querySelector("[data-floor-refresh-status]");
  if (!page || !liveRegion || !dateInput || !refreshButton || !refreshStatus) return;

  let refreshing = false;
  let countdownTimer;
  let refreshTimer;
  const updateTimers = () => {
    let endingSoonCount = 0;
    liveRegion.querySelectorAll("[data-visit-timer]").forEach((timer) => {
      const seconds = Math.ceil(Number(timer.dataset.endsAt) - Date.now() / 1000);
      const badge = timer.querySelector("[data-ending-badge]");
      if (seconds > 0 && seconds <= 1800) {
        endingSoonCount += 1;
        badge.hidden = false;
      } else {
        badge.hidden = true;
      }
      timer.querySelector("[data-countdown-text]").textContent = seconds > 0
        ? `${Math.floor(seconds / 60)}m ${String(seconds % 60).padStart(2, "0")}s remaining`
        : "Scheduled end time passed; confirm when the visit has finished.";
    });
    const count = liveRegion.querySelector("[data-ending-count]");
    if (count) count.textContent = String(endingSoonCount);
  };

  const openTicketFromQueue = (event) => {
    const link = event.target.closest("[data-floor-open-ticket]");
    if (!link) return;
    event.preventDefault();
    const card = liveRegion.querySelector(link.getAttribute("href"));
    if (!card) return;
    const details = card.querySelector("[data-floor-ticket-details]");
    if (details) details.open = true;
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.classList.add("is-focused");
    window.setTimeout(() => card.classList.remove("is-focused"), 1600);
    const focusTarget = card.querySelector("summary");
    if (focusTarget) focusTarget.focus({ preventScroll: true });
  };

  const scheduleRefresh = () => {
    window.clearTimeout(refreshTimer);
    if (!document.hidden) refreshTimer = window.setTimeout(refreshBoard, 60000);
  };

  const refreshBoard = async () => {
    if (refreshing) return;
    refreshing = true;
    refreshButton.disabled = true;
    liveRegion.setAttribute("aria-busy", "true");
    const active = document.activeElement;
    const focusKey = liveRegion.contains(active) ? active.dataset.floorFocusKey : "";
    const activeValue = active?.value;
    const scrollY = window.scrollY;
    refreshStatus.textContent = "Refreshing floor status…";
    try {
      const params = new URLSearchParams({ date: dateInput.value });
      const response = await fetch(`${page.dataset.refreshUrl}?${params}`, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      const contentType = response.headers.get("content-type") || "";
      if (!contentType.toLowerCase().includes("application/json")) {
        throw new Error(`The floor board returned an unexpected response (HTTP ${response.status}).`);
      }
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Refresh failed (HTTP ${response.status}).`);
      liveRegion.innerHTML = data.html;
      updateTimers();
      if (focusKey) {
        const replacement = [...liveRegion.querySelectorAll("[data-floor-focus-key]")]
          .find((element) => element.dataset.floorFocusKey === focusKey);
        if (replacement) {
          if (activeValue && replacement.tagName === "SELECT") replacement.value = activeValue;
          replacement.focus({ preventScroll: true });
        }
      }
      window.scrollTo({ top: scrollY });
      refreshStatus.textContent = `Updated at ${new Intl.DateTimeFormat("en-PH", {
        hour: "numeric", minute: "2-digit", second: "2-digit",
      }).format(new Date())}. Next automatic refresh in 60 seconds.`;
    } catch (error) {
      refreshStatus.textContent = error.message;
    } finally {
      refreshing = false;
      refreshButton.disabled = false;
      liveRegion.setAttribute("aria-busy", "false");
      scheduleRefresh();
    }
  };

  refreshButton.addEventListener("click", refreshBoard);
  liveRegion.addEventListener("click", openTicketFromQueue);
  document.addEventListener("visibilitychange", () => {
    window.clearInterval(countdownTimer);
    window.clearTimeout(refreshTimer);
    if (!document.hidden) {
      updateTimers();
      countdownTimer = window.setInterval(updateTimers, 1000);
      refreshBoard();
    }
  });
  countdownTimer = window.setInterval(updateTimers, 1000);
  scheduleRefresh();
  window.addEventListener("pagehide", () => {
    window.clearInterval(countdownTimer);
    window.clearTimeout(refreshTimer);
  }, { once: true });
  updateTimers();
})();
