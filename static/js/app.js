document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("report-form");
  if (!form) return;
  const clientId = form.dataset.clientId;

  // "Use last value" buttons
  form.querySelectorAll(".use-last-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const input = form.querySelector(`[name="${btn.dataset.target}"]`);
      if (input) {
        input.value = btn.dataset.value;
        input.dispatchEvent(new Event("input", { bubbles: true }));
      }
    });
  });

  const fmt = (n) => {
    const v = Number(n || 0);
    const sign = v < 0 ? "-" : "";
    return `${sign}$${Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  };

  let debounceTimer = null;
  const recalculate = () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(async () => {
      const formData = new FormData(form);
      try {
        const res = await fetch(`/api/clients/${clientId}/calculate`, { method: "POST", body: formData });
        if (!res.ok) return;
        const data = await res.json();
        document.querySelectorAll("[data-field]").forEach(el => {
          const key = el.dataset.field;
          if (key in data) el.textContent = fmt(data[key]);
        });
      } catch (e) {
        // Network hiccup — keep last known values on screen rather than erroring out loudly.
        console.warn("Live calculation unavailable", e);
      }
    }, 250);
  };

  form.addEventListener("input", (e) => {
    if (e.target.matches("input")) recalculate();
  });

  // Mark balance fields as no-longer-"incomplete" once a value is entered.
  form.querySelectorAll(".balance-input").forEach(input => {
    input.addEventListener("input", () => {
      const row = input.closest(".balance-entry");
      if (row && input.value !== "") row.classList.remove("incomplete");
    });
  });

  recalculate();
});
