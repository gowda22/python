My facial expression project kept giving me Happy or Neutral on camera. I wanted to know whether changes to the model could help it recognize Fear, Disgust and Surprise more often.

I built Expression Studio to compare two models on the same photo, inspect the face crop, and export each session as JSON for VS Code. The webcam runs in the browser. You can try a pose and see both the model’s first choice and its runner-up.

On 3,589 labeled FER2013 test images, Fear recall rose from 43.9% to 51.3%, Disgust from 69.1% to 76.4%, and Surprise from 80.8% to 84.4%. Overall accuracy slipped from 68.07% to 67.18%. Keeping both models in the demo lets anyone see that tradeoff.

Try the expression challenge: https://gowda-expression-lab.vercel.app/

#ComputerVision #MachineLearning #Python #TensorFlow
