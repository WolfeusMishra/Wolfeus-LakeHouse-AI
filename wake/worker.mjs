const assistants = { lyra: "Lyra", reed: "REED" };

function target(env, id) {
  if (!Object.hasOwn(assistants, id)) return null;
  const name = env[id.toUpperCase() + "_CODESPACE"];
  if (!name || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(name)) return null;
  return {
    label: assistants[id],
    api: "https://api.github.com/user/codespaces/" + name,
    origin: "https://" + name + "-8000.app.github.dev",
  };
}

function result(state, status = 200) {
  return Response.json({ state }, { status, headers: { "Cache-Control": "no-store" } });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const match = /^\/(lyra|reed)(\/wake)?$/.exec(url.pathname);
    const app = match && target(env, match[1]);
    if (!app) return result("unavailable", 404);
    if (!match[2] && request.method === "GET") return launcher(app);
    if (!match[2] || request.method !== "POST") return result("method", 405);
    if (request.headers.get("Origin") !== url.origin ||
        request.headers.get("X-LakeHouse") !== "wake") return result("forbidden", 403);
    if (!env.GITHUB_TOKEN) return result("configuration", 503);
    return env.WAKE.getByName(match[1]).fetch(new Request("https://internal/" + match[1]));
  }
};

export class Wake {
  constructor(ctx, env) {
    this.storage = ctx.storage;
    this.env = env;
  }

  async fetch(request) {
    const app = target(this.env, new URL(request.url).pathname.slice(1));
    const headers = {
      "Authorization": "Bearer " + this.env.GITHUB_TOKEN.trim(),
      "Accept": "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "Wolfeus-LakeHouse-Wake"
    };
    const options = { headers, redirect: "manual" };
    let stage = "GitHub status";
    try {
      const info = await fetch(app.api, options);
      if (!info.ok) return result("GitHub status check failed (" + info.status + ")", 503);
      const { state } = await info.json();
      if (state === "Available") {
        stage = "Chat readiness";
        const page = await fetch(app.origin + "/trigger", { redirect: "manual" });
        if (page.status === 200 && (await page.text()).includes("Wolfeus LakeHouse")) {
          return result("online");
        }
        return result("starting", 202);
      }
      if (state !== "Shutdown") return result("starting", 202);

      stage = "Startup limit";
      const now = Date.now();
      const day = new Date(now).toISOString().slice(0, 10);
      const decision = await this.storage.transaction(async tx => {
        const last = await tx.get("starts") || { count: 0, at: 0 };
        if (now - last.at < 180000) return "starting";
        const count = last.day === day ? last.count : 0;
        if (count >= 4) return "limit";
        await tx.put("starts", { day, count: count + 1, at: now });
        return "start";
      });
      if (decision === "limit") return result("limit", 429);
      if (decision === "start") {
        stage = "GitHub start";
        const response = await fetch(app.api + "/start", { ...options, method: "POST" });
        if (!response.ok && response.status !== 304) return result("GitHub start failed (" + response.status + ")", 503);
      }
      return result("starting", 202);
    } catch {
      if (stage === "Chat readiness") return result("starting", 202);
      return result(stage + " connection failed", 503);
    }
  }
}

function launcher(app) {
  const nonce = crypto.randomUUID();
  const page = `<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Open ${app.label} · Wolfeus LakeHouse</title>
<style nonce="${nonce}">
body{margin:0;min-height:100dvh;display:grid;place-items:center;color:#282346;background:#f8f8fc;font:16px/1.5 system-ui}
main{text-align:center;padding:24px}h1{font-size:32px;letter-spacing:-1px;margin:8px 0 28px}
small{color:#51419b;font-weight:600}.ring{margin:auto;border:5px solid #e4dff7;border-top-color:#51419b;width:50px;height:50px;border-radius:50%;animation:spin .9s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.ring{animation:none}}
button{font:inherit;color:white;background:#51419b;padding:10px 20px;border:0;border-radius:12px;cursor:pointer}
</style><main><small>Wolfeus LakeHouse</small><h1>${app.label}</h1>
<div class="ring" aria-hidden="true"></div><p role="status">Opening ${app.label}…</p>
<button hidden>Try again</button></main>
<script nonce="${nonce}">
const statusLine = document.querySelector('p')
const retry = document.querySelector('button')
retry.onclick = () => location.reload()
async function launch() {
  const deadline = Date.now() + 180000
  while (Date.now() < deadline) {
    try {
      const response = await fetch(location.pathname + '/wake', {
        method:'POST', headers:{'X-LakeHouse':'wake'}, signal:AbortSignal.timeout(25000)
      })
      const {state} = await response.json()
      if (state === 'online') {
        location.replace('${app.origin}/trigger')
        return
      }
      if (state === 'limit') {
        statusLine.textContent = 'Daily startup limit reached. Please return after midnight UTC.'
        break
      }
      if (state !== 'starting') {
        statusLine.textContent = state || 'Startup failed.'
        break
      }
      statusLine.textContent = 'Starting ${app.label}… This may take a minute.'
    } catch {
      statusLine.textContent = "Launcher connection failed."
      break
    }
    await new Promise(resolve => setTimeout(resolve, 5000))
  }
  document.querySelector('.ring').hidden = true
  if (statusLine.textContent.startsWith('Daily')) return
  if (Date.now() >= deadline) statusLine.textContent = 'Startup timed out. Try again shortly.'
  retry.hidden = false
}
launch()
</script></html>`;
  return new Response(page, { headers: {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; connect-src 'self'; frame-ancestors 'none'; script-src 'nonce-" + nonce + "'; style-src 'nonce-" + nonce + "'"
  }});
}
