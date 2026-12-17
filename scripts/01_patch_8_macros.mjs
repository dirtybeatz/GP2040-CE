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
    const trailingWsMatch = rawBlock.match(/(\s*)$/);
    const trailingWs = trailingWsMatch ? trailingWsMatch[1] : '\n';
    const block = rawBlock.slice(0, rawBlock.length - trailingWs.length);
    const body = block.slice(afterColonPos - start).trim();
    const indent = (block.match(/^([ \t]*)/) || ['', ''])[1];

    let replacement;
    if (!body) {
      replacement = `${block}\n${indent}case GpioAction::BUTTON_PRESS_MACRO_7:\n${indent}case GpioAction::BUTTON_PRESS_MACRO_8:${trailingWs}`;
    } else {
      const block7 = block
        .replace(/BUTTON_PRESS_MACRO_6/g, 'BUTTON_PRESS_MACRO_7')
        .replace(/\[5\]/g, '[6]')
        .replace(/\(\s*5\s*\)/g, '(6)')
        .replace(/=\s*5\s*;/g, '= 6;')
        .replace(/(<<\s*)5\b/g, (_, p1) => `${p1}6`)
        .replace(/(return\s+)5\s*;/g, (_, p1) => `${p1}6;`);
      const block8 = block
        .replace(/BUTTON_PRESS_MACRO_6/g, 'BUTTON_PRESS_MACRO_8')
        .replace(/\[5\]/g, '[7]')
        .replace(/\(\s*5\s*\)/g, '(7)')
        .replace(/=\s*5\s*;/g, '= 7;')
        .replace(/(<<\s*)5\b/g, (_, p1) => `${p1}7`)
        .replace(/(return\s+)5\s*;/g, (_, p1) => `${p1}7;`);
      replacement = `${block}\n${block7}\n${block8}${trailingWs}`;
    }

    out += src.slice(lastIndex, start) + replacement;
    lastIndex = i;
    re.lastIndex = i;
  }

  out += src.slice(lastIndex);
  return out;
}

// 1. C++ Makro-Limit, macroPinMasks-Array (und optional Input-Limit)
patchFile(
  'headers/addons/input_macro.h',
  (content) => {
    let out = content.replace(
      /#define\s+MAX_MACRO_LIMIT\s+\d+/,
      `#define MAX_MACRO_LIMIT ${TARGET_MACROS}`
    );
    out = out.replace(
      /(\b\w*macro\w*\s*)\[\s*6\s*\]/gi,
      (_, p1) => `${p1}[${TARGET_MACROS}]`
    );
    if (TARGET_INPUTS && Number.isInteger(TARGET_INPUTS) && TARGET_INPUTS > 0) {
      out = out.replace(
        /#define\s+MAX_MACRO_INPUT_LIMIT\s+\d+/,
        `#define MAX_MACRO_INPUT_LIMIT ${TARGET_INPUTS}`
      );
    }
    return out;
  },
  {
    required: true,
    verify: (c) =>
      new RegExp(`#define\\s+MAX_MACRO_LIMIT\\s+${TARGET_MACROS}\\b`).test(c) &&
      !/\bmacroPinMasks\s*\[\s*6\s*\]/.test(c),
  }
);

// 2. Protobuf Nanopb max_count (config.options ODER inline in config.proto)
let patchedProtoLimit = false;

if (fs.existsSync('proto/config.options')) {
  patchedProtoLimit = patchFile(
    'proto/config.options',
    (content) => {
      let out = content.replace(
        /(MacroOptions\.macroList\s+max_count\s*:\s*)\d+/,
        (_, p1) => `${p1}${TARGET_MACROS}`
      );
      if (TARGET_INPUTS && Number.isInteger(TARGET_INPUTS) && TARGET_INPUTS > 0) {
        out = out.replace(
          /(Macro\.macroInputs\s+max_count\s*:\s*)\d+/,
          (_, p1) => `${p1}${TARGET_INPUTS}`
        );
      }
      return out;
    },
    {
      required: false,
      verify: (c) =>
        new RegExp(`MacroOptions\\.macroList\\s+max_count\\s*:\\s*${TARGET_MACROS}\\b`).test(c),
    }
  );
}

