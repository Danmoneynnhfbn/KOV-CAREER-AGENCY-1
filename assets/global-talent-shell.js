(() => {
  const header = document.querySelector('.kov-global-talent-header');
  if (!header) return;

  const nav = header.querySelector('#kov-global-talent-nav');
  const menuToggle = header.querySelector('[data-global-mobile-toggle]');
  const menuButtons = [...header.querySelectorAll('[data-global-nav-toggle]')];

  const closePanels = (exceptId = null) => {
    menuButtons.forEach((button) => {
      const panelId = button.getAttribute('aria-controls');
      const panel = panelId ? document.getElementById(panelId) : null;
      const keepOpen = panelId === exceptId;
      if (!keepOpen) {
        panel?.classList.remove('is-open');
        button.setAttribute('aria-expanded', 'false');
      }
    });
  };

  const setMobileOpen = (open) => {
    nav?.classList.toggle('is-open', open);
    menuToggle?.setAttribute('aria-expanded', String(open));
    menuToggle?.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
    if (!open) closePanels();
  };

  menuToggle?.addEventListener('click', () => {
    setMobileOpen(!nav?.classList.contains('is-open'));
  });

  menuButtons.forEach((button) => {
    button.addEventListener('click', () => {
      const panelId = button.getAttribute('aria-controls');
      const panel = panelId ? document.getElementById(panelId) : null;
      const shouldOpen = !panel?.classList.contains('is-open');
      closePanels(shouldOpen ? panelId : null);
      panel?.classList.toggle('is-open', shouldOpen);
      button.setAttribute('aria-expanded', String(shouldOpen));
    });
  });

  nav?.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => setMobileOpen(false));
  });

  document.addEventListener('click', (event) => {
    if (!header.contains(event.target)) {
      closePanels();
      if (nav?.classList.contains('is-open')) setMobileOpen(false);
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;

    const activeDropdown = menuButtons.find(
      (button) => button.getAttribute('aria-expanded') === 'true'
    );
    const mobileNavOpen = nav?.classList.contains('is-open');

    if (!activeDropdown && !mobileNavOpen) return;

    closePanels();
    setMobileOpen(false);

    if (mobileNavOpen) {
      menuToggle?.focus();
    } else {
      activeDropdown?.focus();
    }
  });
})();
