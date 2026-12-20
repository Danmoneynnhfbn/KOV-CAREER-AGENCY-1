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

  const responseMessage = (body) => {
    const raw = String(body || "").trim();
    if (!raw) return "";

    try {
      const parsed = JSON.parse(raw);
      const message = parsed && (parsed.error || parsed.detail || parsed.message);
      if (typeof message === "string" && message.trim()) return message.trim();
    } catch {
      // The server or edge platform may return HTML instead of JSON.
    }

    if (typeof DOMParser !== "undefined" && /<\/?(?:html|body|main|title|h1|p)\b/i.test(raw)) {
      try {
        const parsedHtml = new DOMParser().parseFromString(raw, "text/html");
        parsedHtml.querySelectorAll("script, style, noscript").forEach((node) => node.remove());
        const bodyText = (parsedHtml.body?.textContent || "").replace(/\s+/g, " ").trim();
        const titleText = (parsedHtml.title || "").replace(/\s+/g, " ").trim();
        return (bodyText || titleText).slice(0, 400);
      } catch {
        // Fall through to the plain-text fallback.
      }
    }

    return raw.replace(/\s+/g, " ").slice(0, 400);
  };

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
      // The public contact endpoint receives the inquiry and optional CV together.
      // It does not call the authenticated candidate-account CV upload endpoint.
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" }
      });

      const body = await response.text();
      let result = null;
      try {
        result = body ? JSON.parse(body) : null;
      } catch {
        result = null;
      }

      if (!response.ok) {
        const detail = responseMessage(body);
        throw new Error(
          (result && (result.error || result.detail || result.message)) ||
          detail ||
          `The server returned an error (HTTP ${response.status}). Please try again or email daniel@kovcareeragency.org.`
        );
      }

      if (!result || typeof result !== "object") {
        const detail = responseMessage(body);
        throw new Error(
          detail
            ? `The server returned an unexpected response: ${detail}`
            : "The server returned an unreadable response. Your inquiry may not have been sent. Please email daniel@kovcareeragency.org."
        );
      }

      if (result.error) throw new Error(result.error);
      if (result.status !== "received") {
        throw new Error(
          result.message || "The server did not confirm receipt of your inquiry. Please email daniel@kovcareeragency.org."
        );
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
