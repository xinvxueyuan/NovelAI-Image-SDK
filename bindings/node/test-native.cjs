// SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
// SPDX-License-Identifier: MIT

// Pass the path to the freshly built .node addon. No external service is used.
const assert = require("node:assert/strict");
const http = require("node:http");
const path = require("node:path");
const test = require("node:test");
const addon = process.argv[2];

test("zero stream events do not submit a generation", {
  skip: !addon && "pass the path to a built .node addon",
}, async () => {
  const sdk = require(path.resolve(addon));
  let connections = 0;
  const server = http.createServer((req, res) => {
    res.writeHead(503).end();
  });
  server.on("connection", () => connections++);
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  try {
    const url = "http://127.0.0.1:" + server.address().port;
    const client = new sdk.NovelAiClient({ token: "example" }, {
      imageBaseUrl: url, accountBaseUrl: url, legacyImageBaseUrl: url, timeoutSecs: 2,
    });
    assert.deepEqual(await client.collectGeneration({ prompt: "example" }, 0), []);
    assert.equal(connections, 0);
  } finally {
    await new Promise((resolve, reject) => server.close(err => err ? reject(err) : resolve()));
  }
});
