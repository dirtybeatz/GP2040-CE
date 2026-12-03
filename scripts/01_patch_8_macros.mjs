import fs from 'fs';
import path from 'path';

const TARGET_MACROS = 8;
const TARGET_INPUTS = process.env.MAX_MACRO_INPUTS
  ? Number(process.env.MAX_MACRO_INPUTS)
  : null;

function walk(dir, files = []) {
  if (!fs.existsSync(dir)) return files;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (['node_modules', 'dist', 'build', '.git'].includes(entry.name)) continue;
      walk(full, files);
    } else {
      files.push(full);
    }
  }
  return files;
}

function patchFile(filePath, replacer, { required = false, verify = null } = {}) {
  if (!fs.existsSync(filePath)) {
    if (required) throw new Error(`Pflichtdatei nicht gefunden: ${filePath}`);
    console.warn(`[SKIP] Nicht gefunden: ${filePath}`);
    return false;
  }
  const original = fs.readFileSync(filePath, 'utf8');
  const updated = replacer(original);
  if (original !== updated) {
    fs.writeFileSync(filePath, updated, 'utf8');
    console.log(`[OK] Gepatcht: ${filePath}`);
    return true;
  }
  if (verify && verify(original)) {
    console.log(`[INFO] Bereits im Zielzustand: ${filePath}`);
    return true;
  }
  if (required) {
    throw new Error(`Patch hat in Pflichtdatei nicht gegriffen: ${filePath}`);
  }
  return false;
}

// Klammer-sicherer Parser fuer case GpioAction::BUTTON_PRESS_MACRO_6 (unterstuetzt Mask_t{...})
function expandMacro6Cases(src) {
  const re = /[ \t]*case\s+GpioAction::BUTTON_PRESS_MACRO_6\s*:/g;
  let out = '';
  let lastIndex = 0;
  let match;

  while ((match = re.exec(src)) !== null) {
    const start = match.index;
    const afterColonPos = re.lastIndex;

    if (/^\s*case\s+GpioAction::BUTTON_PRESS_MACRO_7\b/.test(src.slice(afterColonPos))) {
      continue;
    }

    let i = afterColonPos;
    let braceDepth = 0;
    while (i < src.length) {
      const ch = src[i];
      const next = src[i + 1];

      if (ch === '/' && next === '/') {
        i += 2;
        while (i < src.length && src[i] !== '\n') i++;
        continue;
      }
      if (ch === '/' && next === '*') {
        i += 2;
        while (i < src.length && !(src[i] === '*' && src[i + 1] === '/')) i++;
        i += 2;
        continue;
      }
      if (ch === '"' || ch === "'") {
        const quote = ch;
        i++;
        while (i < src.length && src[i] !== quote) {
          if (src[i] === '\\') i++;
          i++;
        }
        i++;
        continue;
      }

      if (ch === '{') {
        braceDepth++;
        i++;
        continue;
      }
      if (ch === '}') {
        if (braceDepth === 0) break;
        braceDepth--;
        i++;
        continue;
      }

      if (braceDepth === 0) {
        const rest = src.slice(i);
        if (/^(?:case\b|default\s*:)/.test(rest)) {
          if (i === 0 || !/[A-Za-z0-9_]/.test(src[i - 1])) {
            break;
          }
        }
      }
      i++;
    }

    const rawBlock = src.slice(start, i);
    const trailingWsMatch
