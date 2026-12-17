/**
 * tools/macro-validator.js
 * ---------------------------------------------------------------------------
 * Universeller JSON-Syntax- & SOCD-Validator fuer GP2040-CE Makros.
 *
 * - Browser (HTML-Studio): <script src="./macro-validator.js"></script>
 *   -> stellt window.GP2040MacroValidator bereit
 * - Node.js / GitHub Actions: node tools/macro-validator.js --all-json
 *   -> prueft alle JSONs, schreibt GitHub-Annotationen & Step Summary
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.GP2040MacroValidator = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  // GP2040-CE 32-Bit buttonMask (headers/gamepad/GamepadState.h: Bits 16..19 = D-Pad)
  const MASK = Object.freeze({
    DU: 1 << 16, // 65536  (Up)
    DD: 1 << 17, // 131072 (Down)
    DL: 1 << 18, // 262144 (Left)
    DR: 1 << 19, // 524288 (Right)
  });

  // Separates 4-Bit D-Pad-Feld (falls genutzt)
  const DPAD = Object.freeze({
    UP: 1 << 0,
    DOWN: 1 << 1,
    LEFT: 1 << 2,
    RIGHT: 1 << 3,
  });

  // Exakte Text-Tokens (inkl. Makros/banks.json: F/B/U/D; keine Kollision mit B1..B4)
  const TOKENS_UP = new Set(['U', 'UP', 'DU', 'DPAD_UP', 'GAMEPAD_MASK_UP', 'GAMEPAD_MASK_DU']);
  const TOKENS_DOWN = new Set(['D', 'DOWN', 'DD', 'DPAD_DOWN', 'GAMEPAD_MASK_DOWN', 'GAMEPAD_MASK_DD']);
  const TOKENS_LEFT = new Set(['B', 'BACK', 'L', 'LEFT', 'DL', 'DPAD_LEFT', 'GAMEPAD_MASK_LEFT', 'GAMEPAD_MASK_DL']);
  const TOKENS_RIGHT = new Set(['F', 'FORWARD', 'R', 'RIGHT', 'DR', 'DPAD_RIGHT', 'GAMEPAD_MASK_RIGHT', 'GAMEPAD_MASK_DR']);

  function isInt(val) {
    return typeof val === 'number' && Number.isInteger(val);
  }

  function hasAny(setA, setB) {
    for (const item of setA) {
      if (setB.has(item)) return true;
    }
    return false;
  }

  function lineColFromIndex(text, index) {
    const safeIdx = Math.max(0, Math.min(index, text.length));
    let line = 1;
    let lastNl = -1;
    for (let i = 0; i < safeIdx; i++) {
      if (text.charCodeAt(i) === 10) {
        line++;
        lastNl = i;
      }
    }
    return { line, col: safeIdx - lastNl };
  }

  function parseJsonErrorLocation(text, err) {
    const msg = String(err && err.message ? err.message : err);
    const lineColMatch = msg.match(/line\s+(\d+)\s+column\s+(\d+)/i);
    if (lineColMatch) {
      return { line: Number(lineColMatch[1]), col: Number(lineColMatch[2]) };
    }
    const posMatch = msg.match(/position\s+(\d+)/i);
    if (posMatch) {
      return lineColFromIndex(text, Number(posMatch[1]));
    }
    return { line: 1, col: 1 };
  }

  /**
   * Findet doppelte Schluessel pro JSON-Objekt (auf bereits syntaktisch gueltigem JSON).
   */
  function findDuplicateKeys(text, file) {
    const issues = [];
    const len = text.length;
    let i = 0;
    let line = 1;

    function skipWs() {
      while (i < len) {
        const c = text.charCodeAt(i);
        if (c === 10) {
          line++;
          i++;
        } else if (c === 32 || c === 9 || c === 13) {
          i++;
        } else {
          break;
        }
      }
    }

    function readString() {
      const start = i;
      i++; // oeffnendes "
      while (i < len) {
        const c = text.charCodeAt(i);
        if (c === 92) {
          i += 2; // Escape-Sequenz ueberspringen
        } else if (c === 34) {
          i++; // schliessendes "
          break;
        } else {
          if (c === 10) line++;
          i++;
        }
      }
      try {
        return JSON.parse(text.slice(start, i));
      } catch (_) {
        return text.slice(start + 1, i - 1);
      }
    }

    function parseValue() {
      skipWs();
      if (i >= len) return;
      const ch = text[i];
      if (ch === '{') {
        parseObject();
      } else if (ch === '[') {
        parseArray();
      } else if (ch === '"') {
        readString();
      } else {
        while (i < len && !',}] \t\r\n'.includes(text[i])) i++;
      }
    }

    function parseObject() {
      i++; // {
      const seen = new Set();
      skipWs();
      if (text[i] === '}') {
        i++;
        return;
      }
      while (i < len) {
        skipWs();
        if (text[i] !== '"') break;
        const keyLine = line;
        const key = readString();
        if (seen.has(key)) {
          issues.push({
            file,
            line: keyLine,
            type: 'JSON_DUPLICATE_KEY',
            message: `Doppelter JSON-Schluessel "${key}" in Zeile ${keyLine}.`,
          });
        } else {
          seen.add(key);
        }
        skipWs();
        if (text[i] === ':') i++;
        parseValue();
        skipWs();
        if (text[i] === ',') {
          i++;
          continue;
        }
        if (text[i] === '}') {
          i++;
          break;
        }
        break;
      }
    }

    function parseArray() {
      i++; // [
      skipWs();
      if (text[i] === ']') {
        i++;
        return;
      }
      while (i < len) {
        parseValue();
        skipWs();
        if (text[i] === ',') {
          i++;
          continue;
        }
        if (text[i] === ']') {
          i++;
          break;
        }
        break;
      }
    }

    parseValue();
    return issues;
  }

  /**
   * Prueft einen einzelnen Makro-Step auf ungueltige SOCD-Kombinationen.
   */
  function checkStepSocd(step, context = 'Makro', stepNumber = 1, file = '<studio>') {
    const errors = [];
    if (!step || typeof step !== 'object' || Array.isArray(step)) {
      errors.push({
        file,
        line: 1,
        type: 'SCHEMA_ERROR',
        step: stepNumber,
        message: `${context} Step #${stepNumber}: Erwartet ein Objekt.`,
      });
      return errors;
    }

    // 1) GP2040-CE 32-Bit buttonMask
    if (Object.prototype.hasOwnProperty.call(step, 'buttonMask')) {
      const mask = step.buttonMask;
      if (!isInt(mask) || mask < 0) {
        errors.push({
          file,
          line: 1,
          type: 'INVALID_MASK',
          step: stepNumber,
          message: `${context} Step #${stepNumber}: Ungueltiger buttonMask-Wert (${JSON.stringify(mask)}).`,
        });
      } else {
        if ((mask & (MASK.DL | MASK.DR)) === (MASK.DL | MASK.DR)) {
          errors.push({
            file,
            line: 1,
            type: 'SOCD_LR',
            step: stepNumber,
            message: `${context} Step #${stepNumber}: Left + Right gleichzeitig aktiv (buttonMask=${mask} / 0x${mask.toString(16).toUpperCase()}).`,
          });
        }
        if ((mask & (MASK.DU | MASK.DD)) === (MASK.DU | MASK.DD)) {
          errors.push({
            file,
            line: 1,
            type: 'SOCD_UD',
            step: stepNumber,
            message: `${context} Step #${stepNumber}: Up + Down gleichzeitig aktiv (buttonMask=${mask} / 0x${mask.toString(16).toUpperCase()}).`,
          });
        }
      }
    }

    // 2) Separates 4-Bit dpad-Feld
    if (Object.prototype.hasOwnProperty.call(step, 'dpad') && isInt(step.dpad)) {
      const d = step.dpad;
      if ((d & (DPAD.LEFT | DPAD.RIGHT)) === (DPAD.LEFT | DPAD.RIGHT)) {
        errors.push({
          file,
          line: 1,
          type: 'SOCD_LR',
          step: stepNumber,
          message: `${context} Step #${stepNumber}: Left + Right gleichzeitig aktiv (dpad=${d}).`,
        });
      }
      if ((d & (DPAD.UP | DPAD.DOWN)) === (DPAD.UP | DPAD.DOWN)) {
        errors.push({
          file,
          line: 1,
          type: 'SOCD_UD',
          step: stepNumber,
          message: `${context} Step #${stepNumber}: Up + Down gleichzeitig aktiv (dpad=${d}).`,
        });
      }
    }

    // 3) Text-Arrays (z. B. Makros/banks.json: inputs: ["F", "B4"])
    for (const field of ['inputs', 'buttons', 'keys', 'directions']) {
      if (Array.isArray(step[field])) {
        const tokens = new Set(
          step[field]
            .filter((x) => typeof x === 'string')
            .map((x) => x.trim().toUpperCase())
        );
        if (hasAny(tokens, TOKENS_LEFT) && hasAny(tokens, TOKENS_RIGHT)) {
          errors.push({
            file,
            line: 1,
            type: 'SOCD_LR',
            step: stepNumber,
            message: `${context} Step #${stepNumber} (${field}): Gegensaetzliche Horizontal-Richtungen gleichzeitig aktiv (${JSON.stringify(step[field])}).`,
          });
        }
        if (hasAny(tokens, TOKENS_UP) && hasAny(tokens, TOKENS_DOWN)) {
          errors.push({
            file,
            line: 1,
            type: 'SOCD_UD',
            step: stepNumber,
            message: `${context} Step #${stepNumber} (${field}): Gegensaetzliche Vertikal-Richtungen gleichzeitig aktiv (${JSON.stringify(step[field])}).`,
          });
        }
      }
    }

    return errors;
  }

  /**
   * Optionaler Auto-Fix-Helfer fuers Studio: bereinigt SOCD-Konflikte in einem Step.
   * mode: 'neutral' (Standard) oder 'up-priority'
   */
  function sanitizeStepSocd(step, mode = 'neutral') {
    if (!step || typeof step !== 'object' || !isInt(step.buttonMask)) return step;
    let mask = step.buttonMask;
    if ((mask & (MASK.DL | MASK.DR)) === (MASK.DL | MASK.DR)) {
      mask &= ~(MASK.DL | MASK.DR);
    }
    if ((mask & (MASK.DU | MASK.DD)) === (MASK.DU | MASK.DD)) {
      mask = mode === 'up-priority' ? (mask & ~MASK.DD) : (mask & ~(MASK.DU | MASK.DD));
    }
    return Object.assign({}, step, { buttonMask: mask });
  }

  /**
   * Prueft ein geparstes GP2040-CE Makro-Objekt oder -Array rekursiv.
   */
  function validateData(data, options = {}) {
    const file = options.file || '<studio>';
    const errors = [];
    let stepsChecked = 0;

    function walk(node, ctx) {
      if (!node || typeof node !== 'object') return;

      if (Array.isArray(node)) {
        node.forEach((item, idx) => {
          if (item && typeof item === 'object' && !Array.isArray(item)) {
            if ('macroInputs' in item || 'steps' in item || 'macroList' in item || 'slots' in item) {
              const lbl = item.macroLabel || item.label || item.name;
              walk(item, lbl ? `${ctx} #${idx + 1} (${lbl})` : `${ctx} #${idx + 1}`);
            } else if ('buttonMask' in item || 'dpad' in item || 'inputs' in item || 'buttons' in item) {
              errors.push(...checkStepSocd(item, ctx, idx + 1, file));
              stepsChecked++;
            }
          }
        });
        return;
      }

      // 1) *_MacroBlock.json -> { macro: { macroList: [...] } }
      if (node.macro && typeof node.macro === 'object') {
        walk(node.macro, 'macro');
        return;
      }

      // 2) Vollstaendiges GP2040-CE Config-Backup -> { macroOptions: { macroList: [...] } }
      if (node.macroOptions && typeof node.macroOptions === 'object') {
        walk(node.macroOptions, 'macroOptions');
        return;
      }

      // 3) Makros/banks.json -> { banks: [ { name, slots: [ { label, steps: [...] } ] } ] }
      if (Array.isArray(node.banks)) {
        node.banks.forEach((bank, bIdx) => {
          const bName = bank && bank.name ? `Bank ${bank.id ?? bIdx + 1} (${bank.name})` : `Bank ${bIdx + 1}`;
          if (bank && Array.isArray(bank.slots)) {
            bank.slots.forEach((slot, sIdx) => {
              const sName = slot && slot.label ? `${bName} / Slot ${sIdx + 1} (${slot.label})` : `${bName} / Slot ${sIdx + 1}`;
              if (slot && Array.isArray(slot.steps)) {
                slot.steps.forEach((step, stIdx) => {
                  errors.push(...checkStepSocd(step, sName, stIdx + 1, file));
                  stepsChecked++;
                });
              }
            });
          }
        });
        return;
      }

      // 4) Multi-Slot-Liste -> { macroList: [...] } oder { macros: [...] }
      for (const listKey of ['macroList', 'macros']) {
        if (Array.isArray(node[listKey])) {
          node[listKey].forEach((macro, idx) => {
            const lbl = macro && macro.macroLabel ? ` (${macro.macroLabel})` : '';
            walk(macro, `Slot ${idx + 1}${lbl}`);
          });
          return;
        }
      }

      // 5) Einzelnes Makro-Objekt -> { macroInputs: [...] } / { steps: [...] }
      for (const stepsKey of ['macroInputs', 'steps', 'inputs']) {
        if (Array.isArray(node[stepsKey])) {
          node[stepsKey].forEach((step, idx) => {
            errors.push(...checkStepSocd(step, ctx, idx + 1, file));
            stepsChecked++;
          });
          return;
        }
      }

      // 6) Einzelner Step auf oberster Ebene
      if ('buttonMask' in node || 'dpad' in node) {
        errors.push(...checkStepSocd(node, ctx, 1, file));
        stepsChecked++;
      }
    }

    walk(data, options.context || 'Root');
    return {
      ok: errors.length === 0,
      stepsChecked,
      errors,
    };
  }

  /**
   * Prueft rohen JSON-Text auf UTF-8 BOM, kaputte Syntax, doppelte Keys und SOCD.
   */
  function validateJsonText(jsonText, options = {}) {
    const file = options.file || '<studio>';
    const checkSocd = options.checkSocd !== false;
    const errors = [];

    if (typeof jsonText !== 'string') {
      return {
        ok: false,
        stepsChecked: 0,
        data: null,
        errors: [{ file, line: 1, type: 'JSON_SYNTAX', message: 'Eingabe ist kein Text.' }],
      };
    }

    let cleanText = jsonText;
    if (cleanText.charCodeAt(0) === 0xfeff) {
      errors.push({
        file,
        line: 1,
        type: 'UTF8_BOM',
        message: 'Datei enthaelt UTF-8 BOM (bitte als UTF-8 ohne BOM speichern).',
      });
      cleanText = cleanText.slice(1);
    }

    let data;
    try {
      data = JSON.parse(cleanText);
    } catch (err) {
      const loc = parseJsonErrorLocation(cleanText, err);
      errors.push({
        file,
        line: loc.line,
        type: 'JSON_SYNTAX',
        message: `Kaputte JSON-Syntax (Zeile ${loc.line}, Spalte ${loc.col}): ${err.message}`,
      });
      return { ok: false, stepsChecked: 0, data: null, errors };
    }

    errors.push(...findDuplicateKeys(cleanText, file));

    let stepsChecked = 0;
    if (checkSocd) {
      const socdResult = validateData(data, { file, context: options.context });
      stepsChecked = socdResult.stepsChecked;
      errors.push(...socdResult.errors);
    }

    return {
      ok: errors.length === 0,
      stepsChecked,
      data,
      errors,
    };
  }

  const api = {
    MASK,
    DPAD,
    checkStepSocd,
    sanitizeStepSocd,
    validateData,
    validateJsonText,
  };

  // -------------------------------------------------------------------------
  // Node.js / GitHub Actions CLI-Modus (startet nur bei direktem Aufruf)
  // -------------------------------------------------------------------------
  if (typeof require === 'function' && typeof module !== 'undefined' && require.main === module) {
    const fs = require('fs');
    const path = require('path');

    const args = process.argv.slice(2);
    let macrosDir = 'Makros';
    let allJson = false;

    for (let i = 0; i < args.length; i++) {
      if (args[i] === '--macros-dir' && args[i + 1]) {
        macrosDir = args[++i];
      } else if (args[i] === '--all-json') {
        allJson = true;
      }
    }

    const skipDirs = new Set(['.git', 'node_modules', 'build', 'dist', '.pio', 'lib']);
    const rootDir = process.cwd();
    const macrosAbs = path.resolve(rootDir, macrosDir);
    const jsonFiles = [];

    function scanDir(dir) {
      if (!fs.existsSync(dir)) return;
      for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        if (entry.isDirectory()) {
          if (!skipDirs.has(entry.name)) scanDir(path.join(dir, entry.name));
        } else if (entry.isFile() && entry.name.toLowerCase().endsWith('.json')) {
          jsonFiles.push(path.join(dir, entry.name));
        }
      }
    }

    scanDir(allJson ? rootDir : macrosAbs);
    jsonFiles.sort();

    const allErrors = [];
    let totalSteps = 0;

    for (const absPath of jsonFiles) {
      const relPath = path.relative(rootDir, absPath).split(path.sep).join('/');
      const inMacros = absPath === macrosAbs || absPath.startsWith(macrosAbs + path.sep);
      let content;
      try {
        content = fs.readFileSync(absPath, 'utf8');
      } catch (err) {
        allErrors.push({
          file: relPath,
          line: 1,
          type: 'IO_ERROR',
          message: `Datei konnte nicht gelesen werden: ${err.message}`,
        });
        continue;
      }

      const res = validateJsonText(content, { file: relPath, checkSocd: inMacros });
      totalSteps += res.stepsChecked;
      allErrors.push(...res.errors);
    }

    for (const err of allErrors) {
      console.log(`::error file=${err.file},line=${err.line || 1},title=${err.type}::${err.message}`);
    }

    const summaryLines = [
      '### GP2040-CE JSON & SOCD Check (`tools/macro-validator.js`)',
      `- **Gepruefte JSON-Dateien:** ${jsonFiles.length}`,
      `- **Gepruefte Makro-Steps:** ${totalSteps}`,
      `- **Gefundene Fehler:** ${allErrors.length}`,
    ];

    if (allErrors.length > 0) {
      summaryLines.push('', '| Datei | Typ | Details |', '| :--- | :--- | :--- |');
      for (const err of allErrors.slice(0, 50)) {
        summaryLines.push(`| \`${err.file}\` | \`${err.type}\` | ${String(err.message).replace(/\|/g, '\\|')} |`);
      }
      if (allErrors.length > 50) {
        summaryLines.push(`\n*... und ${allErrors.length - 50} weitere Fehler im Log.*`);
      }
    }

    const summary = summaryLines.join('\n');
    console.log('\n' + summary);

    if (process.env.GITHUB_STEP_SUMMARY) {
      fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, '\n' + summary + '\n', 'utf8');
    }

    process.exit(allErrors.length > 0 ? 1 : 0);
  }

  return api;
});
