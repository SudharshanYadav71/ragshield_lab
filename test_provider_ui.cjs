// Run with node test_provider_ui.cjs ../ragshield/frontend (directory with jsdom).
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { JSDOM } = require(require.resolve("jsdom", { paths: [path.resolve(process.argv[2] || ".")] }));

async function verify() {
  const read = name => fs.readFileSync(path.join(__dirname,"web",name),"utf8");
  const { window } = new JSDOM(read("index.html"), {url:"http://127.0.0.1:8020/",runScripts:"outside-only"});
  try {
    let now = 0;
    const sent = [];
    const $ = id => window.document.getElementById(id);
    window.matchMedia = () => ({matches:false,addEventListener(){}});
    window.performance.now = () => now;
    window.fetch = async (url, options) => {
      if (url === "/api/status") return {ok:true,json:async()=>({
        user:"Demo",openrouter:true,policy:"v2",interactive_provider:{state:"rate_limit",retry_after_s:20}
      })};
      assert.equal(url,"/api/chat");
      const draft = JSON.parse(options.body);
      sent.push(draft);
      return {ok:true,json:async()=>({mode:draft.mode,status:"no_evidence",retry_after_s:draft.mode==="openrouter"?30:undefined})};
    };
    window.eval(read("chat.js"));
    await new Promise(resolve=>setImmediate(resolve));
    async function ask(mode) {
      $("mode").value = mode;
      $("mode").onchange();
      $("question").value = "Where is the handbook?";
      await $("send").onclick();
    }
    await ask("openrouter");
    assert.match($("externalMode").textContent,/paused for 20/);
    assert.match($("chat").textContent,/stayed local/);
    await ask("auto");
    now = 21000;
    await ask("openrouter");
    assert.match($("externalMode").textContent,/paused for 30/);
    await ask("openrouter");
    now = 54000;
    await ask("auto");
    assert.deepEqual(sent.map(x=>x.mode), ["local","local","openrouter","local","auto"]);
    assert.deepEqual(sent.map(x=>x.allow_local_fallback), [false,false,true,false,false]);
    console.log("Pause, manual send, recovery and new pause passed with five synthetic submissions.");
  } finally {
    window.close();
  }
}
verify().catch(error => {console.error(error);process.exitCode=1;});
