const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const {
  buildDatabase,
  normalizeModel,
  isValidModelFormat,
  detectDeviceByModel,
  parseFirmwareInput,
  evaluateDeviceAndFirmware,
} = require("../js/script.js");

const ROOT = path.resolve(__dirname, "..");
const devicesData = JSON.parse(fs.readFileSync(path.join(ROOT, "data/devices.json"), "utf8"));
const firmwareData = JSON.parse(fs.readFileSync(path.join(ROOT, "data/firmware.json"), "utf8"));
const jailbreaksData = JSON.parse(fs.readFileSync(path.join(ROOT, "data/jailbreaks.json"), "utf8"));
const indexHtml = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const styleCss = fs.readFileSync(path.join(ROOT, "css/style.css"), "utf8");

const db = buildDatabase(devicesData, firmwareData, jailbreaksData);

test("HTML preserves all required IDs, CSS classes, and matches devices.json", () => {
  for (const id of ["model", "firmware", "gens", "check", "result"]) {
    assert.match(indexHtml, new RegExp(`id="${id}"`), `Missing id="${id}" in index.html`);
  }
  for (const cls of ["top-text", "flex-wrapper", "input-wrapper", "button-check"]) {
    assert.match(indexHtml, new RegExp(`class="${cls}"`), `Missing class="${cls}" in index.html`);
  }
  // Verify CSS still contains original selectors
  for (const sel of [".top-text", ".flex-wrapper", ".input-wrapper", ".button-check", "#result"]) {
    assert.ok(styleCss.includes(sel), `Missing selector ${sel} in css/style.css`);
  }

  // Every <option value="..."> (except empty placeholder) exists in devices.json and vice versa
  const optionValues = [...indexHtml.matchAll(/<option value="([^"]+)"/g)].map((m) => m[1]);
  const deviceIds = Object.keys(devicesData.devices);
  for (const val of optionValues) {
    assert.ok(Object.hasOwn(devicesData.devices, val), `Option ${val} missing in devices.json`);
  }
  for (const id of deviceIds) {
    assert.ok(optionValues.includes(id), `Device ${id} missing in index.html <select>`);
  }
});

test("JSON files have valid cross-references", () => {
  assert.ok(Object.keys(devicesData.devices).length >= 40);
  assert.ok(firmwareData.metadata.totalBuilds >= 450);

  for (const [id, dev] of Object.entries(devicesData.devices)) {
    assert.equal(dev.id, id);
    assert.ok(Array.isArray(dev.models) && dev.models.length >= 1);
    if (dev.jailbreakId) {
      const jb = jailbreaksData.jailbreaks[dev.jailbreakId];
      assert.ok(jb, `Missing jailbreak ${dev.jailbreakId} for device ${id}`);
      assert.ok(jb.github || jb.url, `Jailbreak ${dev.jailbreakId} missing github/url`);
    }
    assert.ok(
      Object.hasOwn(firmwareData.packages, dev.codename),
      `Missing firmware package for ${dev.codename}`
    );
  }
});

test("Automatic device detection by physical model and FTVDB model code", () => {
  assert.equal(detectDeviceByModel("rs03qr", db).id, "dot2");
  assert.equal(detectDeviceByModel(" AEOBC ", db).id, "dot2");
  assert.equal(detectDeviceByModel("D9N29T", db).id, "dot3_2018");
  assert.equal(detectDeviceByModel("C78MP8", db).id, "dot3_2019");
  assert.equal(detectDeviceByModel("36EBT3", db).id, "dot3_clock");
  assert.equal(detectDeviceByModel("B7W64E", db).id, "dot4");
  assert.equal(detectDeviceByModel("B7W644", db).id, "dot4_clock");
  assert.equal(detectDeviceByModel("C2N6L4", db).id, "dot5");
  assert.equal(detectDeviceByModel("C4E8S3", db).id, "dot5_clock");
  assert.equal(detectDeviceByModel("C2H4R9", db).id, "pop");
  assert.equal(detectDeviceByModel("SK705DI", db).id, "echo1");
  assert.equal(detectDeviceByModel("A8H3N2", db).id, "show8_gen2");
  assert.equal(detectDeviceByModel("SXP16E", db).id, "link");
  assert.equal(detectDeviceByModel("AEOSP", db).id, "link");
  assert.equal(detectDeviceByModel("UNKNOWN", db), null);
});

