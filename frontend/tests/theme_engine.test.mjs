import test from "node:test";
import assert from "node:assert/strict";

import { BUILTIN_THEMES } from "../src/themes/presets.js";
import {
  THEME_SCHEMA_ID,
  compileThemeCss,
  exportThemeJson,
  getThemeRegistry,
  getThemeTemplateJson,
  parseThemeInput,
  sanitizeThemeCss,
  sanitizeThemeId,
  sanitizeTokenMap,
  validateLocalThemeUrl,
} from "../src/themes/registry.js";

test("all 4 built-in themes exist with valid structure", () => {
  const ids = BUILTIN_THEMES.map((t) => t.id);
  assert.deepEqual(ids, ["default", "liquid-glass", "material-expressive", "retro"]);
  for (const t of BUILTIN_THEMES) {
    assert.ok(t.name.length > 0);
    assert.ok(Array.isArray(t.swatches) && t.swatches.length >= 3);
    assert.equal(t.builtin, true);
  }
  assert.equal(compileThemeCss(BUILTIN_THEMES[0]), "");
  for (const t of BUILTIN_THEMES.slice(1)) {
    const css = compileThemeCss(t);
    assert.ok(css.includes(".ev-root"), `${t.id} should scope to .ev-root`);
    assert.ok(css.includes(".hidden { display: none !important; }"), `${t.id} must protect .hidden`);
  }
});

test("sanitizeThemeId creates safe slugs", () => {
  assert.equal(sanitizeThemeId("Liquid Glass 2.0!"), "liquid-glass-2-0");
  assert.equal(sanitizeThemeId(""), "custom-theme");
  assert.equal(sanitizeThemeId("///"), "custom-theme");
});

test("sanitizeThemeCss strips XSS, @import, and external URLs", () => {
  const dirty = `
    @import url("https://evil.example/x.css");
    .ev-root { background: url('https://evil.example/bg.png'); color: expression(alert(1)); }
    </style><script>alert(1)</script><style>
    .x { behavior: url(x.htc); }
    .y { content: "javascript:alert(1)"; }
  `;
  const clean = sanitizeThemeCss(dirty);
  assert.ok(!clean.toLowerCase().includes("@import"));
  assert.ok(!clean.toLowerCase().includes("</style"));
  assert.ok(!clean.toLowerCase().includes("<style"));
  assert.ok(!clean.toLowerCase().includes("https://evil.example"));
  assert.ok(!clean.toLowerCase().includes("expression("));
  assert.ok(!clean.toLowerCase().includes("javascript:"));
  assert.ok(!clean.toLowerCase().includes("behavior:"));
});

test("sanitizeTokenMap only allows safe --ev-* tokens", () => {
  const out = sanitizeTokenMap({
    "--ev-bg": "#112233",
    "--ev-tile-bg": "rgba(255,255,255,0.5)",
    "--other-var": "#000",
    "--ev-evil": "red; } body { display:none",
    "--ev-url": "url(https://evil.example/a.png)",
  });
  assert.deepEqual(out, {
    "--ev-bg": "#112233",
    "--ev-tile-bg": "rgba(255,255,255,0.5)",
  });
});

test("validateLocalThemeUrl allows only safe HA local paths", () => {
  assert.equal(validateLocalThemeUrl("/local/ev-cockpit-themes/neon.css"), "/local/ev-cockpit-themes/neon.css");
  assert.equal(validateLocalThemeUrl("/hacsfiles/my-theme/theme.json?v=1"), "/hacsfiles/my-theme/theme.json?v=1");
  assert.equal(validateLocalThemeUrl("https://evil.example/theme.css"), "");
  assert.equal(validateLocalThemeUrl("http://evil.example/theme.css"), "");
  assert.equal(validateLocalThemeUrl("//evil.example/theme.css"), "");
  assert.equal(validateLocalThemeUrl("javascript:alert(1)"), "");
  assert.equal(validateLocalThemeUrl("/local/../secrets.yaml"), "");
  assert.equal(validateLocalThemeUrl("/local/theme.js"), "");
});

test("parseThemeInput handles JSON v1 and raw CSS with metadata headers", () => {
  const tpl = getThemeTemplateJson();
  const parsedJson = parseThemeInput(tpl, "Fallback");
  assert.equal(parsedJson.schema, THEME_SCHEMA_ID);
  assert.equal(parsedJson.id, "my-custom-theme");
  assert.ok(parsedJson.tokens.light["--ev-bg"]);
  assert.ok(parsedJson.tokens.dark["--ev-bg"]);

  const rawCss = `
    /* @id: nord-frost */
    /* @name: Nord Frost */
    /* @author: Test */
    /* @swatches: #eceff4, #e5e9f0, #88c0d0 */
    .ev-root { --ev-bg: #eceff4; }
  `;
  const parsedCss = parseThemeInput(rawCss, "fallback.css");
  assert.equal(parsedCss.id, "nord-frost");
  assert.equal(parsedCss.name, "Nord Frost");
  assert.equal(parsedCss.author, "Test");
  assert.deepEqual(parsedCss.swatches, ["#eceff4", "#e5e9f0", "#88c0d0"]);

  assert.throws(() => parseThemeInput(""));
  assert.throws(() => parseThemeInput("{bad json"));
});

test("theme registry register, list, export, unregister lifecycle", () => {
  const reg = getThemeRegistry();
  assert.throws(() => reg.register({ id: "liquid-glass", name: "Override", tokens: { dark: { "--ev-bg": "#000" } } }));

  const added = reg.register({
    id: "cyber-amber",
    name: "Cyber Amber",
    tokens: { dark: { "--ev-bg": "#0d0b08" } },
  });
  assert.equal(added.source, "plugin");
  assert.ok(reg.list().some((t) => t.id === "cyber-amber"));

  const exported = JSON.parse(exportThemeJson("cyber-amber"));
  assert.equal(exported.schema, THEME_SCHEMA_ID);
  assert.equal(exported.id, "cyber-amber");

  assert.equal(reg.unregister("cyber-amber"), true);
  assert.equal(reg.list().some((t) => t.id === "cyber-amber"), false);
});