if (!patchedProtoLimit && fs.existsSync('proto/config.proto')) {
  patchedProtoLimit = patchFile(
    'proto/config.proto',
    (content) => {
      let out = content.replace(
        /(macroList\s*=\s*\d+\s*\[[^\]]*max_count\s*=\s*)\d+/,
        (_, p1) => `${p1}${TARGET_MACROS}`
      );
      if (TARGET_INPUTS && Number.isInteger(TARGET_INPUTS) && TARGET_INPUTS > 0) {
        out = out.replace(
          /(macroInputs\s*=\s*\d+\s*\[[^\]]*max_count\s*=\s*)\d+/,
          (_, p1) => `${p1}${TARGET_INPUTS}`
        );
      }
      return out;
    },
    {
      required: false,
      verify: (c) =>
        new RegExp(`macroList\\s*=\\s*\\d+\\s*\\[[^\\]]*max_count\\s*=\\s*${TARGET_MACROS}\\b`).test(c),
    }
  );
}

if (!patchedProtoLimit) {
  throw new Error(
    'Konnte macroList max_count weder in proto/config.options noch in proto/config.proto patchen!'
  );
}

// 3. GpioAction Enum erweitern
let macro7Id = null;
let macro8Id = null;

patchFile(
  'proto/enums.proto',
  (content) => {
    const enumMatch = content.match(/enum\s+GpioAction\s*\{([\s\S]*?)\}/);
    if (!enumMatch) throw new Error('enum GpioAction in proto/enums.proto nicht gefunden!');

    const enumBlock = enumMatch[0];
    const enumBody = enumMatch[1];

    if (enumBody.includes('BUTTON_PRESS_MACRO_7') && enumBody.includes('BUTTON_PRESS_MACRO_8')) {
      const m7 = enumBody.match(/BUTTON_PRESS_MACRO_7\s*=\s*(\d+)/);
      const m8 = enumBody.match(/BUTTON_PRESS_MACRO_8\s*=\s*(\d+)/);
      macro7Id = Number(m7[1]);
      macro8Id = Number(m8[1]);
      return content;
    }

    const ids = [...enumBody.matchAll(/=\s*(\d+)\s*(?:\[[^\]]*\]\s*)?;/g)].map((m) =>
      Number(m[1])
    );
    const maxId = Math.max(...ids);
    macro7Id = maxId + 1;
    macro8Id = maxId + 2;

    console.log(`[INFO] Ermittelte GpioAction IDs -> MACRO_7=${macro7Id}, MACRO_8=${macro8Id}`);

    const updatedBlock = enumBlock.replace(
      /\}\s*$/,
      `    BUTTON_PRESS_MACRO_7 = ${macro7Id};\n    BUTTON_PRESS_MACRO_8 = ${macro8Id};\n}`
    );

    return content.replace(enumBlock, updatedBlock);
  },
  {
    required: true,
    verify: (c) => c.includes('BUTTON_PRESS_MACRO_7') && c.includes('BUTTON_PRESS_MACRO_8'),
  }
);

// 4. src/addons/input_macro.cpp sicher erweitern (setup() + reinit() fuer alle Pin-Profile)
patchFile(
  'src/addons/input_macro.cpp',
  (content) => {
    let updated = content;

    updated = updated.replace(
      /(\bGpioAction\s+\w+\s*)\[\s*6\s*\]/g,
      (_, p1) => `${p1}[${TARGET_MACROS}]`
    );

    updated = updated.replace(
      /(case\s+GpioAction::BUTTON_PRESS_MACRO_5\s*:[ \t]*\r?\n([ \t]*)case\s+GpioAction::BUTTON_PRESS_MACRO_6\s*:)(?!\s*case\s+GpioAction::BUTTON_PRESS_MACRO_7)/g,
      (_, full, indent) =>
        `${full}\n${indent}case GpioAction::BUTTON_PRESS_MACRO_7:\n${indent}case GpioAction::BUTTON_PRESS_MACRO_8:`
    );

    updated = expandMacro6Cases(updated);

    if (!updated.includes('BUTTON_PRESS_MACRO_7')) {
      if (/<=\s*GpioAction::BUTTON_PRESS_MACRO_6\b/.test(updated)) {
        updated = updated.replace(
          /(<=\s*GpioAction::BUTTON_PRESS_MACRO_)6\b/g,
          (_, p1) => `${p1}${TARGET_MACROS}`
        );
      } else {
        updated = updated.replace(
          /(GpioAction::BUTTON_PRESS_MACRO_6)/g,
          '$1,\n        GpioAction::BUTTON_PRESS_MACRO_7,\n        GpioAction::BUTTON_PRESS_MACRO_8'
        );
      }
    }

    return updated;
  },
  {
    required: true,
    verify: (c) => c.includes('BUTTON_PRESS_MACRO_7') && c.includes('BUTTON_PRESS_MACRO_8'),
  }
);