test("Firmware input parsing handles full build codes, labels, Fire OS & Vega OS strings", () => {
  const p1 = parseFirmwareInput("0013222529668");
  assert.equal(p1.valid, true);
  assert.equal(p1.buildCode, "13222529668");

  const p2 = parseFirmwareInput("Fire OS 6574.1 (NS65741/8138)");
  assert.equal(p2.valid, true);
  assert.equal(p2.version, "6574.1");
  assert.equal(p2.buildLabel, "NS65741/8138");
  assert.equal(p2.buildNumber, "8138");

  const p3 = parseFirmwareInput("NS6575/8349N");
  assert.equal(p3.valid, true);
  assert.equal(p3.buildLabel, "NS6575/8349");
  assert.equal(p3.buildNumber, "8349");

  const p4 = parseFirmwareInput("PS7574.1.7080N");
  assert.equal(p4.valid, true);
  assert.equal(p4.buildNumber, "7080");

  const p5 = parseFirmwareInput("5.5.0.3-1973");
  assert.equal(p5.valid, true);
  assert.equal(p5.version, "5.5.0.3");
  assert.equal(p5.variantBuild, "1973");

  const p6 = parseFirmwareInput("Vega OS 2.0 (Echo Ship 1575 hf/306)");
  assert.equal(p6.valid, true);
  assert.equal(p6.version, "2.0");
  assert.equal(p6.buildNumber, "306");

  assert.equal(parseFirmwareInput("not-a-firmware").valid, false);
  assert.equal(parseFirmwareInput("").valid, false);
});

test("Jailbreakable builds resolve cleanly with matching GitHub link", () => {
  // Dot 2 via full build code alone (no dropdown selection)
  const r1 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "RS03QR", firmwareInput: "0013222529668" },
    db
  );
  assert.equal(r1.status, "Jailbreakable");
  assert.match(r1.message, /Fire OS 6574\.1 \(NS65741\/8138\)/);
  assert.match(r1.message, /13222529668/);
  assert.equal(r1.linkUrl, "https://github.com/bboe/firebreak");

  // Dot 3 (2019 refresh) via FTVDB model code & build label
  const r2 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "AEOCP", firmwareInput: "NS65751/8888" },
    db
  );
  assert.equal(r2.status, "Jailbreakable");
  assert.equal(r2.linkUrl, "https://github.com/Devily0204/echo-mt8167-installer");

  // Echo Show 8 Gen 2 confirmed build 7080
  const r3 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "A8H3N2", firmwareInput: "PS7574.1.7080N" },
    db
  );
  assert.equal(r3.status, "Jailbreakable");
  assert.equal(r3.linkUrl, "https://github.com/HuskerMinion/techo5");

  // Echo Link build 5411
  const r4 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "SXP16E", firmwareInput: "5411" },
    db
  );
  assert.equal(r4.status, "Jailbreakable");
  assert.equal(r4.linkUrl, "https://github.com/bboe/firebreak");

  // Echo Dot 2 Fire OS 5.5.0.3-1973
  const r5 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "RS03QR", firmwareInput: "5.5.0.3-1973" },
    db
  );
  assert.equal(r5.status, "Jailbreakable");
  assert.match(r5.message, /564197320/);
});

test("Patched is only returned for demonstrably patched builds", () => {
  // Show 5 Gen 2 build 8848 (explicitly refused by amonet-cronos)
  const r1 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C76N8S", firmwareInput: "8848" },
    db
  );
  assert.equal(r1.status, "Patched");
  assert.equal(r1.linkUrl, null);

  // Show 5 Gen 2 build 8892 (reverted to 44072a3 -> Jailbreakable)
  const r2 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C76N8S", firmwareInput: "13759593604" },
    db
  );
  assert.equal(r2.status, "Jailbreakable");
  assert.equal(r2.linkUrl, "https://github.com/bboe/firebreak");

  // Show 8 Gen 1 builds 8848..8892 ship patched 2026-04-15 bootloader
  const r3 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C7H6N3", firmwareInput: "8892" },
    db
  );
  assert.equal(r3.status, "Patched");
  assert.equal(r3.linkUrl, null);

  // Show 8 Gen 1 build 8149 is Jailbreakable
  const r4 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C7H6N3", firmwareInput: "8149" },
    db
  );
  assert.equal(r4.status, "Jailbreakable");

  // Show 5 Gen 1 build 8848 is Patched
  const r5 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "H23K37", firmwareInput: "13524701316" },
    db
  );
  assert.equal(r5.status, "Patched");
});

test("Ambiguous dotted versions covering Patched + Jailbreakable return Unknown with warning", () => {
  const r = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C76N8S", firmwareInput: "6575.1" },
    db
  );
  assert.equal(r.status, "Unknown");
  assert.match(r.message, /Patched: 8848/);
  assert.match(r.message, /Jailbreakable:.*8892/);
});

test("Experimental status handles unconfirmed / experimental hardware and builds", () => {
  const r1 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C4E8S3", firmwareInput: "8349" },
    db
  );
  assert.equal(r1.status, "Experimental");
  assert.equal(r1.linkUrl, "https://github.com/Gamer92000/gamer-firebreak");

  const r2 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "C2H4R9", firmwareInput: "8888" },
    db
  );
  assert.equal(r2.status, "Experimental");
  assert.equal(r2.linkUrl, "https://github.com/HuskerMinion/techo5-dot");

  const r3 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "SK705DI", firmwareInput: "5942" },
    db
  );
  assert.equal(r3.status, "Experimental");
  assert.match(r3.linkUrl, /reversec\.com/);

  const r4 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "A8H3N2", firmwareInput: "7860" },
    db
  );
  assert.equal(r4.status, "Experimental");
});

