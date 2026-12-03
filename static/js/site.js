(() => {
  const root = document.documentElement;
  let savedTheme = null;
  try {
    savedTheme = localStorage.getItem("kopizina-theme");
  } catch {
    // Keep the default theme if browser storage is unavailable.
  }
  if (savedTheme === "dark" || savedTheme === "light") root.dataset.theme = savedTheme;

  const themeToggle = document.querySelector("[data-theme-toggle]");
  const updateThemeToggle = () => {
    if (!themeToggle) return;
    const nextTheme = root.dataset.theme === "dark" ? "light" : "dark";
    themeToggle.setAttribute("aria-label", `Switch to ${nextTheme} mode`);
    themeToggle.textContent = nextTheme === "dark" ? "☾" : "☀";
  };
  updateThemeToggle();

  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-theme-toggle]");
    if (!toggle) return;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try {
      localStorage.setItem("kopizina-theme", next);
    } catch {
      // The current page still changes theme without persistent storage.
    }
    updateThemeToggle();
  });

  const navToggle = document.querySelector("[data-nav-toggle]");
  const primaryNav = document.querySelector("#primary-navigation");
  if (navToggle && primaryNav) {
    const setNavOpen = (isOpen) => {
      primaryNav.classList.toggle("is-open", isOpen);
      navToggle.setAttribute("aria-expanded", String(isOpen));
      navToggle.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
    };

    navToggle.hidden = false;
    root.dataset.navReady = "true";
    navToggle.addEventListener("click", () => {
      setNavOpen(navToggle.getAttribute("aria-expanded") !== "true");
    });
    primaryNav.addEventListener("click", (event) => {
      if (event.target.closest("a")) {
        setNavOpen(false);
        navToggle.focus();
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && navToggle.getAttribute("aria-expanded") === "true") {
        setNavOpen(false);
        navToggle.focus();
      }
    });
  }
})();
