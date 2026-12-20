(() => {
  "use strict";

  const form = document.getElementById("kov-candidate-intake");
  if (!(form instanceof HTMLFormElement)) return;

  const submitButton = form.querySelector('button[type="submit"]');
  const status = document.createElement("p");
  status.id = "candidate-form-status";
  status.className = "hidden text-center text-sm font-semibold";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  form.appendChild(status);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    status.classList.add("hidden");
    status.textContent = "";

    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    if (submitButton instanceof HTMLButtonElement) {
      submitButton.disabled = true;
      submitButton.setAttribute("aria-busy", "true");
      submitButton.textContent = "Sending inquiry…";
    }

    try {
      // FormData includes cv_file when selected. When no file is selected,
      // the inquiry is still submitted normally.
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" }
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(result.error || "Your inquiry could not be sent. Please try again.");
      }

      status.textContent = result.message || "Your career inquiry has been sent successfully.";
      status.className = "mt-4 border border-green-700 bg-green-50 p-4 text-center text-sm font-semibold text-green-900";
      form.reset();
    } catch (error) {
      status.textContent = error instanceof Error
        ? error.message
        : "A connection issue prevented sending. Please try again.";
      status.className = "mt-4 border border-red-700 bg-red-50 p-4 text-center text-sm font-semibold text-red-900";
    } finally {
      if (submitButton instanceof HTMLButtonElement) {
        submitButton.disabled = false;
        submitButton.removeAttribute("aria-busy");
        submitButton.innerHTML = 'Submit Career Inquiry <span aria-hidden="true">→</span>';
      }
      status.classList.remove("hidden");
      status.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });
})();