// 5. Weitere C++-Fundstellen in src/ und headers/ (inkl. config_utils.cpp & webconfig.cpp)
for (const file of [...walk('src'), ...walk('headers')]) {
  if (file.endsWith('input_macro.cpp') || file.endsWith('input_macro.h')) continue;
  const text = fs.readFileSync(file, 'utf8');
  if (!text.includes('BUTTON_PRESS_MACRO_6')) continue;

  patchFile(file, (content) => {
    if (content.includes('BUTTON_PRESS_MACRO_7') || content.includes('BUTTON_PRESS_MACRO_8')) {
      return content;
    }
    let out = content;

    out = out.replace(
      /(\bGpioAction\s+\w+\s*)\[\s*6\s*\]/g,
      (_, p1) => `${p1}[${TARGET_MACROS}]`
    );

    out = out.replace(
      /([ \t]*case\s+GpioAction::BUTTON_PRESS_MACRO_6\s*:)/g,
      (match) => {
        const indent = match.match(/^([ \t]*)/)[1];
        return `${match}\n${indent}case GpioAction::BUTTON_PRESS_MACRO_7:\n${indent}case GpioAction::BUTTON_PRESS_MACRO_8:`;
      }
    );

    out = out.replace(
      /([ \t]*\{\s*GpioAction::BUTTON_PRESS_MACRO_6\s*,\s*([^}\n]*?)\s*\})(,?)/g,
      (_, entry, secondArg, comma) => {
        const entry7 = entry
          .replace(/BUTTON_PRESS_MACRO_6/g, 'BUTTON_PRESS_MACRO_7')
          .replace(secondArg, secondArg.replace(/6/g, '7'));
        const entry8 = entry
          .replace(/BUTTON_PRESS_MACRO_6/g, 'BUTTON_PRESS_MACRO_8')
          .replace(secondArg, secondArg.replace(/6/g, '8'));
        return `${entry},\n${entry7},\n${entry8}${comma}`;
      }
    );

    out = out.replace(
      /(<=\s*GpioAction::BUTTON_PRESS_MACRO_)6\b/g,
      (_, p1) => `${p1}${TARGET_MACROS}`
    );

    if (!out.includes('BUTTON_PRESS_MACRO_7') && !out.includes('BUTTON_PRESS_MACRO_8')) {
      out = out.replace(
        /([ \t]*)(GpioAction::BUTTON_PRESS_MACRO_6)(,?)/g,
        (_, indent, ref, comma) =>
          `${indent}${ref},\n${indent}GpioAction::BUTTON_PRESS_MACRO_7,\n${indent}GpioAction::BUTTON_PRESS_MACRO_8${comma}`
      );
    }

    return out;
  });
}

// 6. Web-UI patchen (Locales, TS-Enums, Makro-Limits)
const webFiles = walk('www/src');
let patchedMacroLimitCount = 0;
let patchedGpioActionFiles = 0;

