const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");

const scriptPath = path.join(
  __dirname,
  "learning/static/polskiflow/lesson-partial.js"
);
const source = fs.readFileSync(scriptPath, "utf8");

class FakeFormData {
  constructor(form) {
    this.entries = [];
    for (const [k, v] of form._fields || []) {
      this.entries.push([k, v]);
    }
  }
  append(name, value) {
    this.entries.push([name, String(value)]);
  }
  get(name) {
    const found = this.entries.find(([k]) => k === name);
    return found ? found[1] : null;
  }
}

class FakeCustomEvent {
  constructor(type, init = {}) {
    this.type = type;
    this.bubbles = Boolean(init.bubbles);
  }
}

function createHarness(fetchImpl) {
  const listeners = new Map();
  const dispatched = [];
  const fetchCalls = [];
  const flow = {
    id: "lesson-flow",
    innerHTML: "<p>initial</p>",
    addEventListener(type, fn) {
      listeners.set(type, fn);
    },
    dispatchEvent(evt) {
      dispatched.push({ type: evt.type, bubbles: evt.bubbles });
      return true;
    },
  };
  const windowObj = {
    location: { href: "https://lingoflow.test/lesson/words/", origin: "https://lingoflow.test" },
    FormData: FakeFormData,
    fetch(url, opts) {
      fetchCalls.push({ url, opts });
      return fetchImpl(url, opts);
    },
  };
  const documentObj = {
    getElementById(id) {
      return id === "lesson-flow" ? flow : null;
    },
    createElement(tag) {
      return { tagName: tag.toUpperCase() };
    },
  };
  const context = {
    window: windowObj,
    document: documentObj,
    FormData: FakeFormData,
    CustomEvent: FakeCustomEvent,
    URL,
  };
  vm.runInNewContext(source, context);
  return {
    flow,
    dispatched,
    fetchCalls,
    submit(form, submitter = null) {
      let prevented = false;
      const event = {
        target: form,
        submitter,
        preventDefault() {
          prevented = true;
        },
      };
      listeners.get("submit")(event);
      return { prevented };
    },
  };
}

function makeForm(action = "/lesson/words/step/", fields = [["action", "answer"], ["state", "sig"]]) {
  const form = {
    tagName: "FORM",
    method: "post",
    action,
    dataset: {},
    _fields: fields,
    appended: [],
    submittedCount: 0,
    requestSubmitCalls: [],
    getAttribute(name) {
      return name === "action" ? action : null;
    },
    appendChild(node) {
      this.appended.push(node);
    },
    submit() {
      this.submittedCount += 1;
    },
    requestSubmit(submitter) {
      this.requestSubmitCalls.push(submitter || null);
    },
  };
  return form;
}

async function flushMicrotasks() {
  await new Promise((resolve) => setImmediate(resolve));
  await new Promise((resolve) => setImmediate(resolve));
}

(async () => {
  // 1. Successful partial swap includes submitter, HX-Request header, and dispatches afterSwap + afterSettle.
  {
    const h = createHarness(() =>
      Promise.resolve({
        ok: true,
        redirected: false,
        text: () => Promise.resolve('<div data-lesson-feedback>Верно!</div>'),
      })
    );
    const form = makeForm();
    const submitter = { name: "choice", value: "2" };
    const { prevented } = h.submit(form, submitter);
    assert.equal(prevented, true);
    await flushMicrotasks();

    assert.equal(h.fetchCalls.length, 1);
    assert.equal(h.fetchCalls[0].url, "/lesson/words/step/");
    assert.equal(h.fetchCalls[0].opts.method, "POST");
    assert.equal(h.fetchCalls[0].opts.credentials, "same-origin");
    assert.equal(h.fetchCalls[0].opts.headers["HX-Request"], "true");
    assert.equal(h.fetchCalls[0].opts.headers["X-Requested-With"], "fetch");
    assert.equal(h.fetchCalls[0].opts.body.get("choice"), "2");
    assert.equal(h.fetchCalls[0].opts.body.get("state"), "sig");

    assert.equal(h.flow.innerHTML, '<div data-lesson-feedback>Верно!</div>');
    assert.deepEqual(h.dispatched, [
      { type: "htmx:afterSwap", bubbles: true },
      { type: "htmx:afterSettle", bubbles: true },
    ]);
    assert.equal(form.requestSubmitCalls.length, 0);
  }

  // 2. Fallback on non-OK HTTP response.
  {
    const h = createHarness(() =>
      Promise.resolve({ ok: false, redirected: false, status: 500, text: () => Promise.resolve("Error") })
    );
    const form = makeForm();
    const submitter = { name: "choice", value: "1" };
    h.submit(form, submitter);
    await flushMicrotasks();

    assert.equal(h.flow.innerHTML, "<p>initial</p>");
    assert.equal(h.dispatched.length, 0);
    assert.equal(form.dataset.partialBypass, "true");
    assert.deepEqual(form.requestSubmitCalls, [submitter]);

    // Re-submitting with partialBypass does not intercept again.
    const second = h.submit(form, submitter);
    assert.equal(second.prevented, false);
    assert.equal(form.dataset.partialBypass, undefined);
  }

  // 3. Fallback on full HTML document response (e.g. unexpected full page).
  {
    const h = createHarness(() =>
      Promise.resolve({
        ok: true,
        redirected: false,
        text: () => Promise.resolve("<!doctype html><html><body>Full</body></html>"),
      })
    );
    const form = makeForm();
    delete form.requestSubmit;
    const submitter = { name: "choice", value: "0" };
    h.submit(form, submitter);
    await flushMicrotasks();

    assert.equal(h.flow.innerHTML, "<p>initial</p>");
    assert.equal(h.dispatched.length, 0);
    assert.equal(form.submittedCount, 1);
    assert.equal(form.appended.length, 1);
    assert.equal(form.appended[0].name, "choice");
    assert.equal(form.appended[0].value, "0");
  }

  // 4. Fallback on redirected response (e.g. session expired -> /login/).
  {
    const h = createHarness(() =>
      Promise.resolve({ ok: true, redirected: true, text: () => Promise.resolve("<p>login</p>") })
    );
    const form = makeForm();
    h.submit(form);
    await flushMicrotasks();

    assert.equal(h.flow.innerHTML, "<p>initial</p>");
    assert.equal(form.requestSubmitCalls.length, 1);
  }

  // 5. Fallback on network failure.
  {
    const h = createHarness(() => Promise.reject(new Error("offline")));
    const form = makeForm();
    h.submit(form);
    await flushMicrotasks();

    assert.equal(h.flow.innerHTML, "<p>initial</p>");
    assert.equal(form.requestSubmitCalls.length, 1);
  }

  // 6. Non-step forms inside #lesson-flow are ignored.
  {
    const h = createHarness(() => {
      throw new Error("should not fetch");
    });
    const form = makeForm("/lesson/words/note/");
    const { prevented } = h.submit(form);
    assert.equal(prevented, false);
    assert.equal(h.fetchCalls.length, 0);
  }

  console.log("Lesson partial swap: swap, events, submitter, fallbacks, and scoping PASS");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