test("Unknown status handles devices without exploits and unverified builds without inventing support", () => {
  // No known exploit device (must NOT report Patched)
  const r1 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "O2T2V3", firmwareInput: "8888" },
    db
  );
  assert.equal(r1.status, "Unknown");
  assert.equal(r1.linkUrl, null);

  // Vega OS device
  const r2 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "BV84J9", firmwareInput: "7202000030620" },
    db
  );
  assert.equal(r2.status, "Unknown");

  // Unlisted / unverified build on a jailbreakable device
  const r3 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "RS03QR", firmwareInput: "99999" },
    db
  );
  assert.equal(r3.status, "Unknown");
  assert.match(r3.message, /unconfirmed/i);
  assert.equal(r3.linkUrl, null);

  // Unknown model number
  const r4 = evaluateDeviceAndFirmware(
    { selectedDeviceId: "", modelInput: "ZZZZZZ", firmwareInput: "8349" },
    db
  );
  assert.equal(r4.status, "Unknown");
});

test("Validation errors: Missing Information, Invalid Model, Invalid Firmware, Model Mismatch", () => {
  assert.equal(
    evaluateDeviceAndFirmware({ selectedDeviceId: "", modelInput: "", firmwareInput: "8138" }, db).status,
    "Missing Information"
  );
  assert.equal(
    evaluateDeviceAndFirmware({ selectedDeviceId: "", modelInput: "RS03QR", firmwareInput: "" }, db).status,
    "Missing Information"
  );
  assert.equal(
    evaluateDeviceAndFirmware({ selectedDeviceId: "", modelInput: "AB", firmwareInput: "8138" }, db).status,
    "Invalid Model Number"
  );
  assert.equal(
    evaluateDeviceAndFirmware({ selectedDeviceId: "", modelInput: "RS03QR", firmwareInput: "badfw" }, db).status,
    "Invalid Firmware"
  );
  assert.equal(
    evaluateDeviceAndFirmware({ selectedDeviceId: "dot4", modelInput: "RS03QR", firmwareInput: "8138" }, db).status,
    "Model Mismatch"
  );
  // Selected dropdown without model number works
  const byDropdownOnly = evaluateDeviceAndFirmware(
    { selectedDeviceId: "dot2", modelInput: "", firmwareInput: "8138" },
    db
  );
  assert.equal(byDropdownOnly.status, "Jailbreakable");
});


test("Browser DOM wiring: auto-selects device, clears on input/change, renders result and link", async () => {
  const listeners = {};
  const createEl = (tag) => {
    const el = {
      tagName: tag.toUpperCase(),
      value: "",
      textContent: "",
      href: "",
      target: "",
      rel: "",
      style: {},
      children: [],
      addEventListener(type, fn) {
        if (!listeners[this.id || this.className]) listeners[this.id || this.className] = {};
        listeners[this.id || this.className][type] = fn;
      },
      append(...nodes) { this.children.push(...nodes); },
      appendChild(node) { this.children.push(node); },
      replaceChildren() { this.children = []; },
    };
    return el;
  };

  const modelEl = Object.assign(createEl("input"), { id: "model" });
  const firmwareEl = Object.assign(createEl("input"), { id: "firmware" });
  const gensEl = Object.assign(createEl("select"), { id: "gens" });
  const checkBtn = Object.assign(createEl("button"), { id: "check", className: "button-check" });
  const resultEl = Object.assign(createEl("div"), { id: "result" });

  let domReadyCb = null;
  global.document = {
    visibilityState: "visible",
    getElementById: (id) => ({ model: modelEl, firmware: firmwareEl, gens: gensEl, result: resultEl }[id] || null),
    querySelector: (sel) => (sel === ".button-check" ? checkBtn : null),
    createElement: (tag) => createEl(tag),
    addEventListener: (type, fn) => {
      if (type === "DOMContentLoaded") domReadyCb = fn;
    },
  };
  global.fetch = async (url) => {
    const map = {
      "data/devices.json": devicesData,
      "data/firmware.json": firmwareData,
      "data/jailbreaks.json": jailbreaksData,
    };
    return { ok: true, status: 200, json: async () => map[url] };
  };
  global.localStorage = { getItem: () => null, setItem: () => {} };

  // Re-evaluate script.js in fresh module cache with mocked DOM
  delete require.cache[require.resolve("../js/script.js")];
  require("../js/script.js");
  assert.ok(typeof domReadyCb === "function");
  domReadyCb();

  // Wait for microtasks (fetch Promise.all)
  await new Promise((r) => setTimeout(r, 20));

  // Typing model number auto-selects #gens
  modelEl.value = "rs03qr";
  listeners.model.input();
  assert.equal(gensEl.value, "dot2");

  // Typing firmware and clicking Check renders Jailbreakable + GitHub link
  firmwareEl.value = "13222529668";
  await listeners.check.click();
  assert.equal(resultEl.children.length, 3);
  assert.equal(resultEl.children[0].textContent, "Jailbreakable");
  assert.equal(resultEl.children[2].href, "https://github.com/bboe/firebreak");

  // Changing #firmware clears #result
  listeners.firmware.input();
  assert.equal(resultEl.children.length, 0);

  // Clean up globals
  delete global.document;
  delete global.fetch;
  delete global.localStorage;
});
