import fs from 'fs';

const MIN_WEBCONFIG_BUFFER = Number(process.env.MIN_WEBCONFIG_BUFFER || 32768);
const webconfigCandidates = ['src/webconfig.cpp', 'src/configs/webconfig.cpp'];

function evalSimpleSizeExpr(raw) {
  const clean = String(raw || '').replace(/\s+/g, '').replace(/^\(+|\)+$/g, '');
  if (/^\d+$/.test(clean)) return Number(clean);
  const mul = clean.match(/^(\d+)\*(\d+)$/);
  if (mul) return Number(mul[1]) * Number(mul[2]);
  const shl = clean.match(/^(\d+)<<(\d+)$/);
  if (shl) return Number(shl[1]) * (2 ** Number(shl[2]));
  return NaN;
}

let foundAny = false;
let patchedPayloadDefine = false;

for (const wcPath of webconfigCandidates) {
  if (!fs.existsSync(wcPath)) continue;
  foundAny = true;

  const original = fs.readFileSync(wcPath, 'utf8');
  let out = original;

  // a) Heap-allozierte DynamicJsonDocument-Groessen anheben (Stack bleibt unberuehrt)
  out = out.replace(
    /\bDynamicJsonDocument\s+(\w+)\s*\(\s*(\d+)\s*\)/g,
    (full, varName, sizeStr) => {
      const n = Number(sizeStr);
      if (n >= 2048 && n < MIN_WEBCONFIG_BUFFER) {
        console.log(`[INFO] ${wcPath}: DynamicJsonDocument ${varName}(${n}) -> ${MIN_WEBCONFIG_BUFFER}`);
        return `DynamicJsonDocument ${varName}(${MIN_WEBCONFIG_BUFFER})`;
      }
      return full;
    }
  );

  // b) HTTP-POST/JSON-Groessenkonstanten anheben (inkl. Ausdruecke wie (1024 * 16))
  out = out.replace(
    /(#define\s+(?:LWIP_HTTPD_POST_MAX_PAYLOAD_LEN|HTTP_POST_PAYLOAD_SIZE|POST_BUFFER_SIZE|MAX_JSON_BUFFER_SIZE|DOC_SIZE)\s+)([^\r\n/]+)/g,
    (full, prefix, exprRaw) => {
      const trimmed = exprRaw.trim();
      const n = evalSimpleSizeExpr(trimmed);
      if (Number.isFinite(n) && n >= 2048) {
        if (n < MIN_WEBCONFIG_BUFFER) {
console.log(`[INFO] ${wcPath}: ${prefix.trim()} ${trimmed} (${n}) -> ${MIN_WEBCONFIG_BUFFER}`);
if (prefix.includes('LWIP_HTTPD_POST_MAX_PAYLOAD_LEN')) patchedPayloadDefine = true;
const trail = exprRaw.match(/(\s*)$/)[1] || '';
return `${prefix}${MIN_WEBCONFIG_BUFFER}${trail}`;
        }
        if (prefix.includes('LWIP_HTTPD_POST_MAX_PAYLOAD_LEN')) patchedPayloadDefine = true;
      }
      return full;
    }
  );

  // c) Eventuelle hartcodierte 6er-Limits fuer macroList_count absichern
  out = out.replace(
    /(macroOptions\.macroList_count\s*=\s*)6\b/g,
    (_, p1) => `${p1}MAX_MACRO_LIMIT`
  );

  if (out !== original) {
    fs.writeFileSync(wcPath, out, 'utf8');
    console.log(`[OK] WebConfig-Puffer gepatcht: ${wcPath}`);
  } else {
    console.log(`[INFO] Bereits im Zielzustand: ${wcPath}`);
  }
}

if (!foundAny) {
  throw new Error('Keine webconfig.cpp unter src/webconfig.cpp oder src/configs/webconfig.cpp gefunden!');
}
if (!patchedPayloadDefine) {
  throw new Error(`LWIP_HTTPD_POST_MAX_PAYLOAD_LEN konnte nicht auf >= ${MIN_WEBCONFIG_BUFFER} Bytes angehoben werden!`);
}

console.log(`[FERTIG] Patch 02 abgeschlossen (Mindestpuffer: ${MIN_WEBCONFIG_BUFFER} Bytes).`);
