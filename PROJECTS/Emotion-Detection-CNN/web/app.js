"use strict";
const el = id => document.getElementById(id);
const frame = el("frame"),
  ctx = frame.getContext("2d");
const input = document.createElement("canvas");
const sourceCtx = input.getContext("2d", {
  willReadFrequently: true
});
const crop = document.createElement("canvas");
crop.width = crop.height = 64;
const cropCtx = crop.getContext("2d", {
  willReadFrequently: true
});
const labels = ["Angry", "Disgust", "Fear", "Happy", "Sad", "Surprise", "Neutral", "Contempt"];
const rows = labels.map(name => {
  const row = document.createElement("div");
  row.className = "score";
  row.innerHTML = '<span class="name"></span><div class="track"><div class="fill"></div></div><span class="value"></span>';
  row.children[0].textContent = name;
  el("scores").append(row);
  return row;
});
let epoch = 0,
  stream = null,
  modelPromise = null,
  result = null,
  timer = 0,
  lastTime = 0;
let hasFrame = false,
  pendingCamera = false;
let lastPrediction = null, modeRevision = 0;
let referenceScores = null;
const grayCtx = el("gray").getContext("2d");
const current = id => id === epoch;

function clearReference() {
  referenceScores = null;
  el("reference").textContent = "Use relaxed face as reference";
  el("change").textContent = "";
}

function updateReference() {
  el("referenceTools").hidden = !stream;
  el("reference").disabled = !stream || !lastPrediction;
  if (!referenceScores || !lastPrediction) return;
  const changes = Object.keys(lastPrediction.scores).map(name => lastPrediction.scores[name] - referenceScores[name]);
  const increase = Math.max(...changes);
  el("change").textContent = increase < 0.02 ? "Scores are close to your reference." :
    `Largest rise from your reference: ${Object.keys(lastPrediction.scores)[changes.indexOf(increase)]} +${(100*increase).toFixed(1)} percentage points.`;
}

function clearInspection() {
  el("attemptResult").textContent = "A detected face is needed to record an attempt.";
  clearReference();
  el("reference").disabled = true;
  lastPrediction = null;
  el("checkAttempt").disabled = true;
  grayCtx.clearRect(0, 0, 64, 64);
  el("inspectMessage").textContent = "The aligned grayscale crop appears here after detection.";
  el("marginNote").textContent = "Waiting for a face.";
}

async function readReport() {
  const response = await fetch("models/studio.json");
  if (!response.ok) throw Error("The model report could not load. Try the sample again.");
  const report = await response.json();
  const before = report.test_before, after = report.test_after;
  const pct = n => (n*100).toFixed(2)+"%";
  const named = [5,2,1].map(i => `${labels[i]} ${pct(before.recall[i])} → ${pct(after.recall[i])}`);
  el("testSummary").textContent = `FER2013 PrivateTest · ${after.total.toLocaleString()} labeled face crops. Recall: ${named.join("; ")}. Overall accuracy: ${pct(before.accuracy)} → ${pct(after.accuracy)}. Contempt is a FER+ output and has no labeled examples in this seven-class benchmark.`;
  const body = el("classResults");
  body.replaceChildren();
  labels.slice(0,7).forEach((label,i) => {
    const tr = body.insertRow();
    const total = after.confusion_matrix[i].reduce((a,b)=>a+b,0);
    for (const value of [label,total,before,after]) {
      tr.insertCell().textContent = typeof value === "object" ? (value.confusion_matrix[i][i]*100/total).toFixed(1)+"%" : value;
    }
  });
  const showStudy = () => {
    const target = el("studyLabel").value;
    const i = labels.indexOf(target);
    const row = after.confusion_matrix[i];
    const total = row.reduce((sum, n) => sum + n, 0);
    const errors = labels.map((name,j) => ({name, count:j===i ? 0 : row[j]})).sort((a,b)=>b.count-a.count);
    el("studyResult").textContent = `Of ${total} faces labeled ${target}, Studio identified ${row[i]} correctly. The most common mix-ups were ${errors[0].name} (${errors[0].count}) and ${errors[1].name} (${errors[1].count}).`;
  };
  el("studyLabel").onchange = showStudy;
  showStudy();
  return report;
}

