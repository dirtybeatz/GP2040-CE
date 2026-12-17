/**
 * gp2040-macro-api.js
 * ---------------------------------------------------------------------------
 * Eigenstaendiges Drop-in JS-Modul fuer GP2040-CE Browser-Tools (tools/)
 *
 * Features:
 * - Direkte Kommunikation mit /api/getMacroAddonOptions und /api/setMacroAddonOptions
 * - Live-GET + gezielter Merge + kompaktes POST (ohne Whitespace fuer kleine lwIP-Buffer)
 * - Vollstaendiger Erhalt unbekannter Top-Level-, Slot- und Step-Felder
 * - Selektives Ueberschreiben (N Slots) und Einzel-Slot-Push
 * - Diff-Vorschau (Alt vs. Neu pro Slot inkl. Step-Diff, Frame-Summen & Payload-Groesse)
 * - Optionaler onBeforePush-Hook (z. B. fuer Bestaetigungs-Modal) & Dry-Run-Modus
 * - 60-FPS-Frame-Helfer (16.666 us/Frame) und P1 <-> P2 Spiegelung (LEFT <-> RIGHT)
 * - Funktioniert per <script src="./gp2040-macro-api.js"> (auch lokal via file://),
 *   auf http://192.168.7.1, GitHub Pages sowie in Node.js/CommonJS.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.GP2040MacroAPI = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const FRAME_US_60 = 16666;

  const MACRO_TYPE_LABELS = {
    1: 'Press (Einmal)',
    2: 'Hold Repeat',
    3: 'Toggle'
  };

  // Standard GP2040-CE Button-Bitmasks (headers/gamepad/GamepadState.h: B1..A4 = 0..15, DU..DR = 16..19)
  const BUTTON_MASKS = [
    { bit: 1 << 0,  name: 'B1' },
    { bit: 1 << 1,  name: 'B2' },
    { bit: 1 << 2,  name: 'B3' },
    { bit: 1 << 3,  name: 'B4' },
    { bit: 1 << 4,  name: 'L1' },
    { bit: 1 << 5,  name: 'R1' },
    { bit: 1 << 6,  name: 'L2' },
    { bit: 1 << 7,  name: 'R2' },
    { bit: 1 << 8,  name: 'S1' },
    { bit: 1 << 9,  name: 'S2' },
    { bit: 1 << 10, name: 'L3' },
    { bit: 1 << 11, name: 'R3' },
    { bit: 1 << 12, name: 'A1' },
    { bit: 1 << 13, name: 'A2' },
    { bit: 1 << 14, name: 'A3' },
    { bit: 1 << 15, name: 'A4' },
    { bit: 1 << 16, name: 'UP' },
    { bit: 1 << 17, name: 'DOWN' },
    { bit: 1 << 18, name: 'LEFT' },
    { bit: 1 << 19, name: 'RIGHT' }
  ];

  const MASK_LEFT = 1 << 18;
  const MASK_RIGHT = 1 << 19;

  function deepClone(obj) {
    if (obj === null || typeof obj !== 'object') return obj;
    if (typeof structuredClone === 'function') {
      try {
        return structuredClone(obj);
      } catch (_) {
        // Fallback auf JSON-Klon
      }
    }
    return JSON.parse(JSON.stringify(obj));
  }

  function byteLength(str) {
    if (typeof TextEncoder !== 'undefined') {
      return new TextEncoder().encode(str).length;
    }
    if (typeof Buffer !== 'undefined') {
      return Buffer.byteLength(str, 'utf8');
    }
    return unescape(encodeURIComponent(str)).length;
  }

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function normalizeStep(step) {
    const safe = step && typeof step === 'object' ? { ...step } : {};
    return {
      ...safe,
      buttonMask: (Number(safe.buttonMask) || 0) >>> 0,
      duration: Math.max(0, Math.round(Number(safe.duration) || 0)),
      waitDuration: Math.max(0, Math.round(Number(safe.waitDuration) || 0))
    };
  }

  function summarizeSlot(slot) {
    const inputs = Array.isArray(slot && slot.macroInputs) ? slot.macroInputs : [];
    let totalUs = 0;
    for (let i = 0; i < inputs.length; i++) {
      totalUs += Math.max(0, Number(inputs[i].duration) || 0);
      totalUs += Math.max(0, Number(inputs[i].waitDuration) || 0);
    }
    return {
      macroLabel: (slot && typeof slot.macroLabel === 'string') ? slot.macroLabel : '',
      enabled: Boolean(slot && slot.enabled),
      exclusive: Boolean(slot && slot.exclusive),
      interruptible: Boolean(slot && slot.interruptible),
      showFrames: Boolean(slot && slot.showFrames),
      macroType: Number(slot && slot.macroType) || 1,
      useMacroTriggerButton: Boolean(slot && slot.useMacroTriggerButton),
      macroTriggerPin: slot && slot.macroTriggerPin !== undefined ? slot.macroTriggerPin : -1,
      macroTriggerButton: slot && slot.macroTriggerButton !== undefined ? slot.macroTriggerButton : 0,
      stepCount: inputs.length,
      totalUs,
      totalFrames60: GP2040MacroAPI.usToFrames(totalUs)
    };
  }

  function compareSteps(beforeInputs, afterInputs) {
    const a = Array.isArray(beforeInputs) ? beforeInputs : [];
    const b = Array.isArray(afterInputs) ? afterInputs : [];
    const maxLen = Math.max(a.length, b.length);
    const diffs = [];

    for (let i = 0; i < maxLen; i++) {
      const prev = a[i] ? normalizeStep(a[i]) : null;
      const next = b[i] ? normalizeStep(b[i]) : null;

      if (!prev && next) {
        diffs.push({ stepIndex: i, type: 'added', before: null, after: next });
      } else if (prev && !next) {
        diffs.push({ stepIndex: i, type: 'removed', before: prev, after: null });
      } else if (
        prev.buttonMask !== next.buttonMask ||
        prev.duration !== next.duration ||
        prev.waitDuration !== next.waitDuration
      ) {
        diffs.push({ stepIndex: i, type: 'changed', before: prev, after: next });
      }
    }
    return diffs;
  }

  function compareSlotObjects(beforeSlot, afterSlot) {
    const beforeSum = summarizeSlot(beforeSlot);
    const afterSum = summarizeSlot(afterSlot);
    const fieldKeys = [
      'macroLabel',
      'enabled',
      'exclusive',
      'interruptible',
      'showFrames',
      'macroType',
      'useMacroTriggerButton',
      'macroTriggerPin',
      'macroTriggerButton'
    ];

    const fieldChanges = [];
    for (let i = 0; i < fieldKeys.length; i++) {
      const key = fieldKeys[i];
      if (beforeSum[key] !== afterSum[key]) {
        fieldChanges.push({
          field: key,
          before: beforeSum[key],
          after: afterSum[key]
        });
      }
    }

    const stepChanges = compareSteps(
      beforeSlot && beforeSlot.macroInputs,
      afterSlot && afterSlot.macroInputs
    );

    // Pruefen, ob sonstige/custom Keys im Slot geaendert wurden
    const knownSet = new Set(fieldKeys.concat(['macroInputs']));
    const extraKeys = new Set([
      ...Object.keys(beforeSlot || {}),
      ...Object.keys(afterSlot || {})
    ]);
    extraKeys.forEach(function (key) {
      if (knownSet.has(key)) return;
      const bVal = JSON.stringify(beforeSlot ? beforeSlot[key] : undefined);
      const aVal = JSON.stringify(afterSlot ? afterSlot[key] : undefined);
      if (bVal !== aVal) {
        fieldChanges.push({
          field: key,
          before: beforeSlot ? beforeSlot[key] : undefined,
          after: afterSlot ? afterSlot[key] : undefined
        });
      }
    });

    const isModified = fieldChanges.length > 0 || stepChanges.length > 0;
    return {
      status: isModified ? 'modified' : 'unchanged',
      before: beforeSum,
      after: afterSum,
      fieldChanges,
      stepChanges
    };
  }

  class GP2040MacroAPI {
    /**
     * @param {string|object} [optionsOrBaseUrl=''] Base-URL (z. B. '' fuer Same-Origin auf 192.168.7.1) oder Options-Objekt
     */
    constructor(optionsOrBaseUrl) {
      const opts = typeof optionsOrBaseUrl === 'string'
        ? { baseUrl: optionsOrBaseUrl }
        : (optionsOrBaseUrl || {});

      this.baseUrl = String(opts.baseUrl || '').trim().replace(/\/+$/, '');
      this.timeoutMs = Number(opts.timeoutMs) > 0 ? Number(opts.timeoutMs) : 8000;
      this.maxPayloadBytesWarn = Number(opts.maxPayloadBytesWarn) > 0 ? Number(opts.maxPayloadBytesWarn) : 16384;
      this.fetchImpl = opts.fetch || (typeof fetch === 'function' ? fetch.bind(globalThis) : null);
      this.inFlight = false;
      this.lastLiveData = null;
      this.lastLiveTimestamp = 0;
    }

    setBaseUrl(url) {
      this.baseUrl = String(url || '').trim().replace(/\/+$/, '');
    }

    setTimeoutMs(ms) {
      if (Number(ms) > 0) this.timeoutMs = Number(ms);
    }

    isBusy() {
      return this.inFlight;
    }

    async _request(path, options) {
      if (!this.fetchImpl) {
        throw new Error('Keine fetch-Implementierung verfuegbar.');
      }
      if (this.inFlight) {
        throw new Error('Ein API-Request laeuft bereits. Parallele Requests werden zum Schutz des Controllers blockiert.');
      }

      const opts = options || {};
      this.inFlight = true;
      const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
      const timer = controller
        ? setTimeout(function () { controller.abort(); }, this.timeoutMs)
        : null;

      try {
        const headers = Object.assign(
          { Accept: 'application/json' },
          opts.body ? { 'Content-Type': 'application/json' } : {},
          opts.headers || {}
        );

        const res = await this.fetchImpl(this.baseUrl + path, Object.assign({}, opts, {
          headers,
          signal: controller ? controller.signal : undefined
        }));

        const text = await res.text();
        if (!res.ok) {
          throw new Error('HTTP ' + res.status + ' bei ' + path + (text ? ': ' + text.slice(0, 200) : ''));
        }

        if (!text || !text.trim()) return {};
        try {
          return JSON.parse(text);
        } catch (parseErr) {
          throw new Error('Ungueltige JSON-Antwort von ' + path + ': ' + parseErr.message);
        }
      } catch (err) {
        if (err && err.name === 'AbortError') {
          throw new Error('Timeout (' + this.timeoutMs + ' ms) bei ' + path + ' – ist der Controller im Web-Configurator-Modus erreichbar?');
        }
        throw err;
      } finally {
        if (timer) clearTimeout(timer);
        this.inFlight = false;
      }
    }

    /**
     * Prueft die Verbindung zum Controller und liefert Slot-Anzahl + Basisinfos.
     */
    async checkConnection() {
      const started = Date.now();
      const liveData = await this.getLiveOptions();
      return {
        ok: true,
        latencyMs: Date.now() - started,
        slotCount: liveData.macroList.length,
        topLevelKeys: Object.keys(liveData)
      };
    }

    /**
     * Holt den vollstaendigen Live-Stand inkl. aller unbekannten Top-Level- und Slot-Felder.
     */
    async getLiveOptions() {
      const data = await this._request('/api/getMacroAddonOptions', { method: 'GET' });
      if (!data || typeof data !== 'object' || !Array.isArray(data.macroList)) {
        throw new Error('Ungueltige Controller-Antwort: macroList fehlt in /api/getMacroAddonOptions.');
      }
      this.lastLiveData = deepClone(data);
      this.lastLiveTimestamp = Date.now();
      return data;
    }

    /**
     * Erstellt ein gemergtes Ziel-Payload + vollstaendigen Diff-Bericht (Alt vs. Neu),
     * ohne Daten an den Controller zu senden.
     */
    buildMergeAndDiff(liveData, localSlots, selectedIndices, options) {
      const opts = options || {};
      if (!liveData || !Array.isArray(liveData.macroList)) {
        throw new Error('liveData.macroList ist ungueltig.');
      }
      if (!Array.isArray(selectedIndices) || selectedIndices.length === 0) {
        throw new Error('Keine Slot-Indizes ausgewaehlt.');
      }

      // Eindeutige, sortierte Indizes
      const uniqueIndices = Array.from(new Set(selectedIndices.map(Number)))
        .filter(function (n) { return Number.isInteger(n); })
        .sort(function (a, b) { return a - b; });

      const mergedList = deepClone(liveData.macroList);
      const maxLive = mergedList.length;
      const slotDiffs = [];
      const updatedIndices = [];
      const unchangedIndices = [];
      const skippedIndices = [];

      for (let i = 0; i < uniqueIndices.length; i++) {
        const idx = uniqueIndices[i];

        if (idx < 0 || idx >= maxLive) {
          skippedIndices.push(idx);
          slotDiffs.push({
            index: idx,
            slotNumber: idx + 1,
            status: 'skipped_out_of_range',
            reason: 'Slot existiert auf dem Controller nicht (Max: ' + maxLive + ').',
            before: null,
            after: null,
            fieldChanges: [],
            stepChanges: []
          });
          continue;
        }

        const localSlot = localSlots ? localSlots[idx] : null;
        if (!localSlot || typeof localSlot !== 'object') {
          skippedIndices.push(idx);
          slotDiffs.push({
            index: idx,
            slotNumber: idx + 1,
            status: 'skipped_missing_local',
            reason: 'Kein lokaler Slot fuer Index ' + idx + ' vorhanden.',
            before: summarizeSlot(liveData.macroList[idx]),
            after: null,
            fieldChanges: [],
            stepChanges: []
          });
          continue;
        }

        const beforeSlot = liveData.macroList[idx];
        const clonedLocal = deepClone(localSlot);

        // Merge: unbekannte Controller-Slot-Keys erhalten, lokale Felder gezielt uebernehmen
        const mergedSlot = Object.assign(
          {},
          deepClone(beforeSlot),
          clonedLocal,
          {
            macroInputs: Array.isArray(clonedLocal.macroInputs)
              ? clonedLocal.macroInputs.map(normalizeStep)
              : deepClone(beforeSlot.macroInputs || [])
          }
        );

        const cmp = compareSlotObjects(beforeSlot, mergedSlot);

        if (cmp.status === 'unchanged') {
          unchangedIndices.push(idx);
          if (!opts.skipUnchanged) {
            mergedList[idx] = mergedSlot;
            updatedIndices.push(idx);
          }
        } else {
          mergedList[idx] = mergedSlot;
          updatedIndices.push(idx);
        }

        slotDiffs.push({
          index: idx,
          slotNumber: idx + 1,
          status: cmp.status,
          before: cmp.before,
          after: cmp.after,
          fieldChanges: cmp.fieldChanges,
          stepChanges: cmp.stepChanges
        });
      }

      // Unbekannte Top-Level-Felder (macroPin, macroBoardLedEnabled, Custom-Flags) komplett erhalten
      const payload = Object.assign({}, deepClone(liveData), {
        macroList: mergedList
      });

      const body = JSON.stringify(payload);
      const payloadBytes = byteLength(body);
      const modifiedCount = slotDiffs.filter(function (d) { return d.status === 'modified'; }).length;

      return {
        payload,
        body,
        payloadBytes,
        payloadWarning: payloadBytes > this.maxPayloadBytesWarn
          ? 'Payload ist gross (' + payloadBytes + ' Bytes) – HTTP-POST-Buffer der Firmware beachten.'
          : null,
        controllerSlotCount: maxLive,
        selectedIndices: uniqueIndices,
        updatedIndices,
        unchangedIndices,
        skippedIndices,
        modifiedCount,
        hasChanges: modifiedCount > 0,
        slotDiffs
      };
    }

    /**
     * Fuehrt einen Live-GET aus und liefert eine komplette Diff-Vorschau (Alt vs. Neu),
     * ohne etwas auf den Controller zu schreiben.
     */
    async previewDiff(localSlots, selectedIndices, options) {
      const opts = options || {};
      const liveData = opts.liveData || await this.getLiveOptions();
      return this.buildMergeAndDiff(liveData, localSlots, selectedIndices, opts);
    }

    /**
     * Selektiv ueberschreiben (N Slots):
     * 1. Live-GET vom Controller
     * 2. Gezielter Slot-Merge + Diff-Berechnung
     * 3. Optionaler onBeforePush(diff)-Callback (Rueckgabe false bricht ab)
     * 4. Kompaktes POST an /api/setMacroAddonOptions
     *
     * @param {Array<object>} localSlots Lokales Slot-Array (Index = Slot-Index)
     * @param {Array<number>} selectedIndices Liste der zu ueberschreibenden 0-basierten Indizes
     * @param {object} [options]
     * @param {boolean} [options.dryRun=false] Nur Diff berechnen, nicht senden
     * @param {boolean} [options.skipUnchanged=false] Unveraenderte Slots nicht als Update zaehlen
     * @param {function} [options.onBeforePush] Async/Sync Hook (diff) => boolean; false bricht POST ab
     */
    async pushSelectedSlots(localSlots, selectedIndices, options) {
      const opts = options || {};
      const liveData = await this.getLiveOptions();
      const diff = this.buildMergeAndDiff(liveData, localSlots, selectedIndices, opts);

      if (diff.updatedIndices.length === 0) {
        return {
          pushed: false,
          aborted: false,
          reason: diff.skippedIndices.length > 0
            ? 'Keiner der gewaehlten Slots existiert auf dem Controller (Max: ' + diff.controllerSlotCount + ').'
            : 'Keine Aenderungen zum Senden vorhanden.',
          diff,
          response: null
        };
      }

      if (!opts.skipSocdValidation && typeof globalThis !== 'undefined' && globalThis.GP2040MacroValidator) {
        const check = globalThis.GP2040MacroValidator.validateData(diff.payload, { file: '<live-push>' });
        if (!check.ok) {
          return {
            pushed: false,
            aborted: true,
            validationErrors: check.errors,
            reason: 'SOCD-/Validierungsfehler vor Push erkannt: ' + check.errors.map(function (e) { return e.message; }).join(' | '),
            diff,
            response: null
          };
        }
      }

      if (typeof opts.onBeforePush === 'function') {
        const proceed = await opts.onBeforePush(diff);
        if (proceed === false) {
          return {
            pushed: false,
            aborted: true,
            reason: 'Vorgang im Diff-Bestaetigungsdialog abgebrochen.',
            diff,
            response: null
          };
        }
      }

      if (opts.dryRun) {
        return {
          pushed: false,
          aborted: false,
          dryRun: true,
          reason: 'Dry-Run aktiv – kein POST gesendet.',
          diff,
          response: null
        };
      }

      const response = await this._request('/api/setMacroAddonOptions', {
        method: 'POST',
        body: diff.body
      });

      this.lastLiveData = deepClone(diff.payload);
      this.lastLiveTimestamp = Date.now();

      return {
        pushed: true,
        aborted: false,
        response,
        updatedIndices: diff.updatedIndices,
        unchangedIndices: diff.unchangedIndices,
        skippedIndices: diff.skippedIndices,
        payloadBytes: diff.payloadBytes,
        controllerSlotCount: diff.controllerSlotCount,
        diff
      };
    }

    /**
     * Nur diesen einen Slot senden (Live-GET + gezielter Merge + POST).
     */
    async pushSingleSlot(slotIndex, localSlot, options) {
      const sparse = [];
      sparse[slotIndex] = localSlot;
      return this.pushSelectedSlots(sparse, [slotIndex], options);
    }

    /**
     * Alle Slots bis zur maximalen Controller-Slot-Anzahl sicher pushen
     * (unbekannte Top-Level- und Slot-Felder bleiben erhalten).
     */
    async pushAllSlots(localSlots, options) {
      if (!Array.isArray(localSlots) || localSlots.length === 0) {
        throw new Error('localSlots muss ein nicht-leeres Array sein.');
      }
      const indices = localSlots.map(function (_, i) { return i; });
      return this.pushSelectedSlots(localSlots, indices, options);
    }

    /**
     * Formatiert das Diff-Ergebnis als kompakten Klartext
     * (z. B. fuer window.confirm(), Logs oder Plaintext-Vorschau).
     */
    formatDiffText(diff) {
      if (!diff || !Array.isArray(diff.slotDiffs)) return 'Kein Diff vorhanden.';
      const lines = [
        'GP2040-CE Diff-Vorschau (' + diff.updatedIndices.length + ' Slot(s) Ziel, ' +
          diff.modifiedCount + ' geaendert, Payload: ' + diff.payloadBytes + ' Bytes)'
      ];
      if (diff.payloadWarning) {
        lines.push('WARNUNG: ' + diff.payloadWarning);
      }
      lines.push('------------------------------------------------------------');

      diff.slotDiffs.forEach(function (entry) {
        if (entry.status === 'skipped_out_of_range' || entry.status === 'skipped_missing_local') {
          lines.push('[Slot ' + entry.slotNumber + '] UEBERSPRUNGEN: ' + entry.reason);
          return;
        }
        const labelBefore = entry.before.macroLabel || '(ohne Namen)';
        const labelAfter = entry.after.macroLabel || '(ohne Namen)';

        if (entry.status === 'unchanged') {
          lines.push('[Slot ' + entry.slotNumber + '] UNVERAENDERT: "' + labelAfter + '" (' + entry.after.stepCount + ' Steps / ' + entry.after.totalFrames60 + 'f)');
          return;
        }

        lines.push(
          '[Slot ' + entry.slotNumber + '] GEAENDERT: "' + labelBefore + '" -> "' + labelAfter + '" ' +
          '(' + entry.before.stepCount + ' Steps/' + entry.before.totalFrames60 + 'f -> ' +
          entry.after.stepCount + ' Steps/' + entry.after.totalFrames60 + 'f)'
        );

        entry.fieldChanges.forEach(function (fc) {
          lines.push('   • ' + fc.field + ': ' + JSON.stringify(fc.before) + ' -> ' + JSON.stringify(fc.after));
        });

        if (entry.stepChanges.length > 0) {
          lines.push('   • Steps geaendert: ' + entry.stepChanges.length);
          entry.stepChanges.slice(0, 6).forEach(function (sc) {
            const bDesc = sc.before
              ? GP2040MacroAPI.formatMask(sc.before.buttonMask) + ' (' + GP2040MacroAPI.usToFrames(sc.before.duration) + 'f / wait ' + GP2040MacroAPI.usToFrames(sc.before.waitDuration) + 'f)'
              : '—';
            const aDesc = sc.after
              ? GP2040MacroAPI.formatMask(sc.after.buttonMask) + ' (' + GP2040MacroAPI.usToFrames(sc.after.duration) + 'f / wait ' + GP2040MacroAPI.usToFrames(sc.after.waitDuration) + 'f)'
              : '—';
            lines.push('     #' + (sc.stepIndex + 1) + ' [' + sc.type + ']: ' + bDesc + ' -> ' + aDesc);
          });
          if (entry.stepChanges.length > 6) {
            lines.push('     ... (+' + (entry.stepChanges.length - 6) + ' weitere Step-Aenderungen)');
          }
        }
      });

      return lines.join('\n');
    }

    /**
     * Erzeugt direkt einsetzbares, HTML-escapetes Diff-Markup fuer ein Bestaetigungs-Modal.
     */
    renderDiffHTML(diff) {
      if (!diff || !Array.isArray(diff.slotDiffs)) {
        return '<div class="gp-diff-empty">Kein Diff verfuegbar.</div>';
      }

      const header =
        '<div class="gp-diff-summary" style="margin-bottom:10px;font-size:13px;">' +
          '<strong>' + diff.modifiedCount + '</strong> geaendert · ' +
          '<strong>' + diff.unchangedIndices.length + '</strong> unveraendert · ' +
          '<strong>' + diff.skippedIndices.length + '</strong> uebersprungen · ' +
          'Payload: <code>' + diff.payloadBytes + ' B</code>' +
          (diff.payloadWarning
            ? '<div style="margin-top:6px;color:#f59e0b;">' + escapeHtml(diff.payloadWarning) + '</div>'
            : '') +
        '</div>';

      const cards = diff.slotDiffs.map(function (entry) {
        const badgeColor =
          entry.status === 'modified' ? '#2563eb' :
          entry.status === 'unchanged' ? '#4b5563' : '#b91c1c';
        const badgeText =
          entry.status === 'modified' ? 'GEAENDERT' :
          entry.status === 'unchanged' ? 'UNVERAENDERT' : 'UEBERSPRUNGEN';

        let bodyHtml = '';
        if (entry.status === 'skipped_out_of_range' || entry.status === 'skipped_missing_local') {
          bodyHtml = '<div style="font-size:12px;opacity:.85;">' + escapeHtml(entry.reason) + '</div>';
        } else {
          bodyHtml +=
            '<div style="font-size:12px;margin-bottom:6px;">' +
              'Alt: <code>' + escapeHtml(entry.before.macroLabel || '(leer)') + '</code> (' +
                entry.before.stepCount + ' Steps / ' + entry.before.totalFrames60 + 'f) &rarr; ' +
              'Neu: <code>' + escapeHtml(entry.after.macroLabel || '(leer)') + '</code> (' +
                entry.after.stepCount + ' Steps / ' + entry.after.totalFrames60 + 'f)' +
            '</div>';

          if (entry.fieldChanges.length > 0) {
            bodyHtml += '<ul style="margin:4px 0 6px 18px;padding:0;font-size:12px;">' +
              entry.fieldChanges.map(function (fc) {
                return '<li><code>' + escapeHtml(fc.field) + '</code>: ' +
                  escapeHtml(JSON.stringify(fc.before)) + ' &rarr; <strong>' +
                  escapeHtml(JSON.stringify(fc.after)) + '</strong></li>';
              }).join('') + '</ul>';
          }

          if (entry.stepChanges.length > 0) {
            const rows = entry.stepChanges.slice(0, 12).map(function (sc) {
              const bTxt = sc.before
                ? GP2040MacroAPI.formatMask(sc.before.buttonMask) + ' (' + GP2040MacroAPI.usToFrames(sc.before.duration) + 'f / w ' + GP2040MacroAPI.usToFrames(sc.before.waitDuration) + 'f)'
                : '—';
              const aTxt = sc.after
                ? GP2040MacroAPI.formatMask(sc.after.buttonMask) + ' (' + GP2040MacroAPI.usToFrames(sc.after.duration) + 'f / w ' + GP2040MacroAPI.usToFrames(sc.after.waitDuration) + 'f)'
                : '—';
              return '<tr>' +
                '<td style="padding:2px 6px;">#' + (sc.stepIndex + 1) + '</td>' +
                '<td style="padding:2px 6px;">' + escapeHtml(sc.type) + '</td>' +
                '<td style="padding:2px 6px;"><code>' + escapeHtml(bTxt) + '</code></td>' +
                '<td style="padding:2px 6px;"><code>' + escapeHtml(aTxt) + '</code></td>' +
              '</tr>';
            }).join('');

            bodyHtml +=
              '<table style="width:100%;border-collapse:collapse;font-size:11px;margin-top:4px;">' +
                '<thead><tr style="text-align:left;opacity:.75;">' +
                  '<th style="padding:2px 6px;">Step</th><th style="padding:2px 6px;">Typ</th>' +
                  '<th style="padding:2px 6px;">Controller (Alt)</th><th style="padding:2px 6px;">Lokal (Neu)</th>' +
                '</tr></thead><tbody>' + rows + '</tbody>' +
              '</table>';

            if (entry.stepChanges.length > 12) {
              bodyHtml += '<div style="font-size:11px;opacity:.7;margin-top:4px;">... (+' +
                (entry.stepChanges.length - 12) + ' weitere Step-Aenderungen)</div>';
            }
          }
        }

        return (
          '<div class="gp-diff-card" style="border:1px solid rgba(148,163,184,.3);border-radius:8px;padding:8px 10px;margin-bottom:8px;">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">' +
              '<strong>Slot ' + entry.slotNumber + '</strong>' +
              '<span style="font-size:11px;padding:2px 7px;border-radius:999px;color:#fff;background:' + badgeColor + ';">' + badgeText + '</span>' +
            '</div>' +
            bodyHtml +
          '</div>'
        );
      }).join('');

      return '<div class="gp-diff-root">' + header + cards + '</div>';
    }

    // -------------------------------------------------------------------------
    // Statische 60-FPS- & Fighting-Game-Helfer
    // -------------------------------------------------------------------------

    static usToFrames(us) {
      return Math.round((Math.max(0, Number(us) || 0)) / FRAME_US_60);
    }

    static framesToUs(frames) {
      return Math.max(0, Math.round(Number(frames) || 0)) * FRAME_US_60;
    }

    static roundUsTo60Fps(us) {
      return GP2040MacroAPI.framesToUs(GP2040MacroAPI.usToFrames(us));
    }

    static mirrorButtonMaskP1P2(mask) {
      const m = (Number(mask) || 0) >>> 0;
      const hasLeft = (m & MASK_LEFT) !== 0;
      const hasRight = (m & MASK_RIGHT) !== 0;
      let out = m & ~(MASK_LEFT | MASK_RIGHT);
      if (hasLeft) out |= MASK_RIGHT;
      if (hasRight) out |= MASK_LEFT;
      return out >>> 0;
    }

    static mirrorSlotP1P2(slot) {
      const copy = deepClone(slot);
      if (Array.isArray(copy.macroInputs)) {
        copy.macroInputs = copy.macroInputs.map(function (step) {
          return Object.assign({}, step, {
            buttonMask: GP2040MacroAPI.mirrorButtonMaskP1P2(step.buttonMask)
          });
        });
      }
      return copy;
    }

    static formatMask(mask) {
      const m = (Number(mask) || 0) >>> 0;
      if (m === 0) return 'NEUTRAL';
      const active = [];
      for (let i = 0; i < BUTTON_MASKS.length; i++) {
        if ((m & BUTTON_MASKS[i].bit) !== 0) {
          active.push(BUTTON_MASKS[i].name);
        }
      }
      return active.length > 0 ? active.join('+') : ('0x' + m.toString(16).toUpperCase());
    }
  }

  GP2040MacroAPI.FRAME_US_60 = FRAME_US_60;
  GP2040MacroAPI.MACRO_TYPE_LABELS = MACRO_TYPE_LABELS;
  GP2040MacroAPI.BUTTON_MASKS = BUTTON_MASKS;

  return GP2040MacroAPI;
});
