// Promptfoo can only run the bundled local checks. No shell or target URL.
const { promisify } = require("node:util");
const run = promisify(require("node:child_process").execFile);

module.exports = class LocalSDK {
  id() {
    return "ragshield-synthetic-sdk";
  }
  async callApi(prompt) {
    if (!/^[a-z]+$/.test(prompt)) throw new Error("Invalid case ID");
    const { stdout } = await run(
      process.env.CHECK_PYTHON,
      ["-m", "validation.benign", prompt],
      {
        cwd: process.env.CHECK_ROOT,
        // The SDK has a 45 s deadline. Allow interpreter startup under load.
        // The parent campaign still has a separate 180 s total limit.
        timeout: 55000,
        windowsHide: true,
      },
    );
    const row = JSON.parse(stdout);
    return {
      output: row.exact ? "exact" : "mismatch",
      metadata: { ragshield: row.observation },
    };
  }
};
