(() => {
  const form = document.querySelector("#laundryBookingForm, #equipmentBookingForm");
  if (!form) return;
  document.body.classList.add("service-flow-page");
  const submit = form.querySelector('[type="submit"]');
  const builder = form.querySelector(".service-request-builder");
  const fields = [...form.children].filter((child) => child.classList.contains("checkout-fields"));
  const details = document.createElement("section");
  const review = document.createElement("section");
  details.setAttribute("aria-label", "Your details");
  review.setAttribute("aria-label", "Review your request");
  fields.forEach((field) => details.append(field));
  form.insertBefore(details, submit);
  form.insertBefore(review, submit);
  const steps = document.createElement("ol");
  steps.className = "service-steps";
  steps.setAttribute("aria-label", "Booking progress");
  ["1. Choose items", "2. Your details", "3. Review"].forEach((label) => {
    const item = document.createElement("li");
    item.textContent = label;
    steps.append(item);
  });
  form.prepend(steps);
  const actions = document.createElement("div");
  actions.className = "service-flow-actions";
  const back = document.createElement("button");
  const next = document.createElement("button");
  back.type = next.type = "button";
  back.className = "button button-secondary";
  next.className = "button button-primary";
  back.textContent = "Back";
  actions.append(back, next, submit);
  form.append(actions);
  const panels = [builder, details, review];
  let current = 0;
  function show(step) {
    current = step;
    panels.forEach((panel, index) => { panel.hidden = index !== step; });
    [...steps.children].forEach((item, index) => {
      if (index === step) item.setAttribute("aria-current", "step");
      else item.removeAttribute("aria-current");
    });
    back.hidden = step === 0;
    next.hidden = step === 2;
    submit.hidden = step !== 2;
    next.textContent = step === 0 ? "Continue to details" : "Review request";
    if (step === 2) {
      const selected = builder.querySelector(".service-selected-list");
      const summary = document.createElement("div");
      summary.className = "service-flow-review";
      const selection = builder.querySelector("select");
      const itemText = selected?.querySelector('.service-selected-item') ? selected.textContent.trim() : selection?.selectedOptions[0]?.textContent || "";
      const lines = [...form.querySelectorAll("label")].filter((label) => !builder.contains(label) || label.closest('.checkout-fields')).map((label) => {
        const input = label.querySelector("input, select, textarea");
        if (builder.contains(label) && input?.tagName === "SELECT") return "";
        if (!input || !input.value || (input.type === "checkbox" && !input.checked)) return "";
        return `${label.querySelector("span")?.textContent || "Details"}: ${input.type === "checkbox" ? "Yes" : input.value}`;
      }).filter(Boolean);
      summary.textContent = `Your request\n${itemText}\n\n${lines.join("\n")}\n\nOneRoot will confirm availability, pricing and arrangements. Sending this request does not take payment.`;
      review.replaceChildren(summary);
    }
  }
  back.addEventListener("click", () => { show(current - 1); steps.scrollIntoView({block:"start"}); });
  next.addEventListener("click", () => {
    const hasItems = builder.querySelector('.service-selected-item');
    const invalid = [...panels[current].querySelectorAll("input, select, textarea")].find((field) => {
      if (current === 0 && hasItems && field.tagName === "SELECT") return false;
      return !field.checkValidity();
    });
    if (invalid) { invalid.reportValidity(); return; }
    show(current + 1);
    steps.scrollIntoView({block:"start"});
  });
  // Enter in an earlier step advances instead of sending an unfinished request.
  form.addEventListener("submit", (event) => {
    if (current < 2) { event.preventDefault(); event.stopImmediatePropagation(); next.click(); }
  }, true);
  form.addEventListener("reset", () => { show(0); });
  show(0);
})();
