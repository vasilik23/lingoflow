(function () {
  var forms = document.querySelectorAll("[data-question-stepper]");
  forms.forEach(function (form) {
    var items = Array.from(form.querySelectorAll("fieldset.diagnostic-question, fieldset.spanish-reading-question"));
    if (items.length <= 1) return;

    var submitWrap = form.querySelector(".form-sticky-submit");
    var submitBtn = submitWrap ? submitWrap.querySelector("button[type='submit']") : form.querySelector("button[type='submit']");
    if (!submitBtn) return;

    var locale = (document.documentElement.lang || "ru").split("-")[0].toLowerCase();
    var copy = {
      ru: { prev: "Назад", next: "Далее →", missing: "Выбери или введи ответ." },
      pl: { prev: "Wstecz", next: "Dalej →", missing: "Wybierz lub wpisz odpowiedź." },
      en: { prev: "Back", next: "Next →", missing: "Choose or enter an answer." }
    }[locale] || { prev: "Back", next: "Next →", missing: "Choose or enter an answer." };

    var panel = document.createElement("div");
    panel.className = "lesson-step-panel";
    panel.innerHTML = '<p class="progress-label" data-stepper-label></p><progress class="lesson-step-meter" max="' + items.length + '" value="1"></progress>';
    form.insertBefore(panel, form.firstChild);
    var labelEl = panel.querySelector("[data-stepper-label]");
    var meterEl = panel.querySelector("progress");

    var noticeEl = document.createElement("p");
    noticeEl.className = "data-notice";
    noticeEl.setAttribute("role", "alert");
    noticeEl.hidden = true;
    noticeEl.textContent = copy.missing;
    form.insertBefore(noticeEl, items[0]);

    var navWrap = document.createElement("div");
    navWrap.className = "study-actions";
    var prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "compact-button secondary";
    prevBtn.textContent = copy.prev;
    var nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "primary-button";
    nextBtn.textContent = copy.next;

    var container = submitWrap || form;
    container.insertBefore(navWrap, submitBtn);
    navWrap.appendChild(prevBtn);
    navWrap.appendChild(nextBtn);
    navWrap.appendChild(submitBtn);

    var index = 0;

    function isAnswered(item) {
      var radios = item.querySelectorAll("input[type='radio']");
      if (radios.length) return Array.from(radios).some(function (r) { return r.checked; });
      var orderInput = item.querySelector("[data-order-input]");
      if (orderInput) {
        var bankBtns = item.querySelectorAll("[data-order-tokens] button, [data-order-bank] button");
        if (bankBtns.length) return Array.from(bankBtns).every(function (b) { return b.disabled; });
        return Boolean(orderInput.value.trim());
      }
      var textInput = item.querySelector("input[type='text'], textarea");
      if (textInput) return Boolean(textInput.value.trim());
      return true;
    }

    function render() {
      items.forEach(function (item, idx) {
        item.hidden = idx !== index;
      });
      labelEl.textContent = (index + 1) + " / " + items.length;
      meterEl.value = index + 1;
      prevBtn.hidden = index === 0;
      nextBtn.hidden = index === items.length - 1;
      submitBtn.hidden = index !== items.length - 1;
      noticeEl.hidden = true;
    }

    prevBtn.addEventListener("click", function () {
      if (index > 0) {
        index -= 1;
        render();
      }
    });

    nextBtn.addEventListener("click", function () {
      if (!isAnswered(items[index])) {
        noticeEl.hidden = false;
        return;
      }
      if (index + 1 < items.length) {
        index += 1;
        render();
      }
    });

    form.addEventListener("submit", function (event) {
      var missingIdx = items.findIndex(function (item) { return !isAnswered(item); });
      if (missingIdx !== -1) {
        event.preventDefault();
        index = missingIdx;
        render();
        noticeEl.hidden = false;
      }
    });

    document.addEventListener("click", function (event) {
      var link = event.target && event.target.closest ? event.target.closest('a[href^="#"]') : null;
      if (!link) return;
      var targetId = link.getAttribute("href").slice(1);
      if (!targetId) return;
      var target = document.getElementById(targetId);
      if (!target || !form.contains(target)) return;
      var fieldset = target.closest("fieldset.diagnostic-question, fieldset.spanish-reading-question");
      var foundIdx = fieldset ? items.indexOf(fieldset) : -1;
      if (foundIdx !== -1) {
        index = foundIdx;
        render();
      }
    });

    render();
  });
})();
