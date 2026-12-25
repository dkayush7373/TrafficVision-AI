I built Traffic AI to learn how a video becomes a reviewable traffic event. My first overhead clip exposed a problem. The model saw a car enter and leave, but lost it in the middle. Counting those detections as separate cars would have been misleading.

I added a line crossing test, tracking with ByteTrack, and an evidence review screen in Streamlit. I also learned why estimating speed needs real road measurements. This is an educational prototype. My next step is comparing more clips with manually labelled crossings.

Demo footage adapted from Intel IoT DevKit sample videos under CC BY 4.0. https://github.com/intel-iot-devkit/sample-videos
