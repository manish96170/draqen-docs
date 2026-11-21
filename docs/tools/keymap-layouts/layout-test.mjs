// Synthetic keyboard-layout test for the Draqen leader chord and the browser-reserved replacements.
// Run: node docs/tools/keymap-layouts/layout-test.mjs
// Synthetic KeyboardEvent-shaped objects do NOT prove real OS layouts: the key/code pairs below come from
// published layout charts (unverified on hardware). See docs/08-keyboard-shortcuts.md "Layout check".

// ---- matcher under test (the spec for U07 `keymap/match.ts`) --------------------------------------------
// Leader: Mod+Shift+Space. `code === 'Space'` is identical on every layout; `key` is ' ' (or 'Spacebar' in old Edge).
export function isLeader(e, platform) {
  const mod = platform === 'mac' ? e.metaKey && !e.ctrlKey : e.ctrlKey && !e.metaKey;
  return mod && e.shiftKey && !e.altKey && e.code === 'Space' && !e.isComposing;
}
// Letter bindings (Shift+O/M/A/U/W/F/Q) match on the produced character (event.key), not the physical key, so they
// follow the user's layout like Linear's. Never fire with Mod/Alt.
export function isShiftLetter(e, letter) {
  return e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey && typeof e.key === 'string' && e.key.toUpperCase() === letter;
}
// The REJECTED design: leader on the physical Semicolon key (kept here to show why).
export function isOldSemicolonLeader(e, platform) {
  const mod = platform === 'mac' ? e.metaKey : e.ctrlKey;
  return mod && !e.shiftKey && !e.altKey && e.code === 'Semicolon';
}

// ---- layouts --------------------------------------------------------------------------------------------
// semicolonKey: what the physical US-"Semicolon" key produces unshifted on that layout.
// semicolonChar: how to type the ";" character: 'unshifted' | 'shift' | 'altgr'.
// letters: layout character produced by the physical key (US code) used for O, M, A (what the user presses).
export const LAYOUTS = [
  { name: 'US QWERTY',        semicolonKey: ';', semi: 'unshifted', O: 'KeyO', M: 'KeyM', A: 'KeyA' },
  { name: 'UK QWERTY',        semicolonKey: ';', semi: 'unshifted', O: 'KeyO', M: 'KeyM', A: 'KeyA' },
  { name: 'French AZERTY',    semicolonKey: 'm', semi: 'unshifted', O: 'KeyO', M: 'Semicolon', A: 'KeyQ' },
  { name: 'German QWERTZ',    semicolonKey: 'ö', semi: 'shift',     O: 'KeyO', M: 'KeyM', A: 'KeyA' },
  { name: 'Nordic (Swe/Fin/Nor/Dan)', semicolonKey: 'ö', semi: 'shift', O: 'KeyO', M: 'KeyM', A: 'KeyA' },
  { name: 'Spanish',          semicolonKey: 'ñ', semi: 'shift',     O: 'KeyO', M: 'KeyM', A: 'KeyA' },
  { name: 'Italian',          semicolonKey: 'ò', semi: 'shift',     O: 'KeyO', M: 'KeyM', A: 'KeyA' },
  { name: 'Dvorak',           semicolonKey: 's', semi: 'unshifted', O: 'KeyS', M: 'KeyM', A: 'KeyA' },
  { name: 'Colemak',          semicolonKey: 'p', semi: 'unshifted', O: 'KeyO', M: 'KeyM', A: 'KeyA' },
];
// layout char -> produced key for letter bindings; only needed for those where the physical key differs
const LETTER_PHYSICAL = {
  'French AZERTY': { O: ['KeyO', 'o'], M: ['Semicolon', 'm'], A: ['KeyQ', 'a'] },
  Dvorak: { O: ['KeyS', 'o'], M: ['KeyM', 'm'], A: ['KeyA', 'a'] },
  Colemak: { O: ['KeyY', 'o'], M: ['KeyM', 'm'], A: ['KeyA', 'a'] },
};

