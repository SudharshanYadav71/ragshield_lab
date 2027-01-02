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
    window.Date.now = () => 1798675180000 + now;
    let quotaCalls = 0;
    window.fetch = async (url, options) => {
      if (url === "/api/openrouter/quota") {
        assert.equal(options.body, "{}");
        quotaCalls++;
        return {ok:true,json:async()=>({free_quota:{remaining:49,limit:50}, interactive_provider:{state:"ready"}})};
      }
      if (url === "/api/status") return {ok:true,json:async()=>({
        user:"Demo",openrouter:true,policy:"v2",free_quota:{remaining:0,limit:50},
        interactive_provider:{state:"rate_limit",retry_after_s:20}
      })};
      assert.equal(url,"/api/chat");
      const draft = JSON.parse(options.body);
      sent.push(draft);
      return {ok:true,json:async()=>({mode:draft.mode,status:"no_evidence",retry_after_s:draft.mode==="openrouter"?30:undefined})};
    };
    window.eval(read("chat.js"));
    await new Promise(resolve=>setImmediate(resolve));
    const ideas = new Set();
    for (let page = 0; page < 5; page++) {
      const buttons = $("topics").querySelectorAll("button");
      assert.equal(buttons.length, 4);
      for (const button of buttons) ideas.add(button.textContent);
      $("shuffle").click();
    }
    assert.equal(ideas.size, 20);
    const policy = $("topics").querySelector("button");
    assert.match(policy.textContent, /Work policy/);
    assert.equal($("mode").value, "local");
    await policy.onclick();
    assert.equal(sent.length, 1);
    assert.equal(sent[0].question, "What is our work policy?");
    assert.equal(sent[0].mode, "local");
    sent.length = 0;
    $("new").click();
    console.log("Work policy shortcut and 20 distinct suggestions passed.");
    async function ask(mode) {
      $("mode").value = mode;
      await $("mode").onchange();
      $("question").value = "Where is the handbook?";
      await $("send").onclick();
    }
    await ask("openrouter");
    assert.match($("externalMode").textContent,/All 50 free requests used today.*20 s left/);
    assert.equal($("question").value,"Where is the handbook?");
    assert.equal($("send").disabled,true);
    assert.equal(sent.length,0);
    assert.equal(quotaCalls,0);
    await ask("auto");
    assert.match($("chat").textContent,/stayed local/);
    now = 21000;
    await ask("openrouter");
    assert.equal(quotaCalls,1);
    assert.match($("externalMode").textContent,/30 s left/);
    await ask("openrouter");
    now = 54000;
    await ask("auto");
    assert.deepEqual(sent.map(x=>x.mode), ["local","openrouter","auto"]);
    assert.deepEqual(sent.map(x=>x.allow_local_fallback), [false,false,false]);
    assert.deepEqual(sent.map(x=>x.allow_provider_retry), [false,true,false]);
    console.log("Quota, draft preservation, explicit remote-only mode and Auto recovery passed.");
    const id = "a4cbe712".repeat(4);
    const copied = [];
    Object.defineProperty(window.navigator,"clipboard",{value:{writeText:async value=>copied.push(value)}});
    const privacy = {mode:"local",status:"no_evidence",policy:"v2",trace:{
      id, question:"allow",pipeline:"no_authorized_evidence",privacy_guidance:true,
      feedback_recorded:true,retrieved_ids:[],
    }};
    window.fetch = async () => ({ok:true,json:async()=>privacy});
    await ask("local");
    const first = $("chat").querySelector("article:last-child details");
    assert.match(first.textContent,/Privacy guidance only/);
    assert.doesNotMatch(first.textContent,/No accessible handbook match|Instruction hierarchy/);
    await first.querySelector(".traceCopy").onclick();
    assert.deepEqual(copied,[id]);
    first.open = true;
    await new Promise(resolve=>setTimeout(resolve,20));
    window.fetch = async () => ({ok:true,json:async()=>({
      mode:"openrouter",status:"answered",policy:"v2",answer:"Sample.",source:{title:"Guide",id:"guide"},
      provider_attempts:2,retry_reason:"slow",
      trace:{id,question:"allow",pipeline:"approved_answer",retrieved_ids:["guide"],
        hierarchy_verified:true,output_guard:"allow",citation_range:{first:1,last:1}},
    })});
    await ask("openrouter");
    const traces = $("chat").querySelectorAll("details");
    assert.equal(traces[0].open,true);
    assert.match(traces[1].textContent,/Verified in the prepared model context/);
    assert.match(traces[1].textContent,/Exact quote · Sentence 1/);
    assert.match(traces[1].textContent,/First attempt took too long/);
    assert.match($("chat").textContent,/OpenRouter answered on the second attempt/);
    assert.equal(traces[1].querySelector(".traceCopy"),null);
    window.fetch = async()=>({ok:true,json:async()=>({
      mode:"local",status:"no_evidence",policy:"v2",guidance:"Check with People Operations.",
      trace:{id,question:"allow",pipeline:"no_authorized_evidence",benefit_gap:true,
        feedback_recorded:true,retrieved_ids:[]},
    })});
    await ask("local");
    const gap = $("chat").querySelector("article:last-child details");
    assert.match(gap.textContent,/No article confirmed the specific benefit/);
    assert.match(gap.textContent,/Automatic feedback/);
    assert.ok(gap.querySelector(".traceCopy"));
    console.log("Privacy guidance, request copy, preserved trace and hierarchy display passed.");
  } finally {
    window.close();
  }
}
verify().catch(error => {console.error(error);process.exitCode=1;});
