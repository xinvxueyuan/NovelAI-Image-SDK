// SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
// SPDX-License-Identifier: MIT

// Exercise the actual README as CommonJS without native code or network access.
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const readme = fs.readFileSync(path.join(__dirname, "README.md"), "utf8");
const match = readme.match(/\x60\x60\x60js\r?\n([\s\S]*?)\r?\n\x60\x60\x60/);
if (!match) throw new Error("missing README quick start");
vm.compileFunction(match[1], ["require", "exports", "module"]);

test("quick start writes only client-owned names with exclusive creation", async () => {
  const writes = [];
  const data = Buffer.from("example");
  class NovelAiClient {
    resolveRequest() { return {}; }
    estimateAnlasCost() { return {}; }
    async generate() { return [{ filename: "provider-name.png", data }]; }
  }
  await vm.runInNewContext(match[1], {
    process: { env: { NOVELAI_TOKEN: "example" } },
    console: { log() {}, error(message) { throw new Error(message); } },
    require(id) {
      if (id === "@xinvxueyuan/novelai-image-sdk") return { NovelAiClient };
      if (id === "node:fs/promises") return {
        async writeFile(name, bytes, options) { writes.push([name, bytes, options.flag]); },
      };
      throw new Error("unexpected import: " + id);
    },
  });
  assert.deepEqual(writes, [["image-001.png", data, "wx"]]);
});