const ev = (o) => ({ key: '', code: '', ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, isComposing: false, ...o });
let fail = 0, n = 0;
function check(cond, msg) { n++; if (!cond) { fail++; console.error('FAIL', msg); } }

const rows = [];
for (const L of LAYOUTS) {
  for (const platform of ['mac', 'win', 'linux']) {
    const modk = platform === 'mac' ? { metaKey: true } : { ctrlKey: true };
    const leader = ev({ ...modk, shiftKey: true, key: ' ', code: 'Space' });
    check(isLeader(leader, platform), `${L.name}/${platform}: leader must resolve`);
    // does not fire for the browser-reserved lookalikes
    check(!isLeader(ev({ ...modk, key: ' ', code: 'Space' }, platform), platform), `${L.name}/${platform}: Mod+Space must not fire (Spotlight / IME)`);
    check(!isLeader(ev({ ...modk, shiftKey: true, altKey: true, key: ' ', code: 'Space' }), platform), 'alt variant must not fire');
    check(!isLeader({ ...leader, isComposing: true }, platform), 'IME composition must not fire');
    // old design: Mod+Semicolon-code hijacks a browser default on these layouts
    const old = ev({ ...modk, key: L.semicolonKey, code: 'Semicolon' });
    const hijack = isOldSemicolonLeader(old, platform) && !(L.semicolonKey === ';');
    rows.push({ layout: L.name, platform, leader: 'ok', oldSemicolonCode: L.semicolonKey === ';' ? 'ok' : `fires on Mod+${L.semicolonKey.toUpperCase()} (${hijack && 'smp'.includes(L.semicolonKey) ? 'HIJACKS browser/OS default' : 'wrong-labelled key'})` });
  }
  // letter bindings via event.key
  for (const letter of ['O', 'M', 'A', 'U', 'W', 'F', 'Q']) {
    const phys = (LETTER_PHYSICAL[L.name] || {})[letter] || ['Key' + letter, letter.toLowerCase()];
    check(isShiftLetter(ev({ shiftKey: true, key: letter, code: phys[0] }), letter), `${L.name}: Shift+${letter}`);
    check(!isShiftLetter(ev({ shiftKey: true, ctrlKey: true, key: letter, code: phys[0] }), letter), `${L.name}: Ctrl+Shift+${letter} must not fire`);
    check(!isShiftLetter(ev({ key: letter.toLowerCase(), code: phys[0] }), letter), `${L.name}: bare ${letter} must not fire as Shift+${letter}`);
  }
}
// negative proof that the old design collides (documents the finding; asserts the facts used in the decision)
const dv = ev({ ctrlKey: true, key: 's', code: 'Semicolon' });
check(isOldSemicolonLeader(dv, 'win'), 'Dvorak: old leader would fire on Ctrl+S (browser save)');
const cm = ev({ ctrlKey: true, key: 'p', code: 'Semicolon' });
check(isOldSemicolonLeader(cm, 'win'), 'Colemak: old leader would fire on Ctrl+P (print)');
const az = ev({ metaKey: true, key: 'm', code: 'Semicolon' });
check(isOldSemicolonLeader(az, 'mac'), 'AZERTY: old leader would fire on Cmd+M (minimise window)');
// and event.key ';' alone needs Shift or AltGr on these layouts
const needsShift = LAYOUTS.filter((l) => l.semi !== 'unshifted').map((l) => l.name);
check(needsShift.length === 4, 'four layouts need Shift for ";" in this table');

console.log(`layout  platform  new leader  old Mod+Semicolon-code`);
for (const r of rows.filter((r) => r.platform === 'win')) console.log(`${r.layout.padEnd(26)} ${r.platform}  ${r.leader}  ${r.oldSemicolonCode}`);
console.log(`\n${n} assertions, ${fail} failed. SYNTHETIC ONLY: real OS layouts unverified (see manual checklist in docs/08-keyboard-shortcuts.md).`);
process.exit(fail ? 1 : 0);
