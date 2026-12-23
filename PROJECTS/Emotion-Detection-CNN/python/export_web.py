"""Export the Mini-Xception graph and inference weights to TensorFlow.js."""

import argparse
import json
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / "models" / "expression.h5"


def export(destination, replacement=None, template=CHECKPOINT):
    destination.mkdir(parents=True, exist_ok=True)
    weights = []
    with h5py.File(template) as source, (destination / "expression.bin").open(
        "wb"
    ) as out:
        graph = json.loads(source.attrs["model_config"])
        for layer in graph["config"]["layers"]:
            name = layer["name"]
            group = source["model_weights"][name]
            original = group.attrs["weight_names"]
            arrays = (
                replacement.get_layer(name).get_weights()
                if replacement is not None
                else None
            )
            if arrays is not None and len(arrays) != len(original):
                raise ValueError(f"Weight count mismatch for {name}")
            for i, key in enumerate(original):
                key = key.decode() if isinstance(key, bytes) else key
                value = np.asarray(
                    group[key] if arrays is None else arrays[i], dtype="<f4"
                )
                if value.shape != group[key].shape:
                    raise ValueError(f"Weight shape mismatch for {key}")
                kind = key.split("/")[-1].split(":")[0]
                weights.append(
                    dict(
                        name=f"{name}/{kind}", shape=list(value.shape), dtype="float32"
                    )
                )
                out.write(value.tobytes())
    package = dict(
        format="layers-model",
        modelTopology=graph,
        weightsManifest=[dict(paths=["expression.bin"], weights=weights)],
    )
    (destination / "expression.json").write_text(
        json.dumps(package, separators=(",", ":"))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--keras",
        type=Path,
        help="Export a fine-tuned checkpoint instead of the bundled baseline",
    )
    parser.add_argument("--companion", action="store_true", help="Use the second architecture template and export path")
    args = parser.parse_args()
    model = None
    if args.keras:
        from tensorflow import keras

        model = keras.models.load_model(args.keras, compile=False)
    destination = ROOT / "web" / "models"
    if args.companion:
        export(destination / "companion", model, ROOT / "models" / "companion-start.h5")
    else:
        export(destination, model)
