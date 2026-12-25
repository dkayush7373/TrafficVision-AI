# Optional model training in Colab

Use only a dataset with confirmed training and redistribution terms. No Roboflow project has been selected. Check the specific Universe project license, source, size and consent. Record them in README before importing anything. Do not upload private evidence to Colab.

1. Label a separate YOLO detection dataset for each task. Use a single plate class on vehicle crops or the classes helmet and no_helmet on rider crops. Include empty and difficult examples. Keep whole camera sequences in only one split to avoid leakage.
2. In a Colab GPU runtime install the same Ultralytics release as requirements.txt. Upload the dataset and point its data.yaml at train, validation and independent test images. Check that names match exactly.
3. Run this cell after choosing training settings based on available GPU memory.

```python
from ultralytics import YOLO

model = YOLO("yolov8n.pt")
data = input("Dataset YAML path ")
model.train(data=data, epochs=int(input("Epochs ")), imgsz=int(input("Image size ")))
best = YOLO(str(model.trainer.best))
metrics = best.val(data=data, split="test")
print(metrics.box.map, metrics.box.map50)
```

4. Record the printed values, split size, model and settings. Mean average precision (mAP) measures how well detections match labelled objects across confidence and overlap cutoffs. No labelled split or mAP is bundled. Test rider associations on separate sequences too.
5. Download trusted best weights to the corresponding config path. Enable riders or plates, then run a private test. For plates install requirements-ocr.txt first. EasyOCR may fetch language data on first use. Put one authorized plate per line in the configured local watchlist. The pattern covers a subset of Indian registrations. Uncertain text remains UNREADABLE.

A person within the upward-extended motorcycle box is a possible rider. Overlapping people, nearby pedestrians and occlusion make triple-riding and helmet flags unreliable. Absence of a helmet detection alone never triggers a no-helmet flag.
