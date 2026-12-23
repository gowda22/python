# A 90-second demo for judges

| Time | Show | What to say |
| --- | --- | --- |
| 0–15 s | Open the studio portrait, then show the small grayscale crop. | “The detector finds my face and straightens it using eye landmarks. The CNNs read these 64 × 64 pixels.” |
| 15–40 s | Start camera, face a light, capture your relaxed reference. Choose Surprise, raise your eyebrows, then check the frame. | “The target records what I tried. The model independently gives eight scores. The reference shows which score changed most.” |
| 40–55 s | Try Fear or Disgust, then show the runner-up. | “A close result is useful. Here are the two expressions the system finds most similar in this frame.” |
| 55–70 s | Stop the camera. Open the JSON file in VS Code. | “The report saved the scores, the time and whether my attempt matched. It contains no camera image.” |
| 70–90 s | Open Test results. Pick Fear in the error explorer. | “Fear recall improved from 43.9% to 51.3%. Overall accuracy went from 68.07% to 67.18%. I kept the previous model so we can compare the tradeoff.” |

## Tests you can repeat

- **Fair comparison.** Upload one still photo. Switch between Studio and Previous. The photo stays fixed. Studio scores eight labels. Previous scores seven.
- **Lighting.** Compare Studio portrait and Low-light portrait. Read the crop brightness, label and score gap.
- **Empty frame.** Choose No-face test. Expect No face, cleared scores, and a JSON entry with null scores.
- **Camera.** Try three poses in each of Fear, Surprise and Disgust with even front lighting. Use Check this frame for every attempt. Compare the target and detected fields in the report. Three attempts per class describe your session only.
- **Offline backup.** Start the local web server using the README instructions before presenting. The ZIP includes both models and the four samples.

## If it keeps showing Neutral

Look at the grayscale preview first. Check that both eyes, the nose and the mouth are visible and that you selected Studio mode. Compare the same pose under front light and side light. If the crop looks good but Fear still ranks below Surprise, record the mismatch. Showing the runner-up and benchmark error counts gives a clear explanation. Fear was correctly recognized in about half of the labeled test examples.

## Interview explanation

“I combined two convolutional networks. One sees four versions of the face. The other extracts 1,024 image features. A classifier learns from those features and the model scores. I tested three expressions that were weak in the first version and measured what improved and what declined.”
