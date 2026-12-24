// Linked into solver.js (emcc --pre-js). solver.wasm uses WebAssembly SIMD;
// browsers without it get solver-nosimd.wasm: Safari before 16.4, and others on
// CPUs too old for it. Emscripten's loader itself needs Chrome 93, Firefox 92 or
// Safari 15.4, whose first two have SIMD. The bytes are a minimal module with SIMD instructions.
if (!WebAssembly.validate(new Uint8Array([
  0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0,
  10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11,
]))) {
  const locate = Module["locateFile"] || ((name, directory) => directory + name);
  Module["locateFile"] = (name, directory) =>
    locate(name.replace(/(-nosimd)?\.wasm$/, "-nosimd.wasm"), directory);
}
