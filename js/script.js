(() => {
  "use strict";

  const DATA_PATHS = {
    devices: "data/devices.json",
    firmware: "data/firmware.json",
    jailbreaks: "data/jailbreaks.json",
  };
  const CACHE_KEY = "ismyalexapatched_db_v1";
  const REFRESH_INTERVAL_MS = 6 * 60 * 60 * 1000;

  const STATUS_COLORS = {
    Jailbreakable: "#22c55e",
    Patched: "#ef4444",
    Experimental: "#f59e0b",
    Unknown: "#9ca3af",
    Missing: "#f59e0b",
    Error: "#ef4444",
  };

  function buildDatabase(devicesData, firmwareData, jailbreaksData) {
    const devices = (devicesData && devicesData.devices) || {};
    const packages = (firmwareData && firmwareData.packages) || {};
    const jailbreaks = (jailbreaksData && jailbreaksData.jailbreaks) || {};
    const modelToDeviceId = Object.create(null);

    for (const [id, device] of Object.entries(devices)) {
      if (!device || !Array.isArray(device.models)) continue;
      for (const code of device.models) {
        const norm = normalizeModel(code);
        if (norm && !Object.hasOwn(modelToDeviceId, norm)) {
          modelToDeviceId[norm] = id;
        }
      }
    }

    return {
      devices,
      packages,
      jailbreaks,
      modelToDeviceId,
      metadata: {
        devices: (devicesData && devicesData.metadata) || null,
        firmware: (firmwareData && firmwareData.metadata) || null,
        jailbreaks: (jailbreaksData && jailbreaksData.metadata) || null,
      },
    };
  }

  function normalizeModel(value) {
    return String(value || "")
      .trim()
      .toUpperCase()
      .replace(/\s+/g, "");
  }

  function isValidModelFormat(modelNumber, db) {
    if (!modelNumber) return false;
    if (db && Object.hasOwn(db.modelToDeviceId, modelNumber)) {
      return true;
    }
    return /^[A-Z0-9]{5,7}$/.test(modelNumber) || /^53-\d{6}$/.test(modelNumber);
  }

  function detectDeviceByModel(modelInput, db) {
    if (!db) return null;
    const norm = normalizeModel(modelInput);
    if (!norm || !Object.hasOwn(db.modelToDeviceId, norm)) {
      return null;
    }
    const id = db.modelToDeviceId[norm];
    return Object.hasOwn(db.devices, id) ? db.devices[id] : null;
  }

  function normalizeFirmware(value) {
    return String(value || "")
      .trim()
      .replace(/\s+/g, " ")
      .toUpperCase()
      .replace(/^(?:FIRE|VEGA)\s*OS\s+/i, "")
      .replace(/^0+(?=\d)/, "");
  }

  function parseFirmwareInput(rawValue) {
    const trimmed = String(rawValue || "").trim();
    if (!trimmed) {
      return { valid: false, raw: trimmed };
    }

    const normalized = normalizeFirmware(trimmed);
    const compact = normalized.replace(/\s+/g, "");

    // Must contain at least one digit and only allowed firmware characters
    if (!/\d/.test(normalized) || !/^[A-Z0-9./()\s_-]+$/.test(normalized)) {
      return { valid: false, raw: trimmed };
    }

    const result = {
      valid: true,
      raw: trimmed,
      normalized,
      buildCode: null,
      buildLabel: null,
      buildNumber: null,
      version: null,
      variantBuild: null,
    };

    // 1. Purely numeric string: either long build code (>= 7 digits) or short build number (3-6 digits)
    if (/^\d+$/.test(compact)) {
      if (compact.length >= 7) {
        result.buildCode = compact;
      } else if (compact.length >= 3) {
        result.buildNumber = compact;
      } else {
        return { valid: false, raw: trimmed };
      }
      return result;
    }

    // 2. Full Fire OS / Vega OS string with parentheses: e.g. "6574.1 (NS65741/8138)" or "2.0 (Echo Ship 1575 hf/306)"
    const parenMatch = normalized.match(/^([0-9]+(?:\.[0-9]+)+)\s*\(([^)]+)\)$/);
    if (parenMatch) {
      result.version = parenMatch[1];
      const inner = parenMatch[2].trim().replace(/N$/, "");
      result.buildLabel = inner;
      if (/^\d{7,}$/.test(inner)) {
        result.buildCode = inner.replace(/^0+(?=\d)/, "");
      } else {
        const slashNum = inner.match(/\/(\d+)$/);
        if (slashNum) {
          result.buildNumber = slashNum[1];
        }
      }
      return result;
    }

    // 3. Build label like "NS65741/8138", "NS6575/8349N", "PS75741/7080", "ECHO SHIP 1575 HF/306"
    const labelMatch = normalized.match(/^((?:NS|PS)\d+\/\d+|ECHO SHIP [^/]+\/\d+)N?$/);
    if (labelMatch) {
      result.buildLabel = labelMatch[1].trim();
      const slashNum = result.buildLabel.match(/\/(\d+)$/);
      if (slashNum) {
        result.buildNumber = slashNum[1];
      }
      return result;
    }

    // 4. Dotted build label like "PS7574.1.7080N" or "NS6574.1.8149"
    const dottedLabelMatch = compact.match(/^((?:NS|PS)\d+(?:\.\d+)*)\.(\d{3,5})N?$/);
    if (dottedLabelMatch) {
      result.buildNumber = dottedLabelMatch[2];
      result.buildLabel = `${dottedLabelMatch[1].replace(/\./g, "")}/${dottedLabelMatch[2]}`;
      return result;
    }

    // 5. Hyphenated Fire OS 5 version + build suffix: e.g. "5.5.0.3-1973", "5.5.6.9-9181"
    const hyphenMatch = compact.match(/^(\d+(?:\.\d+)+)-(\d{3,6})$/);
    if (hyphenMatch) {
      result.version = hyphenMatch[1];
      result.variantBuild = hyphenMatch[2];
      return result;
    }

    // 6. Standard dotted version: e.g. "6574.1", "6.5.7.5", "5.5.5.4", "2.0"
    if (/^\d+(?:\.\d+){1,3}$/.test(compact)) {
      result.version = compact;
      return result;
    }

    return { valid: false, raw: trimmed };
  }

  function resolveFirmware(device, parsedFw, db) {
    const pkg = db && db.packages && Object.hasOwn(db.packages, device.codename)
      ? db.packages[device.codename]
      : null;
    const builds = (pkg && Array.isArray(pkg.builds)) ? pkg.builds : [];

    if (builds.length === 0) {
      return { matchType: "none", builds: [] };
    }

    // 1. Exact build code match (e.g. 13222529668, 690918120)
    if (parsedFw.buildCode) {
      const hit = builds.find((b) => b.buildCode === parsedFw.buildCode);
      if (hit) {
        return { matchType: "exact", build: hit };
      }
    }

    // 2. Exact build label match (e.g. NS65741/8138, ECHO SHIP 1575 HF/306)
    if (parsedFw.buildLabel) {
      const targetLabel = parsedFw.buildLabel.toUpperCase().replace(/N$/, "");
      const hit = builds.find(
        (b) => (b.buildLabel || "").toUpperCase().replace(/N$/, "") === targetLabel
      );
      if (hit) {
        return { matchType: "exact", build: hit };
      }
    }

    // 3. Hyphenated Fire OS 5 build (e.g. 5.5.0.3-1973, 5.5.6.9-9181)
    if (parsedFw.version && parsedFw.variantBuild) {
      const hit = builds.find(
        (b) => b.version === parsedFw.version && b.buildCode.includes(parsedFw.variantBuild)
      );
      if (hit) {
        return { matchType: "exact", build: hit };
      }
    }

    // 4. Short build number match (e.g. 8138, 8848, 8888, 7080)
    if (parsedFw.buildNumber) {
      const matches = builds.filter(
        (b) => b.buildNumber === parsedFw.buildNumber || b.buildCode === parsedFw.buildNumber
      );
      if (matches.length === 1) {
        return { matchType: "exact", build: matches[0] };
      }
      if (matches.length > 1) {
        return classifyMultipleMatches(matches);
      }
    }

    // 5. Dotted version match (e.g. 6574.1, 6.5.7.5, 6575.1)
    if (parsedFw.version) {
      const matches = builds.filter((b) => b.version === parsedFw.version);
      if (matches.length === 1) {
        return { matchType: "exact", build: matches[0] };
      }
      if (matches.length > 1) {
        return classifyMultipleMatches(matches);
      }
    }

    return { matchType: "none", builds: [] };
  }

  function classifyMultipleMatches(matches) {
    const statuses = Array.from(new Set(matches.map((b) => b.status)));
    if (statuses.length === 1) {
      return {
        matchType: "version_group",
        status: statuses[0],
        verified: matches.every((b) => b.verified),
        builds: matches,
      };
    }
    return {
      matchType: "ambiguous",
      status: "unknown",
      builds: matches,
    };
  }

  function formatStatusTitle(rawStatus) {
    switch (rawStatus) {
      case "jailbreakable":
        return "Jailbreakable";
      case "patched":
        return "Patched";
      case "experimental":
        return "Experimental";
      default:
        return "Unknown";
    }
  }

  function buildLinkInfo(jailbreak) {
    if (!jailbreak) return { linkUrl: null, linkText: null };
    if (jailbreak.github) {
      return {
        linkUrl: jailbreak.github,
        linkText: `${jailbreak.name} (GitHub)`,
      };
    }
    if (jailbreak.url) {
      return {
        linkUrl: jailbreak.url,
        linkText: `${jailbreak.name}`,
      };
    }
    return { linkUrl: null, linkText: null };
  }

  function evaluateDeviceAndFirmware({ selectedDeviceId, modelInput, firmwareInput }, db) {
    if (!db) {
      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: "Device database could not be loaded. Serve the page over HTTP/HTTPS or try again.",
        linkUrl: null,
        linkText: null,
      };
    }

    const modelNumber = normalizeModel(modelInput);
    const selectedId = String(selectedDeviceId || "").trim();
    const parsedFw = parseFirmwareInput(firmwareInput);

    // Require firmware and at least one device identifier (model number or dropdown)
    if (!parsedFw.raw || (!modelNumber && !selectedId)) {
      return {
        status: "Missing Information",
        color: STATUS_COLORS.Missing,
        message: "Please enter a model number (or select your device) and firmware version.",
        linkUrl: null,
        linkText: null,
      };
    }

    if (modelNumber && !isValidModelFormat(modelNumber, db)) {
      return {
        status: "Invalid Model Number",
        color: STATUS_COLORS.Error,
        message: "Please enter a valid Amazon Echo model number (e.g. RS03QR, AEOBC, SK705DI).",
        linkUrl: null,
        linkText: null,
      };
    }

    if (!parsedFw.valid) {
      return {
        status: "Invalid Firmware",
        color: STATUS_COLORS.Error,
        message: "Enter a valid software version, build label, or numeric build code (e.g. 6574.1, NS65741/8138, 13222529668).",
        linkUrl: null,
        linkText: null,
      };
    }

    const detectedByModel = modelNumber ? detectDeviceByModel(modelNumber, db) : null;
    const selectedDevice = selectedId && Object.hasOwn(db.devices, selectedId)
      ? db.devices[selectedId]
      : null;

    if (selectedId && !selectedDevice) {
      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: "This device is not currently in the database.",
        linkUrl: null,
        linkText: null,
      };
    }

    if (modelNumber && !detectedByModel) {
      if (selectedDevice) {
        return {
          status: "Model Mismatch",
          color: STATUS_COLORS.Error,
          message: `Expected model number: ${selectedDevice.models.join(" / ")}`,
          linkUrl: null,
          linkText: null,
        };
      }
      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: `Model ${modelNumber} is not in the database. Compatibility is unknown.`,
        linkUrl: null,
        linkText: null,
      };
    }

    if (detectedByModel && selectedDevice && detectedByModel.id !== selectedDevice.id) {
      return {
        status: "Model Mismatch",
        color: STATUS_COLORS.Error,
        message: `Expected model number for ${selectedDevice.name}: ${selectedDevice.models.join(" / ")}`,
        linkUrl: null,
        linkText: null,
      };
    }

    const device = detectedByModel || selectedDevice;
    const jailbreak = device.jailbreakId && Object.hasOwn(db.jailbreaks, device.jailbreakId)
      ? db.jailbreaks[device.jailbreakId]
      : null;
    const fwResolution = resolveFirmware(device, parsedFw, db);

    // Device has no known public exploit
    if (!jailbreak) {
      const matchedText = fwResolution.matchType === "exact"
        ? `Matched ${fwResolution.build.fullVersion} (Build ${fwResolution.build.buildCode}). `
        : "";
      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: `${matchedText}No public jailbreak or exploit is known for ${device.name} (${device.primaryModel}). ${device.notes || ""}`.trim(),
        linkUrl: null,
        linkText: null,
        detectedDevice: device,
        resolvedFirmware: fwResolution,
      };
    }

    // Special case: Echo Gen 1 (hardware revision dependent, non-Fire OS)
    if (device.id === "echo1") {
      const { linkUrl, linkText } = buildLinkInfo(jailbreak);
      return {
        status: "Experimental",
        color: STATUS_COLORS.Experimental,
        message: `${device.name} (${device.primaryModel}): ${device.notes} Unconfirmed via firmware string alone.`,
        linkUrl,
        linkText,
        detectedDevice: device,
        resolvedFirmware: fwResolution,
      };
    }

    const { linkUrl, linkText } = buildLinkInfo(jailbreak);

    if (fwResolution.matchType === "exact") {
      const build = fwResolution.build;
      const title = formatStatusTitle(build.status);
      const matchedPrefix = `Matched ${build.fullVersion} (Build ${build.buildCode}) for ${device.name} (${device.primaryModel}).`;

      if (build.status === "jailbreakable") {
        const unconfirmedNote = build.verified
          ? ""
          : " Exact build is not independently hardware-verified — check project notes before flashing.";
        return {
          status: title,
          color: STATUS_COLORS.Jailbreakable,
          message: `${matchedPrefix} ${build.note}${unconfirmedNote}`,
          linkUrl,
          linkText,
          detectedDevice: device,
          resolvedFirmware: fwResolution,
        };
      }

      if (build.status === "patched") {
        return {
          status: title,
          color: STATUS_COLORS.Patched,
          message: `${matchedPrefix} ${build.note}`,
          linkUrl: null,
          linkText: null,
          detectedDevice: device,
          resolvedFirmware: fwResolution,
        };
      }

      if (build.status === "experimental") {
        return {
          status: title,
          color: STATUS_COLORS.Experimental,
          message: `${matchedPrefix} ${build.note} Unconfirmed — check requirements carefully.`,
          linkUrl,
          linkText,
          detectedDevice: device,
          resolvedFirmware: fwResolution,
        };
      }

      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: `${matchedPrefix} Unconfirmed: ${build.note}`,
        linkUrl: null,
        linkText: null,
        detectedDevice: device,
        resolvedFirmware: fwResolution,
      };
    }

    if (fwResolution.matchType === "version_group") {
      const builds = fwResolution.builds;
      const buildNums = builds.map((b) => b.buildNumber || b.buildCode).join(", ");
      const title = formatStatusTitle(fwResolution.status);
      const matchedPrefix = `Matched ${builds.length} ${device.name} (${device.primaryModel}) builds for ${parsedFw.version} (${buildNums}).`;

      if (fwResolution.status === "patched") {
        return {
          status: title,
          color: STATUS_COLORS.Patched,
          message: `${matchedPrefix} All documented builds for this version are patched.`,
          linkUrl: null,
          linkText: null,
          detectedDevice: device,
          resolvedFirmware: fwResolution,
        };
      }

      if (fwResolution.status === "jailbreakable") {
        const unconfirmedNote = fwResolution.verified
          ? " Verify your exact build number or full build code before proceeding."
          : " Unconfirmed on hardware — verify your exact build number or full build code.";
        return {
          status: title,
          color: STATUS_COLORS.Jailbreakable,
          message: `${matchedPrefix}${unconfirmedNote}`,
          linkUrl,
          linkText,
          detectedDevice: device,
          resolvedFirmware: fwResolution,
        };
      }

      if (fwResolution.status === "experimental") {
        return {
          status: title,
          color: STATUS_COLORS.Experimental,
          message: `${matchedPrefix} Experimental compatibility — enter the full build number to check exact requirements.`,
          linkUrl,
          linkText,
          detectedDevice: device,
          resolvedFirmware: fwResolution,
        };
      }

      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: `${matchedPrefix} Compatibility is not confirmed in documented sources.`,
        linkUrl: null,
        linkText: null,
        detectedDevice: device,
        resolvedFirmware: fwResolution,
      };
    }

    if (fwResolution.matchType === "ambiguous") {
      const grouped = Object.create(null);
      for (const b of fwResolution.builds) {
        const label = formatStatusTitle(b.status);
        if (!grouped[label]) grouped[label] = [];
        grouped[label].push(b.buildNumber || b.buildCode);
      }
      const breakdown = Object.entries(grouped)
        .map(([statusLabel, list]) => `${statusLabel}: ${list.join(", ")}`)
        .join("; ");

      return {
        status: "Unknown",
        color: STATUS_COLORS.Unknown,
        message: `Version ${parsedFw.version} for ${device.name} (${device.primaryModel}) includes builds with different statuses (${breakdown}). Enter your exact build number or full build code.`,
        linkUrl: null,
        linkText: null,
        detectedDevice: device,
        resolvedFirmware: fwResolution,
      };
    }

    return {
      status: "Unknown",
      color: STATUS_COLORS.Unknown,
      message: `Firmware "${parsedFw.raw}" is not documented in the database for ${device.name} (${device.primaryModel}). Compatibility is unconfirmed — do not assume ${jailbreak.name} supports this build.`,
      linkUrl: null,
      linkText: null,
      detectedDevice: device,
      resolvedFirmware: fwResolution,
    };
  }

  function readCachedDatabase() {
    try {
      const raw = localStorage.getItem(CACHE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (parsed && parsed.devicesData && parsed.firmwareData && parsed.jailbreaksData) {
        return parsed;
      }
    } catch {
      return null;
    }
    return null;
  }

  function writeCachedDatabase(payload) {
    try {
      localStorage.setItem(CACHE_KEY, JSON.stringify({ ...payload, cachedAt: Date.now() }));
    } catch {
      // Ignore storage quota / privacy mode errors
    }
  }

  async function fetchJson(url) {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status} fetching ${url}`);
    }
    return response.json();
  }

  async function loadDatabaseFromNetworkOrCache() {
    try {
      const [devicesData, firmwareData, jailbreaksData] = await Promise.all([
        fetchJson(DATA_PATHS.devices),
        fetchJson(DATA_PATHS.firmware),
        fetchJson(DATA_PATHS.jailbreaks),
      ]);
      writeCachedDatabase({ devicesData, firmwareData, jailbreaksData });
      return buildDatabase(devicesData, firmwareData, jailbreaksData);
    } catch (err) {
      const cached = readCachedDatabase();
      if (cached) {
        return buildDatabase(cached.devicesData, cached.firmwareData, cached.jailbreaksData);
      }
      throw err;
    }
  }

  function initBrowserApp() {
    const model = document.getElementById("model");
    const firmware = document.getElementById("firmware");
    const gens = document.getElementById("gens");
    const button = document.querySelector(".button-check");
    const result = document.getElementById("result");

    if (!model || !firmware || !gens || !button || !result) return;

    let db = null;
    let loadFailed = false;
    let lastAutoSelectedId = null;

    const dbReady = loadDatabaseFromNetworkOrCache()
      .then((loadedDb) => {
        db = loadedDb;
        syncSelectFromModel();
        return loadedDb;
      })
      .catch(() => {
        loadFailed = true;
        return null;
      });

    // Periodically refresh JSON data in the background without altering UI
    const refreshTimer = setInterval(() => {
      loadDatabaseFromNetworkOrCache()
        .then((freshDb) => {
          db = freshDb;
          loadFailed = false;
        })
        .catch(() => {});
    }, REFRESH_INTERVAL_MS);
    if (refreshTimer && typeof refreshTimer.unref === "function") {
      refreshTimer.unref();
    }

    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") {
        const cached = readCachedDatabase();
        if (!cached || Date.now() - (cached.cachedAt || 0) > REFRESH_INTERVAL_MS) {
          loadDatabaseFromNetworkOrCache()
            .then((freshDb) => {
              db = freshDb;
              loadFailed = false;
            })
            .catch(() => {});
        }
      }
    });

    function showResult(status, message, color, linkUrl, linkText) {
      result.replaceChildren();

      const title = document.createElement("h2");
      title.textContent = status;
      title.style.color = color;

      const description = document.createElement("p");
      description.textContent = message;
      description.style.color = "rgb(145, 145, 145)";

      result.append(title, description);

      if (linkUrl) {
        const link = document.createElement("a");
        link.href = linkUrl;
        link.textContent = linkText || "View Jailbreak Project";
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.style.color = "rgb(170, 170, 170)";

        result.appendChild(link);
      }
    }

    function syncSelectFromModel() {
      if (!db) return;
      const detected = detectDeviceByModel(model.value, db);
      if (detected) {
        if (gens.value !== detected.id) {
          gens.value = detected.id;
        }
        lastAutoSelectedId = detected.id;
      } else if (lastAutoSelectedId && gens.value === lastAutoSelectedId) {
        gens.value = "";
        lastAutoSelectedId = null;
      }
    }

    async function checkDevice() {
      if (!db && !loadFailed) {
        await dbReady;
      }

      const evaluation = evaluateDeviceAndFirmware(
        {
          selectedDeviceId: gens.value,
          modelInput: model.value,
          firmwareInput: firmware.value,
        },
        db
      );

      // Sync dropdown if device was auto-detected from model number
      if (evaluation.detectedDevice && !gens.value) {
        gens.value = evaluation.detectedDevice.id;
        lastAutoSelectedId = evaluation.detectedDevice.id;
      }

      showResult(
        evaluation.status,
        evaluation.message,
        evaluation.color,
        evaluation.linkUrl,
        evaluation.linkText
      );
    }

    button.addEventListener("click", checkDevice);

    model.addEventListener("input", () => {
      syncSelectFromModel();
      result.replaceChildren();
    });

    firmware.addEventListener("input", () => {
      result.replaceChildren();
    });

    gens.addEventListener("change", () => {
      // User manually selected a device; do not treat it as auto-selected
      if (gens.value !== lastAutoSelectedId) {
        lastAutoSelectedId = null;
      }
      result.replaceChildren();
    });

    [model, firmware].forEach((element) => {
      element.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          checkDevice();
        }
      });
    });
  }

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", initBrowserApp);
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      buildDatabase,
      normalizeModel,
      isValidModelFormat,
      detectDeviceByModel,
      normalizeFirmware,
      parseFirmwareInput,
      resolveFirmware,
      evaluateDeviceAndFirmware,
      STATUS_COLORS,
    };
  }
})();
