"use strict";

function cnnScores(tf, network, pixels) {
  return tf.tidy(() => {
    const image = tf.tensor4d(pixels, [1, 64, 64, 1]);
    const center = tf.slice(image, [0, 4, 4, 0], [1, 56, 56, 1]);
    const zoom = tf.image.resizeBilinear(center, [64, 64], false, true);
    const four = tf.concat([image, tf.reverse(image,[2]), zoom, tf.reverse(zoom,[2])],0);
    return Array.from(network.predict(four).mean(0).dataSync());
  });
}

function softmax(values) {
  const high = Math.max(...values);
  const exp = values.map(v => Math.exp(v-high));
  const sum = exp.reduce((a,b) => a+b,0);
  return exp.map(v => v/sum);
}

function centered(values) {
  const mean = values.reduce((a,b) => a+b,0)/values.length;
  return values.map(v => v-mean);
}

let plusPromise;
function getPlus() {
  if (!plusPromise) plusPromise = (async () => {
    ort.env.wasm.numThreads = 1;
    ort.env.wasm.wasmPaths = new URL("vendor/ort/", document.baseURI).href;
    return ort.InferenceSession.create("models/ferplus/model.onnx", {executionProviders:["wasm"]});
  })().catch(error => {plusPromise = null; throw error;});
  return plusPromise;
}

async function inferExpression(tf, classifier, pixels, mode) {
  const old = cnnScores(tf, classifier.network, pixels);
  if (mode === "previous") return old;
  const plus = await getPlus();
  const gray = Float32Array.from(pixels, v => (v+1)*127.5);
  const input = new ort.Tensor("float32",gray,[1,1,64,64]);
  const result = await plus.run({[plus.inputNames[0]]:input});
  const tensor = result[plus.outputNames[0]];
  const raw = [4,5,6,1,3,2,0,7].map(i => tensor.data[i]);
  const embedding = result["ReLU670_Output_0"];
  const adapted = classifier.report.readout_bias.slice();
  for (let i=0; i<embedding.data.length; i++) {
    const value = embedding.data[i], row = classifier.report.readout[i];
    for (let j=0; j<adapted.length; j++) adapted[j] += value*row[j];
  }
  embedding.dispose?.(); tensor.dispose?.(); input.dispose?.();
  const features = centered(old.map(v => Math.log(Math.max(1e-7,v)))).concat(centered(raw), centered(adapted));
  const logits = classifier.report.bias.slice();
  features.forEach((feature,i) => logits.forEach((_,j) => {logits[j] += feature*classifier.report.matrix[i][j];}));
  const contempt = softmax(raw)[7];
  const scores=softmax(logits).map(v => v*(1-contempt)).concat(contempt);
  const adjusted=scores.map((v,i)=>v*classifier.report.decision_weights[i]);
  const total=adjusted.reduce((a,b)=>a+b,0);
  return adjusted.map(v=>v/total);
}
