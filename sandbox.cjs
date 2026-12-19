// A fresh QuickJS WASM runtime per execution. No guest bindings to Node or the OS.
const { getQuickJS } = require("quickjs-emscripten");
const { readFileSync } = require("node:fs");

async function run() {
  const code = readFileSync(0, "utf8");
  if (Buffer.byteLength(code) > 32768) throw Error("Program exceeds 32 KiB");
  const quick = await getQuickJS();
  const vm = quick.newContext();
  vm.runtime.setMemoryLimit(16 * 1024 * 1024);
  vm.runtime.setMaxStackSize(512 * 1024);
  const deadline = performance.now() + 1500;
  vm.runtime.setInterruptHandler(() => performance.now() >= deadline);
  const prelude = `
    let transcript = "";
    const console = { log(...values) {
      const text = values.map(x => typeof x === "string" ? x : JSON.stringify(x)).join(" ");
      transcript = (transcript + text + "\\n").slice(0,8192);
    }};
  `;
  try {
    const result = vm.evalCode(prelude + code + "\n;transcript", "program.js");
    if (result.error) {
      result.error.dispose();
      throw Error(
        performance.now() >= deadline
          ? "Time limit reached"
          : "JavaScript error or memory limit",
      );
    }
    const output = result.value.consume((handle) => vm.getString(handle));
    process.stdout.write(output.slice(0, 8192));
  } finally {
    vm.dispose();
  }
}
run().catch((error) => {
  process.stderr.write(error.message.slice(0, 240));
  process.exitCode = 1;
});