for (const file of webFiles) {
  if (!/\.(ts|tsx|js|jsx|json)$/.test(file)) continue;
  const original = fs.readFileSync(file, 'utf8');
  let updated = original;

  const isMacroFile =
    /macro/i.test(file) ||
    /MAX_MACRO_|MACRO_LIMIT|macroList|macroInputs/.test(updated);

  if (isMacroFile) {
    const before = updated;
    updated = updated
      .replace(/((?:MAX_MACRO_LIMIT|MAX_MACROS|MACRO_LIMIT)\s*=\s*)\d+/g, (_, p1) => `${p1}${TARGET_MACROS}`)
      .replace(/(macroList\.length\s*<\s*)6\b/g, (_, p1) => `${p1}${TARGET_MACROS}`)
      .replace(/(macroList\.length\s*>=\s*)6\b/g, (_, p1) => `${p1}${TARGET_MACROS}`)
      .replace(/(macroList\.length\s*===?\s*)6\b/g, (_, p1) => `${p1}${TARGET_MACROS}`);

    if (TARGET_INPUTS && Number.isInteger(TARGET_INPUTS) && TARGET_INPUTS > 0) {
      updated = updated
        .replace(/((?:MAX_MACRO_INPUT_LIMIT|MAX_MACRO_INPUTS|MACRO_INPUT_LIMIT|MACRO_INPUTS_MAX)\s*=\s*)\d+/g, (_, p1) => `${p1}${TARGET_INPUTS}`)
        .replace(/(macroInputs\.length\s*<\s*)30\b/g, (_, p1) => `${p1}${TARGET_INPUTS}`)
        .replace(/(macroInputs\.length\s*>=\s*)30\b/g, (_, p1) => `${p1}${TARGET_INPUTS}`)
        .replace(/(macroInputs\.length\s*===?\s*)30\b/g, (_, p1) => `${p1}${TARGET_INPUTS}`);
    }

    if (updated !== before) patchedMacroLimitCount++;
  }

  if (
    updated.includes('BUTTON_PRESS_MACRO_6') &&
    !updated.includes('BUTTON_PRESS_MACRO_7')
  ) {
    const before = updated;

    if (/BUTTON_PRESS_MACRO_6\s*=\s*\d+/.test(updated)) {
      updated = updated.replace(
        /([ \t]*)BUTTON_PRESS_MACRO_6(\s*=\s*\d+)(,?)/g,
        (_, indent, val, comma) =>
          `${indent}BUTTON_PRESS_MACRO_6${val},\n${indent}BUTTON_PRESS_MACRO_7 = ${macro7Id},\n${indent}BUTTON_PRESS_MACRO_8 = ${macro8Id}${comma}`
      );
    }

    if (updated === before && /BUTTON_PRESS_MACRO_6['"]?\s*:\s*\d+/.test(updated)) {
      updated = updated.replace(
        /([ \t]*)(['"]?)BUTTON_PRESS_MACRO_6\2(\s*:\s*\d+)(,?)/g,
        (_, indent, q, val, comma) =>
          `${indent}${q}BUTTON_PRESS_MACRO_6${q}${val},\n${indent}${q}BUTTON_PRESS_MACRO_7${q}: ${macro7Id},\n${indent}${q}BUTTON_PRESS_MACRO_8${q}: ${macro8Id}${comma}`
      );
    }

    if (/BUTTON_PRESS_MACRO_6['"]?\s*:\s*['"][^'"]+['"]/.test(updated)) {
      updated = updated.replace(
        /([ \t]*)(['"]?)BUTTON_PRESS_MACRO_6\2(\s*:\s*)(['"])([^'"]*?)6([^'"]*?)\4(,?)/g,
        (_, indent, kq, colon, vq, prefix, suffix, comma) =>
          `${indent}${kq}BUTTON_PRESS_MACRO_6${kq}${colon}${vq}${prefix}6${suffix}${vq},\n${indent}${kq}BUTTON_PRESS_MACRO_7${kq}${colon}${vq}${prefix}7${suffix}${vq},\n${indent}${kq}BUTTON_PRESS_MACRO_8${kq}${colon}${vq}${prefix}8${suffix}${vq}${comma}`
      );
    }

    if (
      updated === before &&
      /BUTTON_PRESS_MACRO_6(?![\w'":=])/.test(updated) &&
      !updated.includes('BUTTON_PRESS_MACRO_7')
    ) {
      updated = updated.replace(
        /([ \t]*)([\w.]*BUTTON_PRESS_MACRO_6)(,?)/g,
        (_, indent, ref, comma) => {
          const ref7 = ref.replace('MACRO_6', 'MACRO_7');
          const ref8 = ref.replace('MACRO_6', 'MACRO_8');
          return `${indent}${ref},\n${indent}${ref7},\n${indent}${ref8}${comma}`;
        }
      );
    }

    if (updated !== before) patchedGpioActionFiles++;
  }

  if (updated !== original) {
    fs.writeFileSync(file, updated, 'utf8');
    console.log(`[OK] Web-UI gepatcht: ${file}`);
  }
}

console.log(
  `[FERTIG] Patch 01 abgeschlossen (IDs ${macro7Id} & ${macro8Id}, ${patchedMacroLimitCount} Limit-Dateien, ${patchedGpioActionFiles} GpioAction-Dateien).`
);
