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

  document.querySelectorAll("[data-toast]").forEach((toast) => {
    const dismissButton = toast.querySelector("[data-toast-dismiss]");
    let timeoutId = null;
    let remainingTime = Number(toast.dataset.toastTimeout) || 0;
    let deadline = 0;

    const dismissToast = () => {
      if (toast.dataset.dismissed === "true") return;
      toast.dataset.dismissed = "true";
      toast.classList.add("is-dismissing");
      window.setTimeout(() => toast.remove(), 200);
    };
    const stopTimer = () => {
      if (timeoutId === null) return;
      window.clearTimeout(timeoutId);
      timeoutId = null;
      remainingTime = Math.max(0, deadline - Date.now());
    };
    const startTimer = () => {
      if (remainingTime <= 0 || timeoutId !== null) return;
      deadline = Date.now() + remainingTime;
      timeoutId = window.setTimeout(() => {
        timeoutId = null;
        remainingTime = 0;
        dismissToast();
      }, remainingTime);
    };
    const resumeTimerIfUnfocused = () => {
      if (!toast.matches(":hover") && !toast.contains(document.activeElement)) startTimer();
    };

    dismissButton?.addEventListener("click", () => {
      stopTimer();
      remainingTime = 0;
      dismissToast();
    });
    toast.addEventListener("pointerenter", stopTimer);
    toast.addEventListener("pointerleave", resumeTimerIfUnfocused);
    toast.addEventListener("focusin", stopTimer);
    toast.addEventListener("focusout", (event) => {
      if (!toast.contains(event.relatedTarget)) resumeTimerIfUnfocused();
    });
    startTimer();
  });

  document.querySelectorAll("[data-confirmation-dialog]").forEach((dialog) => {
    if (typeof dialog.showModal === "function") dialog.showModal();
    dialog.querySelectorAll("[data-confirmation-close]").forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });
  });

  const sectionNavLinks = [...document.querySelectorAll("#primary-navigation [data-section-nav]")];
  if (sectionNavLinks.length) {
    const updateSectionNav = () => {
      const currentPath = window.location.pathname;
      const activeLink = sectionNavLinks.find((link) => {
        const target = new URL(link.href, window.location.href);
        return target.pathname === currentPath && target.hash === window.location.hash && target.hash;
      }) || sectionNavLinks.find((link) => {
        const target = new URL(link.href, window.location.href);
        return target.pathname === currentPath && !window.location.hash && link.dataset.sectionNav === "passes";
      });

      sectionNavLinks.forEach((link) => {
        if (link === activeLink) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
    };

    updateSectionNav();
    window.addEventListener("hashchange", updateSectionNav);
  }

  const navToggle = document.querySelector("[data-nav-toggle]");
  const primaryNav = document.querySelector("#primary-navigation");
  if (navToggle && primaryNav) {
    const mobileNavQuery = window.matchMedia("(max-width: 760px)");
    const setNavOpen = (isOpen) => {
      primaryNav.classList.toggle("is-open", isOpen);
      navToggle.setAttribute("aria-expanded", String(isOpen));
      navToggle.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
    };
    const resetExpandedNav = (event) => {
      if (!event.matches) setNavOpen(false);
    };

    navToggle.hidden = false;
    root.dataset.navReady = "true";
    if (mobileNavQuery.addEventListener) {
      mobileNavQuery.addEventListener("change", resetExpandedNav);
    } else {
      mobileNavQuery.addListener(resetExpandedNav);
    }
    navToggle.addEventListener("click", () => {
      setNavOpen(navToggle.getAttribute("aria-expanded") !== "true");
    });
    primaryNav.addEventListener("click", (event) => {
      if (event.target.closest("a") && mobileNavQuery.matches && navToggle.getAttribute("aria-expanded") === "true") {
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