function showScores(values) {
  const best = values ? values.indexOf(Math.max(...values)) : -1;
  el("prediction").textContent = best < 0 ? "Waiting" : labels[best];
  el("topScore").textContent = best < 0 ? "—" : (values[best] * 100).toFixed(1) + "%";
  rows.forEach((row, i) => {
    const available = values && i < values.length;
    const pct = available ? values[i] * 100 : 0;
    row.classList.toggle("winner", i === best);
    row.querySelector(".fill").style.width = pct + "%";
    row.lastChild.textContent = available ? pct.toFixed(1) + "%" : "—";
  });
}

function beginSource(tag, info) {
  const id = ++epoch;
  finishReport();
  if (tag !== "Camera off") startReport(tag);
  if (tag!=="Sample portrait") el("sample").selectedIndex=-1;
  clearInspection();
  clearTimeout(timer);
  if (stream) stream.getTracks().forEach(track => track.stop());
  stream = null;
  el("referenceTools").hidden = true;
  pendingCamera = false;
  el("video").srcObject = null;
  el("video").hidden = true;
  el("camText").textContent = "Start camera";
  el("sourceTag").textContent = tag;
  el("frameInfo").textContent = info;
  lastTime = 0;
  result = null;
  hasFrame = false;
  ctx.clearRect(0, 0, frame.width, frame.height);
  showScores(null);
  el("count").textContent = el("latency").textContent = el("rate").textContent = "—";
  return id;
}
async function models() {
  if (!modelPromise) modelPromise = (async () => {
    if (!window.faceapi) throw Error("The vision library could not load. Refresh the page.");
    const tf = faceapi.tf;
    await tf.ready();
    const report = await readReport();
    const [,,network] = await Promise.all([
      faceapi.nets.tinyFaceDetector.loadFromUri("models"),
      faceapi.nets.faceLandmark68TinyNet.loadFromUri("models"),
      tf.loadLayersModel("models/companion/expression.json")
    ]);
    return {network, report, cropScale:report.crop_scale || 1.12};

  })().catch(error => {
    modelPromise = null;
    throw error;
  });
  return modelPromise;
}

function capture(source) {
  const w = source.videoWidth || source.naturalWidth,
    h = source.videoHeight || source.naturalHeight;
  if (!w || !h) throw Error("The image has no readable frame.");
  const scale = Math.min(1, 720 / Math.max(w, h));
  input.width = Math.max(1, Math.round(w * scale));
  input.height = Math.max(1, Math.round(h * scale));
  sourceCtx.drawImage(source, 0, 0, input.width, input.height);
  hasFrame = true;
}

function render() {
  if (!hasFrame) return;
  frame.width = input.width;
  frame.height = input.height;
  if (!stream) ctx.drawImage(input, 0, 0);
  if (!result) return;
  const {
    x,
    y,
    width: w,
    height: h
  } = result.detection.box;
  const s = Math.min(w, h) * 0.14;
  ctx.strokeStyle = "#c7ff83";
  ctx.lineWidth = Math.max(2, frame.width / 170);
  for (const [a, b, dx, dy] of [
      [x, y, 1, 1],
      [x + w, y, -1, 1],
      [x, y + h, 1, -1],
      [x + w, y + h, -1, -1]
    ]) {
    ctx.beginPath();
    ctx.moveTo(a + dx * s, b);
    ctx.lineTo(a, b);
    ctx.lineTo(a, b + dy * s);
    ctx.stroke();
  }
  if (el("points").checked) {
    ctx.fillStyle = "#e0ff9c";
    for (const p of result.landmarks.positions) {
      ctx.beginPath();
      ctx.arc(p.x, p.y, Math.max(1, w / 115), 0, 2 * Math.PI);
      ctx.fill();
    }
  }
}

function eyeCenter(points) {
  return {
    x: points.reduce((s, p) => s + p.x, 0) / points.length,
    y: points.reduce((s, p) => s + p.y, 0) / points.length
  };
}

