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

  // A discreet route for visitors who belong to KOV's candidate-side practice.
  const footer = document.querySelector('.kov-uniform-footer');
  const footerContent = footer?.querySelector('.kov-uniform-footer-content') || footer;
  if (footerContent && !footerContent.querySelector('[data-global-talent-candidate-switch]')) {
    const switchLine = document.createElement('p');
    switchLine.className = 'kov-global-talent-candidate-switch';
    switchLine.dataset.globalTalentCandidateSwitch = '';

    const candidateLink = document.createElement('a');
    candidateLink.href = 'https://www.kovcareeragency.org/candidate-services';
    candidateLink.textContent = 'Candidate Services';
    candidateLink.setAttribute('aria-label', 'Visit KOV Candidate Services');

    switchLine.append('Looking for support with your own career? Visit ', candidateLink, '.');

    const footerBottom = footerContent.querySelector('.kov-uniform-footer-bottom');
    if (footerBottom) footerBottom.insertAdjacentElement('afterend', switchLine);
    else footerContent.append(switchLine);
  }

})();
