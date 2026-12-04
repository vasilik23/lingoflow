/* Progressive-enhancement partial swaps for lesson step forms inside #lesson-flow. */
(function () {
  "use strict";

  const flow = document.getElementById("lesson-flow");
  if (!flow || typeof window.fetch !== "function" || typeof window.FormData !== "function") return;

  let pending = false;

  function isStepForm(form) {
    if (!form || form.tagName !== "FORM") return false;
    if (String(form.method || "get").toLowerCase() !== "post") return false;
    const rawAction = form.getAttribute?.("action") || form.action || "";
    try {
      const url = new URL(rawAction, window.location.href);
      return url.origin === window.location.origin && url.pathname.endsWith("/step/");
    } catch (error) {
      return false;
    }
  }

  function fallbackSubmit(form, submitter) {
    form.dataset.partialBypass = "true";
    if (typeof form.requestSubmit === "function") {
      submitter ? form.requestSubmit(submitter) : form.requestSubmit();
      return;
    }
    if (submitter && submitter.name) {
      const hidden = document.createElement("input");
      hidden.type = "hidden";
      hidden.name = submitter.name;
      hidden.value = submitter.value ?? "";
      form.appendChild(hidden);
    }
    form.submit();
  }

  flow.addEventListener("submit", function (event) {
    const form = event.target;
    if (!isStepForm(form)) return;
    if (form.dataset.partialBypass === "true") {
      delete form.dataset.partialBypass;
      return;
    }
    event.preventDefault();
    if (pending) return;

    const submitter = event.submitter || null;
    const formData = new FormData(form);
    if (submitter && submitter.name) {
      formData.append(submitter.name, submitter.value ?? "");
    }

    pending = true;
    const action = form.getAttribute?.("action") || form.action;
    window.fetch(action, {
      method: "POST",
      body: formData,
      headers: { "HX-Request": "true", "X-Requested-With": "fetch" },
      credentials: "same-origin",
    })
      .then(function (response) {
        if (!response.ok || response.redirected) return null;
        return response.text();
      })
      .then(function (html) {
        pending = false;
        const trimmed = typeof html === "string" ? html.trim() : "";
        if (!trimmed || /^<(?:!doctype|html)\b/i.test(trimmed)) {
          fallbackSubmit(form, submitter);
          return;
        }
        flow.innerHTML = html;
        flow.dispatchEvent(new CustomEvent("htmx:afterSwap", { bubbles: true }));
        flow.dispatchEvent(new CustomEvent("htmx:afterSettle", { bubbles: true }));
      })
      .catch(function () {
        pending = false;
        fallbackSubmit(form, submitter);
      });
  });
}());
