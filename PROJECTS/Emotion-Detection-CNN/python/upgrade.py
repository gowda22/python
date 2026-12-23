"""Fine-tune a companion CNN and select a prediction method on PublicTest."""
import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import numpy as np
import tensorflow as tf
from tensorflow import keras

from train import batches, read_csv, read_parquet
from vision import LABELS, ROOT, TRAINED, load_classifier

COMPANION = ROOT / "training" / "companion.keras"
REPORT = ROOT / "training" / "comparison.json"


def views(x, count):
    result = [x]
    if count >= 2:
        result.append(tf.reverse(x, [2]))
    if count == 4:
        zoom = tf.image.resize(x[:, 4:60, 4:60, :], (64, 64))
        result.extend([zoom, tf.reverse(zoom, [2])])
    return result


def score_batch(models, x, count):
    """Average softmax outputs over the selected models and image views."""
    predictions = [m(v, training=False) for v in views(x, count) for m in models]
    return tf.add_n(predictions) / len(predictions)


def collect_views(model, dataset, count):
    @tf.function(reduce_retracing=True)
    def score(x):
        return [model(v, training=False) for v in views(x, count)]
    blocks = [[] for _ in range(count)]
    for x, _ in dataset:
        for block, values in zip(blocks, score(x)):
            block.append(values.numpy())
    return np.stack([np.concatenate(block) for block in blocks])


def train_companion(groups):
    keras.utils.set_random_seed(7)
    model = load_classifier(ROOT / "models" / "companion-start.h5")
    model.compile(optimizer=keras.optimizers.Adam(0.000075),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    history = model.fit(batches(groups["Training"], True), validation_data=batches(groups["PublicTest"]),
                        epochs=3, verbose=2, callbacks=[keras.callbacks.ModelCheckpoint(
                            COMPANION, monitor="val_accuracy", save_best_only=True)])
    return [float(v) for v in history.history["val_accuracy"]]


def summary(labels, prediction):
    guessed = prediction.argmax(axis=1)
    matrix = np.zeros((7, 7), dtype=int)
    np.add.at(matrix, (labels, guessed), 1)
    return {"correct": int(np.sum(guessed == labels)), "total": len(labels),
            "accuracy": float(np.mean(guessed == labels)), "confusion_matrix": matrix.tolist()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--train-companion", action="store_true")
    args = parser.parse_args()
    groups = read_parquet(args.dataset) if args.dataset.is_dir() else read_csv(args.dataset)
    history = train_companion(groups) if args.train_companion else None
    if not COMPANION.exists():
        raise SystemExit("Run with --train-companion to create the second checkpoint.")
    models = {"original": load_classifier(TRAINED), "companion": load_classifier(COMPANION)}
    validation = groups["PublicTest"]
    output = {name: collect_views(model, batches(validation), 4) for name,model in models.items()}
    candidates = []
    for names in [["original"], ["companion"], ["original", "companion"]]:
        for count in [1, 2, 4]:
            mean = np.mean([output[n][:count].mean(axis=0) for n in names], axis=0)
            candidates.append({"models": names, "views": count,
                               "validation_correct": int((mean.argmax(axis=1)==validation[1]).sum())})
    # Break validation ties in favor of fewer forward passes.
    chosen = max(candidates,key=lambda c:(c["validation_correct"],-len(c["models"])*c["views"]))
    print("Validation selection",chosen,flush=True)
    test = groups["PrivateTest"]
    predictions = {}
    for name in set(chosen["models"]) | {"original"}:
        predictions[name] = collect_views(models[name], batches(test), chosen["views"] if name in chosen["models"] else 1)
    baseline = summary(test[1], predictions["original"][0])
    final = summary(test[1], np.mean([predictions[n].mean(axis=0) for n in chosen["models"]],axis=0))
    report = {"labels": LABELS, "validation_total": len(validation[1]), "candidates": candidates,
              "selected": chosen, "baseline": baseline, "upgraded": final,
              "test_partition": "FER2013 PrivateTest", "training_examples":len(groups["Training"][1]),
              "companion_validation_by_epoch":history}
    REPORT.write_text(json.dumps(report,indent=2)+"\n")
    print("Previous:",baseline["correct"],"Selected:",final["correct"], "of",final["total"],flush=True)


if __name__ == "__main__":
    main()
