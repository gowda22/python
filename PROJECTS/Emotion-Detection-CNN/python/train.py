"""Train Mini-Xception with FER2013's original train, validation and test partitions."""

import argparse
import csv
import json
import os
from pathlib import Path

import numpy as np

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
import tensorflow as tf
from tensorflow import keras

from vision import LABELS, load_classifier


def read_csv(path):
    groups = {name: ([], []) for name in ("Training", "PublicTest", "PrivateTest")}
    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            pixels = np.fromstring(row["pixels"], dtype=np.uint8, sep=" ")
            label = int(row["emotion"])
            if pixels.size != 2304 or not 0 <= label < len(LABELS):
                raise ValueError("Invalid FER2013 row")
            images, labels = groups[row["Usage"]]
            images.append(pixels.reshape(48, 48, 1))
            labels.append(label)
    if not all(v[0] for v in groups.values()):
        raise ValueError("The CSV must include Training, PublicTest and PrivateTest.")
    return {name: (np.stack(x), np.array(y)) for name, (x, y) in groups.items()}


def read_parquet(folder):
    """Load the three FER2013 image/label parquet files from the documented mirror."""
    import cv2
    import pyarrow.parquet as pq

    groups = {}
    for group, prefix in [
        ("Training", "train"),
        ("PublicTest", "publicTest"),
        ("PrivateTest", "privateTest"),
    ]:
        matches = sorted(folder.glob(prefix + "*.parquet"))
        if len(matches) != 1:
            raise ValueError(f"Expected one {prefix} parquet file in {folder}")
        images, labels = [], []
        for batch in pq.ParquetFile(matches[0]).iter_batches(batch_size=128):
            for row in batch.to_pylist():
                image = cv2.imdecode(
                    np.frombuffer(row["image"]["bytes"], dtype=np.uint8),
                    cv2.IMREAD_GRAYSCALE,
                )
                if (
                    image is None
                    or image.shape != (48, 48)
                    or not 0 <= row["label"] < len(LABELS)
                ):
                    raise ValueError(f"Invalid FER2013 row in {group}")
                images.append(image[..., None])
                labels.append(row["label"])
        groups[group] = (np.stack(images), np.array(labels))
    return groups


def batches(data, training=False):
    images, labels = data
    ds = tf.data.Dataset.from_tensor_slices((images, labels))
    if training:
        ds = ds.shuffle(len(labels), seed=42)
    augment = keras.Sequential(
        [
            keras.layers.RandomFlip("horizontal", seed=42),
            keras.layers.RandomRotation(0.035, seed=43),
        ]
    )

    def prepare(x, y):
        x = tf.image.resize(x, [64, 64]) / 127.5 - 1
        return (augment(x, training=True) if training else x), y

    return ds.batch(64).map(prepare, num_parallel_calls=2).prefetch(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "dataset", type=Path, help="FER2013 CSV, or folder of parquet splits"
    )
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument(
        "--from-scratch", action="store_true", help="Initialize all kernels randomly"
    )
    parser.add_argument("--output", type=Path, default=Path("run"))
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("--epochs must be at least 1")
    keras.utils.set_random_seed(42)
    groups = (
        read_parquet(args.dataset) if args.dataset.is_dir() else read_csv(args.dataset)
    )
    model = load_classifier()
    if args.from_scratch:
        model = keras.models.clone_model(model)
    model.compile(
        optimizer=keras.optimizers.Adam(0.001 if args.from_scratch else 0.0001),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    args.output.mkdir(parents=True, exist_ok=True)
    checkpoint = args.output / "best.keras"
    model.fit(
        batches(groups["Training"], True),
        validation_data=batches(groups["PublicTest"]),
        epochs=args.epochs,
        callbacks=[
            keras.callbacks.ModelCheckpoint(
                checkpoint, monitor="val_accuracy", save_best_only=True
            ),
            keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=5),
        ],
    )
    best = keras.models.load_model(checkpoint, compile=False)
    labels = groups["PrivateTest"][1]
    predicted = best.predict(batches(groups["PrivateTest"]), verbose=0).argmax(axis=1)
    matrix = tf.math.confusion_matrix(labels, predicted, num_classes=7).numpy()
    report = {
        "initialization": "random" if args.from_scratch else "pretrained FER2013",
        "test_partition": "PrivateTest",
        "counts": {k: len(v[1]) for k, v in groups.items()},
        "accuracy": float(np.mean(predicted == labels)),
        "labels": LABELS,
        "confusion_matrix": matrix.tolist(),
    }
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
