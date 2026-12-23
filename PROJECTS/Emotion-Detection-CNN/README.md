# Expression Studio

[Gowda V L’s live demo](https://gowda-expression-lab.vercel.app/) recognizes eight visible facial expressions in a photo or webcam stream. Try a pose, compare two models on the same photo, and see how closely the two leading scores match. A browser session runs entirely on your device after it downloads the models.

## GitHub source checkout

This repository folder contains the original Python training/inference code, browser application, model architecture manifests, benchmark results, licenses, and a compressed copy of the trained Studio classifier. Large weights, third-party runtimes and sample assets are excluded from Git; their expected hashes are pinned in `asset-manifest.json` and `build.mjs`.

Run from this folder using Node 20+:

```sh
node restore-assets.mjs
node build.mjs
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

The restoration step checks the existing files, then tries exact assets from the recorded live demo and model upstream; it refuses mismatched hashes. If a download is unavailable or the deployment changes, restore the missing paths from the original saved `gowda-emotion-detection-cnn.zip`. Historical optional `training/*.keras` checkpoint binaries and demo-kit screenshots are also available in the original archive rather than in this source checkout. Training and model evaluation scripts are included. No live site was changed by this repository upload.

## Start on Windows with VS Code

1. Extract the ZIP. In VS Code choose **File → Open Folder** and open the inner **expression-lab** folder.
2. Open the live demo in Chrome or Edge. Under **Prediction report**, click **Choose JSON file** and save it as **reports/live.json** inside your project. Open that same file in VS Code and leave the editor tab unmodified.
3. Choose **Studio · 8 expressions** and click **Start camera**, or upload one front-facing portrait. Start with a relaxed face. Use **Use relaxed face as reference** to see which score rises the most when you change pose.
4. Under **Expression challenge**, choose a pose, try it and click **Check this frame**. The selected pose records your intended label for comparison. It never changes the prediction.
5. Click **Stop camera** to finish the session. Read **latest**, **scores**, **runner_up**, **margin_points**, **timeline** and **challenge_attempts** in VS Code. A score gap below 12 percentage points is flagged as close. This is a display rule, not a calibrated probability of error.
6. If your browser offers **Download JSON** only, download the session and open it in VS Code. Each new photo or camera session starts a fresh report. Choose another file or download first to keep a previous session. See **reports/example-prediction.json** for a real sample report.

## Run without internet at the competition

The complete ZIP includes the models, web runtimes and sample images. If using GitHub source, first complete the asset restoration steps above while online. With Python 3 installed, open a VS Code terminal in **expression-lab** and run:

```powershell
py -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open **http://localhost:8000** in your browser and keep the terminal running. On Linux/macOS use **python3** in place of **py**. Alternatively, in VS Code choose **Terminal → Run Task → Run Expression Studio**. The camera requires a secure context such as localhost or HTTPS.

## Inside a prediction

A face detector chooses one face. An eye landmark model straightens its crop and resizes it to 64 × 64 grayscale pixels. Mini-Xception scores four views including mirrored and zoomed crops. A second CNN, FER+, produces eight scores and 1,024 learned image features. A seven-class classifier trained on 28,709 FER2013 training faces learns from those features. A final layer combines the model outputs. Studio takes its eighth label, **Contempt**, from FER+. The displayed scores incorporate decision weights selected on validation data and sum to one.

The face crop, mean brightness, next-closest expression and score gap help explain difficult cases. The app describes visible facial expressions. Someone’s feelings can differ from what their face looks like. No image or audio is included in the JSON report.

## What improved

On the same **3,589 FER2013 PrivateTest** crops, the two models achieved the following recall. Recall counts how many of the faces labeled with an expression were recognized correctly.

| Labeled expression | Images | Previous | Studio |
| --- | ---: | ---: | ---: |
| Angry | 491 | 57.8% | 53.0% |
| Disgust | 55 | 69.1% | 76.4% |
| Fear | 528 | 43.9% | 51.3% |
| Happy | 879 | 88.9% | 88.5% |
| Sad | 594 | 58.9% | 50.8% |
| Surprise | 416 | 80.8% | 84.4% |
| Neutral | 626 | 67.4% | 65.0% |

Overall accuracy was **2,411/3,589 (67.18%)** for Studio and **2,443/3,589 (68.07%)** for Previous. Studio prioritizes Fear, Disgust and Surprise. Angry and Sad declined most. Contempt has no labeled examples in this seven-class test. The app’s benchmark explorer displays which labels the classifier confuses, using counts from the full confusion matrix.

We also placed 18 face crops per expression in simulated camera frames. Face detection found 112 of 126 test faces. Including missed detections, Studio got **69/126** correct and Previous got **59/126**. For the three target expressions combined, the count rose from **16/54 to 25/54**. This small test checks detection and alignment. Real webcam accuracy still depends on the person, lighting, distance and pose. The benchmark uses public models with FER-related pretraining, so the split is not evidence of generalization to unseen populations.

## Run the desktop Python demo

Use Python 3.11 or 3.12. From the project folder on Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r python/requirements.txt
.venv\Scripts\python python/demo.py --image web/sample.jpg
.venv\Scripts\python python/demo.py
```

Open **reports/latest.json**. The desktop app writes it automatically on a prediction, periodically during camera use and when you press **Q** to finish. Use **--report reports/second-run.json** to keep a different output file, or **--previous** for the original seven-class model. OpenCV uses a different face detector, so desktop and browser scores can differ.

## Training and deployment

Obtain the original three FER2013 parquet splits from the dataset below and place them in **data/**. Their names begin with **train**, **publicTest** and **privateTest**. From the project root:

```sh
python python/competition.py data --cache run
```

The training split fits the new feature classifier. Five stratified folds of PublicTest select the combination and decision weights. PrivateTest measures the chosen classifier. **web/models/studio.json** contains the trained weights, before/after confusion matrices, recall and the separate detector experiment. The command reproduces the classifier training and test metrics. The shipped browser crop scale was selected separately on simulated validation frames. **python/upgrade.py** and **training/comparison.json** preserve the previous training and evaluation.

For Vercel, use **node restore-assets.mjs && node build.mjs** as the build command and **web** as the output directory. The build verifies the local large assets or downloads checksum-pinned releases. The deployed app serves them from the same origin.

## Demo materials

- **demo-kit/TEST-AND-PRESENT.md** contains a 90-second competition walkthrough and troubleshooting.
- **demo-kit/LINKEDIN.md** and **demo-kit/accuracy-results.png** contain a post draft and measured results chart.
- **web/samples** contains ready-to-try images. **reports/example-prediction.json** shows what a saved run looks like.

## Model and data credits


- [Mini-Xception architecture and initial weights](https://github.com/oarriaga/face_classification). The starting HDF5 checkpoint is `fer2013_mini_XCEPTION.102-0.66.hdf5`. SHA-256: `59534287fdfb125e30a94400296c25ea9f5d706fca93dd8adbbbed916799ea0e`.
- [Face-API 1.7.15](https://github.com/vladmandic/face-api), based on [face-api.js](https://github.com/justadudewhohacks/face-api.js). Only the tiny face detector and tiny landmark model weights are shipped with the browser runtime.
- [FER2013 parquet splits used for this run](https://huggingface.co/datasets/Aaryan333/fer2013_train_publicTest_privateTest).
- The sample is the public-domain US Navy portrait of Grace Hopper distributed with Matplotlib sample data.

## Additional credits and project materials

The second MIT-licensed starting checkpoint is `fer2013_mini_XCEPTION.110-0.65.hdf5`, SHA-256 `65443bbf9291ab3bd838edd8e172e8b714ebb9b399712933d44f80bb2ddeefd2`. It comes from the same [upstream project](https://github.com/oarriaga/face_classification/tree/master/trained_models/emotion_models). The astronaut sample is NASA’s public-domain portrait of Eileen Collins distributed by [scikit-image](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut). The low-light example is a dimmed copy of the studio portrait. The no-face grid was generated for testing.


- [FER+ model card and eight labels](https://github.com/onnx/models/tree/main/validated/vision/body_analysis/emotion_ferplus). The bundled ONNX exposes one additional hidden layer output for the trained classifier.
- [ONNX Runtime Web](https://github.com/microsoft/onnxruntime). Version 1.17.3 is bundled with its license.
