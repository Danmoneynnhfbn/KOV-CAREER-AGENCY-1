(() => {
  "use strict";

  const form = document.getElementById("kov-candidate-intake");
  if (!(form instanceof HTMLFormElement)) return;

  const service = form.elements.namedItem("service_interest");
  const representationFields = document.getElementById("representation-fields");
  const cvInput = form.elements.namedItem("cv_file");
  const profileInput = form.elements.namedItem("professional_profile_url");

  function syncRepresentationFields() {
    const show = service instanceof HTMLSelectElement && service.value === "representation";
    if (!(representationFields instanceof HTMLElement)) return;
    representationFields.classList.toggle("hidden", !show);
    representationFields.setAttribute("aria-hidden", String(!show));
    representationFields.querySelectorAll("input, textarea, select").forEach((field) => {
      field.disabled = !show;
    });
  }

  function syncCvAndProfileRequirement() {
    if (!(cvInput instanceof HTMLInputElement) || !(profileInput instanceof HTMLInputElement)) return;
    const hasCv = cvInput.files && cvInput.files.length > 0;
    profileInput.required = !hasCv;
    cvInput.required = !profileInput.value.trim();
    profileInput.setCustomValidity(
      !hasCv && !profileInput.value.trim()
        ? "Please upload your CV or provide a professional profile link."
        : ""
    );
    cvInput.setCustomValidity(
      !hasCv && !profileInput.value.trim()
        ? "Please upload your CV or provide a professional profile link."
        : ""
    );
  }

  if (service instanceof HTMLSelectElement) {
    service.addEventListener("change", syncRepresentationFields);
  }
  if (cvInput instanceof HTMLInputElement) cvInput.addEventListener("change", syncCvAndProfileRequirement);
  if (profileInput instanceof HTMLInputElement) profileInput.addEventListener("input", syncCvAndProfileRequirement);

  syncRepresentationFields();
  syncCvAndProfileRequirement();

  form.addEventListener("submit", (event) => {
    syncCvAndProfileRequirement();
    if (!form.checkValidity()) {
      event.preventDefault();
      form.reportValidity();
      return;
    }
    const submit = form.querySelector('button[type="submit"]');
    if (submit instanceof HTMLButtonElement) {
      submit.disabled = true;
      submit.setAttribute("aria-busy", "true");
      submit.textContent = "Submitting inquiry…";
    }
  });
})();