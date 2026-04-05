
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import threading
import time

import torch
import cv2
from ultralytics import YOLO
import torchvision
from torchvision import transforms
import numpy as np
from PIL import Image
from semantic2.unet import UNet   

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

registered_devices = set()
process_counter = {'count': 0}
notifications = {}

def time_synchronized():
    return time.time()

def yolo(orimg, mask_img):
    imgg = cv2.cvtColor(mask_img, cv2.COLOR_GRAY2BGR)
    model = YOLO("/Users/yifanwang/blindpathdetection/yolov8_trainv2/exp4/weights/best.pt")
    results = model(orimg)
    boxes = []
    scores = []
    confidence_threshold = 0.7
    if np.sum(mask_img == 255) == 0:
        cv2.putText(imgg, f"none", (5,350), cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 255, 0), 8)
        detected_result = 'none'
        return imgg, detected_result
    for result in results:
        for box in result.boxes:
            if int(box.cls[0]) == 3 and float(box.conf[0]) > confidence_threshold:
                boxes.append(box.xyxy[0])
                scores.append(float(box.conf[0]))
    if len(boxes) > 0:
        boxes_tensor = torch.stack([torch.tensor(box) for box in boxes])
        scores_tensor = torch.tensor(scores)
        keep_indices = torchvision.ops.nms(
            boxes=boxes_tensor,
            scores=scores_tensor,
            iou_threshold=0.7
        )
        filtered_boxes = boxes_tensor[keep_indices]
        filtered_scores = scores_tensor[keep_indices]
        has_obs_on_path = False
        for box, score in zip(filtered_boxes, filtered_scores):
            x1, y1, x2, y2 = map(int, box)
            roi = mask_img[y1:y2, x1:x2]
            cv2.rectangle(imgg, (x1, y1), (x2, y2), (0, 0, 255), 10)
            cv2.putText(imgg, f"{score:.2f}", (x1, y1 + 5), cv2.FONT_HERSHEY_SIMPLEX, 8, (0, 0, 255), 5)
            if np.any(roi == 255):
                has_obs_on_path = True 
        if has_obs_on_path:
            cv2.putText(imgg, f"blocked", (5, 350), cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 255, 0), 8)
            detected_result = 'blocked'
        else:
            cv2.putText(imgg, f"normal", (5, 350), cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 255, 0), 8)
            detected_result = 'normal'
    else:
        cv2.putText(imgg, f"normal", (5, 350), cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 255, 0), 8)
        detected_result = 'normal'
    return imgg, detected_result

def process_img(img_path):
    classes = 1  
    weights_path = "/Users/yifanwang/blindpathdetection/semantic/model_best.pth"
    mean = (0.709, 0.381, 0.224)
    std = (0.127, 0.079, 0.043)
    device = "cpu"
    model = UNet(in_channels=3, num_classes=classes+1, base_c=32)
    model.load_state_dict(torch.load(weights_path, map_location='cpu', weights_only=False)['model'])
    model.to(device)
    total_time = 0   
    # original_img = "/Users/yifanwang/blindpathdetection/semantic/img/n7.pic.jpg"
    original_img = Image.open(img_path).convert("RGB")
    h = np.array(original_img).shape[0]
    w = np.array(original_img).shape[1]
    data_transform = transforms.Compose([transforms.Resize(565),transforms.ToTensor(),transforms.Normalize(mean=mean, std=std)])
    img = data_transform(original_img)
    img = torch.unsqueeze(img, dim=0)
    model.eval()
    with torch.no_grad():
        img_height, img_width = img.shape[-2:]
        init_img = torch.zeros((1, 3, img_height, img_width), device=device)
        model(init_img)
        t_start = time_synchronized()
        output = model(img.to(device))
        prediction = output['out'].argmax(1).squeeze(0)
        prediction = prediction.to("cpu").numpy().astype(np.uint8)
        kernel = np.ones((30, 30), np.uint8)
        prediction = cv2.morphologyEx(prediction, cv2.MORPH_OPEN, kernel)
        prediction = cv2.morphologyEx(prediction, cv2.MORPH_CLOSE, kernel)
        prediction = cv2.resize(prediction, (w, h), interpolation=cv2.INTER_NEAREST)
        prediction = np.where(prediction == 1, 255, 0).astype(np.uint8)
        res, detected_result = yolo(original_img, prediction)
        t_end = time_synchronized()
        total_time = t_end - t_start
        cv2.imwrite("/Users/yifanwang/blindpathdetection/semantic/img/f2.jpg", res)      
        
    fps = total_time
    print("FPS: {}".format(fps))

    return detected_result

@app.route('/')
def index():
    return jsonify({"status": "running"})

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    device_id = data.get('deviceId')
    if device_id:
        registered_devices.add(device_id)
        notifications[device_id] = []
        return jsonify({'status': 'success', 'message': f'Device {device_id} registered'})
    return jsonify({'status': 'error', 'message': 'Invalid request'}), 400

@app.route('/unregister', methods=['POST'])
def unregister():
    data = request.get_json()
    device_id = data.get('deviceId')
    if device_id in registered_devices:
        registered_devices.remove(device_id)
        notifications.pop(device_id, None)
        return jsonify({'status': 'success', 'message': f'Device {device_id} unregistered'})
    return jsonify({'status': 'error', 'message': 'Device not registered'}), 400

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'No selected file'}), 400

    filename = secure_filename(f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # Simulate processing and send notification
    threading.Thread(target=handle_processing, args=(filepath,)).start()

    return jsonify({
        'status': 'success',
        'message': 'File uploaded successfully',
        'filename': filename
    })

def handle_processing(filepath):
    result = process_img(filepath)
    # Just notify all registered devices for demo
    for device in registered_devices:
        notifications[device].append({"result": result})

@app.route('/notifications/<device_id>', methods=['GET'])
def get_notifications(device_id):
    msgs = notifications.get(device_id, [])
    notifications[device_id] = []  # Clear after sending
    return jsonify(msgs)

def main():
    app.run(host='0.0.0.0', port=15000, debug=True)

if __name__ == '__main__':
    main()