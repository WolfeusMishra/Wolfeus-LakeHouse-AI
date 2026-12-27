import { test } from "node:test";
import assert from "node:assert/strict";
import worker, { Wake } from "./worker.mjs";

const origin = "https://demo.workers.dev";
const env = { LYRA_CODESPACE: "demo-lyra", GITHUB_TOKEN: "test-token" };
const url = origin + "/lyra";
const wake = () => worker.fetch(new Request(url + "/wake", {
  method: "POST", headers: { Origin: origin, "X-LakeHouse": "wake" }
}), env);

test("only configured assistants can launch, and the page excludes the token", async () => {
  const page = await worker.fetch(new Request(url), env);
  const text = await page.text();
  assert.match(text, /Opening Lyra/);
  assert.ok(!text.includes(env.GITHUB_TOKEN));
  assert.equal((await worker.fetch(new Request(origin + "/reed"), env)).status, 404);
  assert.equal((await worker.fetch(new Request(origin + "/unknown"), env)).status, 404);
  assert.equal((await worker.fetch(new Request(url + "/wake", { method: "POST" }), env)).status, 403);
  assert.equal((await worker.fetch(new Request(url + "/wake"), env)).status, 405);
});

test("starts only a stopped Codespace, coalesces requests and limits daily starts", async t => {
  const store = new Map();
  const storage = {
    transaction: callback => callback({
      get: key => store.get(key),
      put: (key, value) => store.set(key, value)
    })
  };
  env.WAKE = { getByName: () => new Wake({ storage }, env) };
  let state = "Shutdown";
  let starts = 0;
  t.mock.method(globalThis, "fetch", async (address, options) => {
    if (address.endsWith("/trigger")) {
      assert.equal(options.headers, undefined);
      return new Response("Wolfeus LakeHouse");
    }
    assert.equal(options.headers.Authorization, "Bearer test-token");
    if (address.endsWith("/start")) {
      assert.equal(address, "https://api.github.com/user/codespaces/demo-lyra/start");
      assert.equal(options.method, "POST");
      starts++;
      return Response.json({});
    }
    return Response.json({ state });
  });
  assert.equal((await wake()).status, 202);
  assert.equal((await wake()).status, 202);
  assert.equal(starts, 1);
  state = "Starting";
  assert.equal((await wake()).status, 202);
  state = "Available";
  assert.equal((await (await wake()).json()).state, "online");
  state = "Shutdown";
  store.set("starts", { day: new Date().toISOString().slice(0, 10), count: 4, at: 0 });
  assert.equal((await wake()).status, 429);
  assert.equal(starts, 1);
});
