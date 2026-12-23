"use strict";

const reportUI = id => document.getElementById(id);
let run = null;
let fileHandle = null;
let writeInProgress = false;
let pendingText = null;
let lastSampleAt = 0;
let lastWrittenAt = 0;
const iso = () => new Date().toISOString();
const cues = {
  Surprise:"Try raising both eyebrows and gently opening your mouth.",
  Fear:"Try widening your eyes and drawing your eyebrows together. Compare the result with Surprise.",
  Disgust:"Try wrinkling your nose and raising your upper lip.",
  Angry:"Try lowering your brows and bringing them together.",
  Sad:"Try raising your inner eyebrows and turning the corners of your mouth down slightly.",
  Happy:"Try a gentle smile, then a broad smile.",
  Neutral:"Relax your face and look straight at the camera.",
  Contempt:"Try raising one corner of your mouth. This experimental label comes from FER+."
};

function startReport(source) {
  run = {schema_version:"3.0",session_id:crypto.randomUUID(),started_at:iso(),ended_at:null,
    source, frame_count:0, faces_found:0, latest:null, timeline:[], challenge_attempts:[],
    score_note:"Scores describe visible expressions. Close scores can be ambiguous."};
  lastSampleAt=lastWrittenAt=0;
  reportUI("download").disabled = true;
  reportUI("jsonPreview").textContent = "Waiting for a frame.";
}

function refreshReport(flush=false) {
  if (!run) return;
  reportUI("download").disabled = !run.frame_count;
  const preview = {session_id:run.session_id, frame_count:run.frame_count, latest:run.latest,
                   last_attempt:run.challenge_attempts.at(-1) || null};
  reportUI("jsonPreview").textContent = JSON.stringify(preview,null,2);
  if (fileHandle && run.frame_count && (flush || Date.now()-lastWrittenAt>=2000)) {
    lastWrittenAt=Date.now();
    queueFile(JSON.stringify(run,null,2));
  }
}

function recordFrame(prediction, ms, live) {
  if (!run) return;
  run.frame_count++;
  if (prediction) run.faces_found++;
  run.latest=prediction ? {...prediction, status:"face detected", inference_ms:+ms.toFixed(1)} :
    {time:iso(),status:"no face",inference_ms:+ms.toFixed(1),scores:null};
  if (!live || Date.now()-lastSampleAt>=1000) {
    run.timeline.push({time:run.latest.time,expression:prediction?.top_expression || null,
      top_score:prediction ? prediction.scores[prediction.top_expression] : null,mode:prediction?.mode || null});
    if (run.timeline.length>120) run.timeline.shift();
    lastSampleAt=Date.now();
  }
  refreshReport(!live);
}

function finishReport() {
  if (run && !run.ended_at) {run.ended_at=iso();refreshReport(true);}
}

async function queueFile(text) {
  pendingText=text;
  if (writeInProgress || !fileHandle) return;
  writeInProgress=true;
  try {
    while (pendingText!==null && fileHandle) {
      const data=pendingText, handle=fileHandle;
      pendingText=null;
      const stream=await handle.createWritable();
      await stream.write(data);
      await stream.close();
      if (handle===fileHandle) reportUI("fileStatus").textContent="Updated "+handle.name+" · "+new Date().toLocaleTimeString();
    }
  } catch(error) {
    fileHandle=null;pendingText=null;
    reportUI("fileStatus").textContent="Writing stopped. Download JSON or choose the file again.";
  } finally {writeInProgress=false;}
}

const filename = () => "expression-report-"+(run?.started_at || iso()).replace(/[:.]/g,"-")+".json";
reportUI("connect").onclick=async()=>{
  try {
    fileHandle=await window.showSaveFilePicker({suggestedName:filename(),types:[
      {description:"JSON prediction report",accept:{"application/json":[".json"]}}]});
    reportUI("fileStatus").textContent="Connected to "+fileHandle.name+". Open this file in VS Code.";
    refreshReport(true);
  } catch(error) {
    if (error.name!=="AbortError") reportUI("fileStatus").textContent="File access is unavailable. Use Download JSON.";
  }
};
if (!window.showSaveFilePicker) {
  reportUI("connect").hidden=true;
  reportUI("fileStatus").textContent="Download the JSON file and open it in VS Code.";
} else reportUI("fileStatus").textContent="Choose a file in your VS Code project to update it as predictions arrive.";

reportUI("download").onclick=()=>{
  if (!run?.frame_count) return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(run,null,2)],{type:"application/json"}));
  const link=document.createElement("a"); link.href=url;link.download=filename();link.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
};
function showCue(){reportUI("cue").textContent=cues[reportUI("target").value];}
reportUI("target").onchange=showCue;showCue();
reportUI("checkAttempt").onclick=()=>{
  if (!run || !lastPrediction) return;
  const target=reportUI("target").value;
  const message=reportUI("attemptResult");
  if (!(target in lastPrediction.scores)) {message.textContent="Choose Studio mode to try Contempt.";return;}
  const attempt={time:iso(),frame_time:lastPrediction.time,target,detected:lastPrediction.top_expression,
    matched:target===lastPrediction.top_expression,target_score:lastPrediction.scores[target],mode:lastPrediction.mode};
  if (run.challenge_attempts.at(-1)?.frame_time===attempt.frame_time && run.challenge_attempts.at(-1)?.target===target) return;
  run.challenge_attempts.push(attempt);if(run.challenge_attempts.length>100)run.challenge_attempts.shift();
  message.textContent=`Target: ${target} · Model: ${attempt.detected} · Target score: ${(attempt.target_score*100).toFixed(1)}%`;
  refreshReport(true);
};
