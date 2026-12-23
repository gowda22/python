// A complete project ZIP already contains the three large runtime assets.
// Source-only Vercel deployments restore them from pinned, verified releases.
import { createHash } from "node:crypto";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { dirname } from "node:path";

const sha = bytes => createHash("sha256").update(bytes).digest("hex");
async function fetchVerified(urls, expected) {
  for (const url of urls) {
    try {
      const response = await fetch(url, {signal:AbortSignal.timeout(90000)});
      if (!response.ok) throw Error(String(response.status));
      const data = Buffer.from(await response.arrayBuffer());
      if (sha(data) !== expected) throw Error("file hash mismatch");
      return data;
    } catch (error) {console.warn(url, error.message);}
  }
  throw Error("Could not obtain a verified model asset");
}
async function restore(path, expected, getBytes) {
  const current = await readFile(path).catch(()=>null);
  if (current && sha(current) === expected) return;
  const data = await getBytes();
  if (sha(data) !== expected) throw Error("Unexpected bytes for "+path);
  await mkdir(dirname(path), {recursive:true});
  await writeFile(path,data);
}
await Promise.all(Object.entries({
  "ort-wasm-simd.wasm":"6783fcd6647ce1b426a527c31412a9c40894552faa609e9c931b3239a3438071",
  "ort-wasm.wasm":"969afd00c79afead28a90b6acd01bd64abe4b5ac8bc9650c3dee3aefc6e0cea6"
}).map(([file,hash])=>restore("web/vendor/ort/"+file,hash,()=>fetchVerified([
  "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.17.3/dist/"+file,
  "https://unpkg.com/onnxruntime-web@1.17.3/dist/"+file
],hash))));
await restore("web/models/ferplus/model.onnx","3c799b49e1bb02c0fb7a810a673e9360dac435d3270ad5e79dc8dd882dfe99e6",async()=>{
  let data=await fetchVerified([
    "https://media.githubusercontent.com/media/onnx/models/main/validated/vision/body_analysis/emotion_ferplus/model/emotion-ferplus-8.onnx",
    "https://huggingface.co/onnxmodelzoo/emotion-ferplus-8/resolve/main/emotion-ferplus-8.onnx"
  ],"a2a2ba6a335a3b29c21acb6272f962bd3d47f84952aaffa03b60986e04efa61c");
  const patch=JSON.parse(await readFile("models/ferplus-graph-patch.json","utf8"));
  for (const [start,end,addition] of patch.reverse()) {
    data=Buffer.concat([data.subarray(0,start),Buffer.from(addition,"base64"),data.subarray(end)]);
  }
  return data;
});
console.log("Expression Studio assets verified");
