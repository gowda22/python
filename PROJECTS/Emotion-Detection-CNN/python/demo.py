"""Analyze a photo or local webcam and write a live, readable report for VS Code."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, perf_counter
from uuid import uuid4

import cv2
import numpy as np

from competition import combine, plus_session, REORDER
from upgrade import COMPANION, score_batch
from vision import ROOT, LABELS, FaceCropper, load_classifier


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    try:
        os.replace(output.name, path)
    finally:
        Path(output.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", help="Analyze one picture instead of the webcam")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--previous", action="store_true", help="Use the previous seven-class model")
    mode.add_argument("--model", help="Compare an optional single-view Keras checkpoint")
    parser.add_argument("--report", type=Path, default=ROOT / "reports/latest.json")
    args = parser.parse_args()
    cnn = load_classifier(args.model or COMPANION)
    studio = not (args.previous or args.model)
    settings = json.loads((ROOT / "web/models/studio.json").read_text())
    plus = plus_session() if studio else None
    names = settings["labels"] if studio else LABELS
    weights = {key:np.asarray(settings[key]) for key in ("readout","readout_bias","matrix","bias","decision_weights")}
    cropper = FaceCropper()
    report = dict(schema_version="3.0", session_id=str(uuid4()), started_at=timestamp(), ended_at=None,
                  source="photo" if args.image else "camera", frame_count=0, faces_found=0, latest=None,
                  timeline=[], challenge_attempts=[],score_note="Normalized scores for visible facial expressions.")
    last_write = last_sample = float("-inf")

    def analyze(image):
        nonlocal last_write,last_sample
        start = perf_counter()
        face = cropper.locate(image,settings["crop_scale"] if studio else 1.12)
        now = timestamp()
        prediction = dict(time=now, status="no face", scores=None)
        label = "No face detected"
        if face is not None:
            (x,y,w,h), tensor = face
            scores = score_batch([cnn],tensor,1 if args.model else 4).numpy()
            if studio:
                gray = ((tensor+1)*127.5).reshape(1,1,64,64)
                raw,embedding = plus.run(None,{plus.get_inputs()[0].name:gray})
                raw = raw.reshape(1,8)[:,REORDER]
                adapted = embedding.reshape(1,-1) @ weights["readout"] + weights["readout_bias"]
                scores = combine(scores,raw,adapted,weights["matrix"],weights["bias"])*weights["decision_weights"]
                scores /= scores.sum()
            values=scores[0]
            first, second = np.argsort(values)[-2:][::-1]
            gap=float((values[first]-values[second])*100)
            prediction.update(status="face detected",source=report["source"],mode="balanced" if studio else ("custom" if args.model else "previous"),
                              top_expression=names[first],runner_up=names[second],margin_points=round(gap,2),
                              reading="close scores" if gap<12 else "clear lead",mean_brightness=round(float(((tensor+1)*127.5).mean())),
                              scores=dict(zip(names, map(float,values))),frame_size=list(image.shape[1::-1]),
                              face_box=dict(zip(("x","y","width","height"),map(int,(x,y,w,h)))))
            report["faces_found"]+=1
            label=f"{names[first]} {values[first]:.1%}"
            cv2.rectangle(image,(x,y),(x+w,y+h),(90,215,130),2)
        prediction["inference_ms"]=round((perf_counter()-start)*1000,1)
        report["latest"]=prediction
        report["frame_count"]+=1
        if monotonic()-last_sample>=1:
            report["timeline"].append(dict(time=now,expression=prediction.get("top_expression"),
                                           top_score=max(prediction["scores"].values()) if prediction["scores"] else None,
                                           mode=prediction.get("mode")))
            report["timeline"]=report["timeline"][-120:]
            last_sample=monotonic()
        if monotonic()-last_write>=2:
            write_report(args.report,report)
            last_write=monotonic()
        return label

    if args.image:
        image=cv2.imread(args.image)
        if image is None:
            parser.error("The image could not be read.")
        print(analyze(image))
    else:
        camera=cv2.VideoCapture(0)
        try:
            if not camera.isOpened():
                parser.error("Camera unavailable. Try --image web/sample.jpg.")
            while True:
                ok,image=camera.read()
                if not ok:break
                label=analyze(image)
                cv2.putText(image,label,(12,28),cv2.FONT_HERSHEY_SIMPLEX,.65,(100,240,150),2)
                cv2.imshow("Expression Studio - Q to stop",image)
                if cv2.waitKey(1)&0xFF==ord("q"):break
        finally:
            camera.release()
            cv2.destroyAllWindows()
    report["ended_at"]=timestamp()
    write_report(args.report,report)
    print(f"Open {args.report.resolve()} in VS Code.")


if __name__=="__main__":
    main()