async function predict(classifier, detection, id, revision) {
  const left = eyeCenter(detection.landmarks.getLeftEye()),
    right = eyeCenter(detection.landmarks.getRightEye());
  const angle = Math.atan2(right.y - left.y, right.x - left.x);
  const box = detection.detection.box,
    size = Math.max(box.width, box.height) * (el("mode").value === "balanced" ? classifier.cropScale : 1.12);
  cropCtx.save();
  cropCtx.fillStyle = "#777";
  cropCtx.fillRect(0, 0, 64, 64);
  cropCtx.translate(32, 32);
  cropCtx.scale(64 / size, 64 / size);
  cropCtx.rotate(-angle);
  cropCtx.drawImage(input, -(box.x + box.width / 2), -(box.y + box.height / 2));
  cropCtx.restore();
  const rgba = cropCtx.getImageData(0, 0, 64, 64).data,
    pixels = new Float32Array(4096);
  const preview = grayCtx.createImageData(64,64);
  let brightness=0;
  for (let i = 0; i < pixels.length; i++) {
    pixels[i] = (0.299 * rgba[4 * i] + 0.587 * rgba[4 * i + 1] + 0.114 * rgba[4 * i + 2]) / 127.5 - 1;
    const gray = (pixels[i]+1)*127.5;
    brightness += gray;
    preview.data.fill(Math.round(gray),4*i,4*i+3);
    preview.data[4*i+3]=255;
  }
  grayCtx.putImageData(preview,0,0);
  brightness = Math.round(brightness/pixels.length);
  const lighting = brightness < 70 ? "Low light. Try facing a window." : brightness > 200 ? "Bright crop. Try softer light." : "Midrange brightness.";
  el("inspectMessage").textContent = `Mean brightness ${brightness}/255. ${lighting}`;
  const mode = el("mode").value;
  const values = await inferExpression(faceapi.tf, classifier, pixels, mode);
  if (!current(id) || revision !== modeRevision) return null;
  const ranked = labels.slice(0,values.length).map((name,i)=>({name,score:values[i]})).sort((a,b)=>b.score-a.score);
  const gap=(ranked[0].score-ranked[1].score)*100;
  el("marginNote").textContent = `Next closest: ${ranked[1].name} · ${(ranked[1].score*100).toFixed(1)}%. ${gap<12 ? "The two leading scores are close." : ""}`;
  lastPrediction = {time:new Date().toISOString(), source:el("sourceTag").textContent, model:"Expression Studio", mode,
                    top_expression:ranked[0].name, runner_up:ranked[1].name, margin_points:+gap.toFixed(2),
                    reading:gap<12 ? "close scores" : "clear lead", mean_brightness:brightness,
                    face_box:{x:box.x,y:box.y,width:box.width,height:box.height}, frame_size:[input.width,input.height], scores:Object.fromEntries(ranked.map(r=>[r.name,r.score]))};
  el("checkAttempt").disabled=false;
  updateReference();
  return values;
}
async function analyze(id, source, live) {
  const classifier = await models();
  if (!current(id)) return;
  capture(source);
  const start = performance.now();
  const found = await faceapi.detectSingleFace(input, new faceapi.TinyFaceDetectorOptions({
    inputSize: live ? 224 : 320,
    scoreThreshold: 0.36
  })).withFaceLandmarks(true);
  if (!current(id)) return;
  result = found;
  const revision = modeRevision;
  const values = found ? await predict(classifier, found, id, revision) : null;
  if (!current(id)) return;
  if (revision !== modeRevision) {
    if (live) timer=setTimeout(()=>analyze(id,source,true).catch(e=>fail(id,e)),16);
    return;
  }
  const now = performance.now();
  showScores(values);
  render();
  el("count").textContent = found ? "1 FACE ANALYZED" : "NO FACE FOUND";
  if (!found) { clearInspection(); el("prediction").textContent = "No face"; }
  el("latency").textContent = Math.round(now - start) + " ms";
  el("rate").textContent = live && lastTime ? (1000 / (now - lastTime)).toFixed(1) + " fps" : "—";
  el("notice").textContent = found ? (live ? "Live camera · analyzing one face at a time." : "Analysis complete. Try another photo or start your camera.") : "No face detected. Try a well-lit, front-facing portrait.";
  recordFrame(found ? lastPrediction : null, now-start, live);
  lastTime = now;
  if (live && current(id)) timer = setTimeout(() => analyze(id, source, true).catch(e => fail(id, e)), 16);
}

