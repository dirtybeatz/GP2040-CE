import fs from 'fs';

const MIN_WEBCONFIG_BUFFER = Number(process.env.MIN_WEBCONFIG_BUFFER || 32768);
const webconfigCandidates = ['src/webconfig.cpp', 'src/configs/webconfig.cpp'];

let foundAny = false;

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

  // b) HTTP-POST/JSON-Groessenkonstanten anheben
  out = out.replace(
    /(#define\s+(?:LWIP_HTTPD_POST_MAX_PAYLOAD_LEN|HTTP_POST_PAYLOAD_SIZE|POST_BUFFER_SIZE|MAX_JSON_BUFFER_SIZE|DOC_SIZE)\s+)(\d+)/g,
    (full, prefix, sizeStr) => {
      const n = Number(sizeStr);
      if (n >= 2048 && n < MIN_WEBCONFIG_BUFFER) {
        console.log(`[INFO] ${wcPath}: ${prefix.trim()} ${n} -> ${MIN_WEBCONFIG_BUFFER}`);
        return `${prefix}${MIN_WEBCONFIG_BUFFER}`;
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
    console.log(`[INFO] Keine Aenderungen noetig in: ${wcPath}`);
  }
}

if (!foundAny) {
  throw new Error('Keine webconfig.cpp unter src/webconfig.cpp oder src/configs/webconfig.cpp gefunden!');
}

console.log(`[FERTIG] Patch 02 abgeschlossen (Mindestpuffer: ${MIN_WEBCONFIG_BUFFER} Bytes).`);
