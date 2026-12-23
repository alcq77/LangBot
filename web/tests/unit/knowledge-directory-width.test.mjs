import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import ts from 'typescript';

const source = fs.readFileSync(
  new URL(
    '../../src/app/home/knowledge/components/kb-docs/DocumentDirectoryPane.tsx',
    import.meta.url,
  ),
  'utf8',
);
const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    jsx: ts.JsxEmit.ReactJSX,
  },
}).outputText;
const key = 'langbot-knowledge-directory-width';

// Use actual component handlers with state updates withheld from render. This
// deterministically exercises multiple events in one React batch, including
// an immediate reload before passive effects could run.
function mount(storage, direction = 'ltr') {
  const writes = [];
  const state = [];
  const component = { exports: {} };
  const jsx = (type, props) => ({ type, props });
  const deps = {
    react: {
      useId: () => 'directory',
      useState: (initial) => {
        const index = state.length;
        state.push(typeof initial === 'function' ? initial() : initial);
        return [
          state[index],
          (value) => {
            state[index] = value;
          },
        ];
      },
      useRef: (current) => ({ current }),
    },
    'react-i18next': { useTranslation: () => ({ t: (value) => value }) },
    'react/jsx-runtime': { jsx, jsxs: jsx },
  };
  new Function(
    'require',
    'module',
    'exports',
    'localStorage',
    'getComputedStyle',
    compiled,
  )(
    (name) => {
      assert.ok(name in deps, name);
      return deps[name];
    },
    component,
    component.exports,
    {
      getItem: (name) => storage.get(name) ?? null,
      setItem: (name, value) => {
        writes.push([name, value]);
        storage.set(name, value);
      },
    },
    () => ({ direction }),
  );
  const tree = component.exports.default({ children: null });
  const divider = tree.props.children[1].props;
  const captures = new Set();
  const target = {
    setPointerCapture: (id) => captures.add(id),
    hasPointerCapture: (id) => captures.has(id),
  };
  const pointer = (clientX, pointerId = 1) => ({
    clientX,
    pointerId,
    button: 0,
    isPrimary: true,
    currentTarget: target,
    preventDefault() {},
  });
  const press = (key) =>
    divider.onKeyDown({ key, currentTarget: target, preventDefault() {} });
  return { state, writes, divider, pointer, press };
}

test('completed pointer gestures commit final width before a render or reload', () => {
  const storage = new Map();
  const pane = mount(storage);
  const { divider, pointer } = pane;
  divider.onPointerDown(pointer(100));
  divider.onPointerMove(pointer(180));
  assert.equal(storage.get(key), undefined);
  divider.onPointerUp(pointer(180));
  assert.equal(storage.get(key), '320');
  // A second drag starts before React rerenders; read the current ref, not the
  // old render's captured width. Late lostcapture from an old gesture is ignored.
  divider.onPointerDown(pointer(500, 2));
  divider.onLostPointerCapture(pointer(180));
  divider.onPointerMove(pointer(460, 2));
  divider.onPointerUp(pointer(460, 2));
  assert.equal(storage.get(key), '280');
  assert.equal(pane.writes.length, 2);
  assert.equal(mount(storage).state[0], 280);
});

test('lost capture commits last change, keyboard clamps and reset persists synchronously', () => {
  const storage = new Map([[key, '240']]);
  const pane = mount(storage, 'rtl');
  pane.divider.onPointerDown(pane.pointer(200));
  pane.divider.onPointerMove(pane.pointer(170));
  pane.divider.onLostPointerCapture(pane.pointer(170));
  assert.equal(storage.get(key), '270');
  pane.press('ArrowLeft');
  assert.equal(storage.get(key), '286');
  pane.press('ArrowRight');
  assert.equal(storage.get(key), '270');
  pane.press('Home');
  assert.equal(storage.get(key), '180');
  pane.press('End');
  assert.equal(storage.get(key), '384');
  pane.divider.onDoubleClick();
  assert.equal(storage.get(key), '240');
});
