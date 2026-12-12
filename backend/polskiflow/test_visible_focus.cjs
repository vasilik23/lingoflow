const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, 'learning/static/polskiflow/visible-focus.js'), 'utf8');

function setup({desktop = false, dockWidth = 390, dockHidden = false, dialog = false, outside = false,
  bottom = 650, height = 44, toolbarHeight = 70, focusVisible = true, visualHeight = 0} = {}) {
  const frames = [];
  const scrolls = [];
  const listeners = {};
  const rootStyle = {};
  const dock = {getBoundingClientRect: () => dockHidden
    ? {width: 0, height: 0, top: 0, bottom: 0}
    : {width: dockWidth, height: 84, top: 580, bottom: 664}};
  const toolbar = {getBoundingClientRect: () => ({height: toolbarHeight, bottom: toolbarHeight})};
  const target = {
    matches: selector => selector === ':focus-visible' && focusVisible,
    closest: () => dialog ? {} : null,
    getClientRects: () => height ? [{}] : [],
    getBoundingClientRect: () => ({height, top: bottom - height, bottom}),
    focus(opts) { this.focusOptions = opts; },
  };
  const doc = {
    activeElement: target,
    documentElement: {style: {setProperty: (key, value) => { rootStyle[key] = value; }}},
    querySelector: selector => selector === '.app-nav' ? dock : selector === '.app-toolbar' ? toolbar : null,
    getElementById: () => ({contains: e => !outside && e === target, querySelector: () => null}),
    addEventListener: (type, fn) => { listeners[type] = fn; },
  };
  const win = {
    innerHeight: 664,
    location: {hash: ''},
    matchMedia: () => ({matches: !desktop}),
    visualViewport: visualHeight ? {height: visualHeight, offsetTop: 0, addEventListener() {}} : undefined,
    scrollBy: value => scrolls.push(value),
    addEventListener() {},
  };
  vm.runInNewContext(source, {
    document: doc,
    window: win,
    getComputedStyle: e => ({position: e === toolbar ? 'sticky' : 'fixed'}),
    requestAnimationFrame: fn => frames.push(fn),
  });
  return {target, doc, win, rootStyle, scrolls,
    focus: () => listeners.focusin({target}), flush: () => frames.splice(0).forEach(fn => fn())};
}

let f = setup();
f.focus();
assert.equal(f.scrolls.length, 0, 'wait for native focus scrolling');
f.flush();
assert.equal(f.scrolls[0].top, 82);
assert.equal(f.scrolls[0].behavior, 'instant');
assert.equal(f.doc.activeElement, f.target, 'retain focus');
assert.equal(f.rootStyle['--app-toolbar-height'], '70px');
assert.equal(f.rootStyle['--app-dock-height'], '84px');

for (const options of [{focusVisible: false}, {desktop: true}, {dialog: true}, {outside: true}, {bottom: 400}, {height: 0}]) {
  f = setup(options);
  f.focus();
  f.flush();
  assert.equal(f.scrolls.length, 0, JSON.stringify(options));
}
f = setup();
f.focus();
f.doc.activeElement = {};
f.flush();
assert.equal(f.scrolls.length, 0, 'do not act on stale focus');

f = setup({dockWidth: 480});
f.focus(); f.flush();
assert.equal(f.scrolls[0].top, 82, 'a narrow floating dock on a tablet still obscures controls');

f = setup({dockHidden: true, bottom: 810});
f.win.LingoFlowScroll.reveal(f.target, {focus: true});
assert.equal(f.rootStyle['--app-dock-height'], '0px');
assert.equal(f.target.focusOptions.preventScroll, true, 'a hidden dock must not block focus');
assert.equal(f.scrolls[0].top, 158, 'use the full viewport when the dock is hidden');

f = setup({bottom: 370, visualHeight: 300});
f.focus(); f.flush();
assert.equal(f.scrolls[0].top, 82, 'use the visual viewport with a mobile keyboard');

f = setup({bottom: 1070, height: 900});
f.win.LingoFlowScroll.reveal(f.target, {focus: true});
assert.equal(f.scrolls[0].top, 88, 'show the start of feedback taller than the viewport');
assert.equal(f.target.focusOptions.preventScroll, true);

f = setup({bottom: 130, toolbarHeight: 100});
f.win.LingoFlowScroll.reveal(f.target, {position: 'anchor'});
assert.equal(f.scrolls[0].top, -26, 'reveal targets covered by the sticky toolbar');

console.log('Visible focus and scroll behavior PASS');