function fail(id, error) {
  if (!current(id)) return;
  if (stream || pendingCamera) beginSource("Camera off", "CAMERA / OFF");
  clearInspection(); showScores(null);
  el("notice").textContent = error.message || "The image could not be analyzed. Please try again.";
}
async function photo(file, samplePath = "sample.jpg") {
  const sampleSelect=el("sample");
  if (!file) sampleSelect.value=samplePath;
  const sampleName=sampleSelect.selectedOptions[0]?.textContent || "Sample";
  const id = beginSource(file ? "Uploaded photo" : "Sample portrait", file ? "PHOTO / UPLOAD" : "SAMPLE / "+sampleName.toUpperCase());
  el("notice").textContent = "Preparing image and loading models…";
  if (file && file.size > 25 * 1024 * 1024) return fail(id, Error("Choose an image smaller than 25 MB."));
  const url = file ? URL.createObjectURL(file) : samplePath;
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    if (!current(id)) return;
    capture(img);
    render();
    await analyze(id, img, false);
  } catch (error) {
    fail(id, error.name === "EncodingError" ? Error("This image could not be opened. Try a JPG, PNG or WebP photo.") : error);
  } finally {
    if (file) URL.revokeObjectURL(url);
  }
}
async function camera() {
  if (stream || pendingCamera) {
    beginSource("Camera off", "CAMERA / OFF");
    el("notice").textContent = "Camera stopped.";
    return;
  }
  const id = beginSource("Live camera", "CAMERA / LIVE");
  pendingCamera = true;
  el("camText").textContent = "Stop camera";
  el("notice").textContent = "Waiting for camera permission…";
  try {
    if (!navigator.mediaDevices?.getUserMedia) throw Error("Camera access requires HTTPS or localhost. You can upload a photo.");
    const next = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: "user",
        width: {
          ideal: 640
        },
        height: {
          ideal: 480
        }
      },
      audio: false
    });
    if (!current(id)) {
      next.getTracks().forEach(track => track.stop());
      return;
    }
    stream = next;
    pendingCamera = false;
    stream.getVideoTracks()[0].addEventListener("ended", () => fail(id, Error("Camera disconnected. Reconnect it or upload a photo.")));
    const video = el("video");
    video.srcObject = stream;
    await video.play();
    if (!current(id)) return;
    video.hidden = false;
    el("notice").textContent = "Analyzing the camera frame…";
    await analyze(id, video, true);
  } catch (error) {
    const message = {
      NotAllowedError: "Camera permission was denied. Allow camera access or upload a photo.",
      NotFoundError: "No camera was found. Upload a photo or use the sample.",
      NotReadableError: "Camera is in use. Close the other camera app or upload a photo."
    } [error.name];
    fail(id, message ? Error(message) : error);
  }
}
el("upload").onclick = () => el("file").click();
el("file").onchange = e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (file) photo(file);
};
el("sample").onchange = event => photo(null,event.target.value);
el("camera").onclick = camera;
el("points").onchange = render;
el("reference").onclick = () => {
  if (!stream || !lastPrediction) return;
  if (referenceScores) clearReference();
  else {
    referenceScores = {...lastPrediction.scores};
    el("reference").textContent = "Clear reference";
    updateReference();
  }
};
el("mode").onchange = async () => {
  const revision = ++modeRevision, id = epoch;
  clearReference();
  lastPrediction = null;
  el("reference").disabled = el("checkAttempt").disabled = true;
  el("classCount").textContent = el("mode").value === "balanced" ? "8 expressions" : "7 expressions";
  rows[7].hidden = el("mode").value === "previous";
  if (stream || !result) return;
  try {
    const classifier = await models();
    if (!current(id) || revision !== modeRevision || !result) return;
    const start = performance.now();
    const values = await predict(classifier, result, id, revision);
    if (!values) return;
    showScores(values);
    const ms = performance.now()-start;
    el("latency").textContent = Math.round(ms)+" ms (rescore)";
    recordFrame(lastPrediction, ms, false);
  } catch(error) {fail(id,error);}
};
window.addEventListener("pagehide", () => beginSource("Camera off", "CAMERA / OFF"));
window.addEventListener("pageshow", e => {
  if (e.persisted) photo();
});
photo();
