<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Device Registration and Photo Upload</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }
        .container {
            display: flex;
            flex-direction: column;
            gap: 20px;
        }
        .registration-section, .upload-section {
            border: 1px solid #ddd;
            padding: 20px;
            border-radius: 5px;
        }
        .input-group {
            margin-bottom: 15px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
        }
        input {
            padding: 8px;
            width: 200px;
        }
        button {
            padding: 8px 15px;
            background-color: #4CAF50;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            margin-right: 10px;
        }
        button:hover {
            background-color: #45a049;
        }
        button:disabled {
            background-color: #cccccc;
            cursor: not-allowed;
        }
        #statusLabel {
            padding: 8px;
            margin-top: 10px;
            display: inline-block;
        }
        .unregistered {
            background-color: #ffcccc;
        }
        .registered {
            background-color: #ccffcc;
        }
        #photoPreview {
            max-width: 100%;
            margin-top: 10px;
            display: none;
            border: 1px solid #ddd;
        }
        .camera-section {
            margin-top: 20px;
        }
        video {
            width: 100%;
            max-width: 400px;
            background: #000;
            margin-bottom: 10px;
        }
        .debug-info {
            margin-top: 20px;
            padding: 10px;
            background-color: #f5f5f5;
            border-radius: 4px;
            font-family: monospace;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="registration-section">
            <h2>Device Registration</h2>
            <div class="input-group">
                <label for="ipAddress">Server IP Address:</label>
                <input type="text" id="ipAddress" value="127.0.0.1">
            </div>
            <div class="input-group">
                <label for="portNumber">Port Number:</label>
                <input type="text" id="portNumber" value="15000">
            </div>
            <button id="registerBtn">Register</button>
            <button id="testConnectionBtn">Test Connection</button>
            <div id="statusLabel" class="unregistered">Status: Unregistered</div>
            <div id="debugInfo" class="debug-info" style="display: none;"></div>
        </div>

        <div class="upload-section">
            <h2>Photo Upload</h2>
            <div class="camera-section">
                <label for="cameraSelect">Camera:</label>
                <select id="cameraSelect"></select>

                <video id="video" autoplay playsinline></video>
                <button id="takePhotoBtn">Take Photo</button>
                <div style="margin-top: 10px;">
                    <label for="intervalInput">Interval (sec):</label>
                    <input type="number" id="intervalInput" value="5" min="1" style="width: 80px;">
                    <button id="automateBtn">Automate</button>
                </div>
            </div>
            <canvas id="canvas" style="display:none;"></canvas>
            <img id="photoPreview" alt="Your photo will appear here">
            <button id="uploadPhotoBtn" disabled>Upload Photo</button>
            <div style="margin-top: 20px;">
                <label for="fileInput">Or select a local file to upload:</label>
                <input type="file" id="fileInput" accept="image/*">
            </div>
        </div>
    </div>

    <audio id="sound-normal" src="audio/normal.wav"></audio>
    <audio id="sound-blocked" src="audio/blocked.wav"></audio>
    <audio id="sound-none" src="audio/none.wav"></audio>


    <script>
        // === Constants for photo size ===
        const PHOTO_WIDTH = 640;
        const PHOTO_HEIGHT = 640;

        let isRegistered = false;
        let currentPhotoBlob = null;
        let serverUrl = '';
        const deviceId = 'web_client';

        const video = document.getElementById('video');
        const canvas = document.getElementById('canvas');
        const photoPreview = document.getElementById('photoPreview');
        const statusLabel = document.getElementById('statusLabel');
        const registerBtn = document.getElementById('registerBtn');
        const takePhotoBtn = document.getElementById('takePhotoBtn');
        const uploadPhotoBtn = document.getElementById('uploadPhotoBtn');
        const ipAddressInput = document.getElementById('ipAddress');
        const portNumberInput = document.getElementById('portNumber');
        const testConnectionBtn = document.getElementById('testConnectionBtn');
        const debugInfo = document.getElementById('debugInfo');
        const fileInput = document.getElementById('fileInput');
        const automateBtn = document.getElementById('automateBtn');
        const intervalInput = document.getElementById('intervalInput');
        const cameraSelect = document.getElementById('cameraSelect');

        const soundNormal = document.getElementById('sound-normal');
        const soundBlocked = document.getElementById('sound-blocked');
        const soundnone = document.getElementById('sound-none');
        let automateTimer = null;
        let currentStream = null;

        // === Camera initialization ===
        async function initCamera(deviceId = null) {
            if (currentStream) {
                currentStream.getTracks().forEach(track => track.stop());
            }

            try {
                const constraints = {
                    video: {
                        width: { ideal: PHOTO_WIDTH },
                        height: { ideal: PHOTO_HEIGHT },
                        deviceId: deviceId ? { exact: deviceId } : undefined
                    },
                    audio: false
                };
                const stream = await navigator.mediaDevices.getUserMedia(constraints);
                video.srcObject = stream;
                currentStream = stream;
            } catch (err) {
                console.error("Error accessing camera:", err);
                alert("Could not access the camera.");
            }
        }

        async function populateCameraList() {
            const devices = await navigator.mediaDevices.enumerateDevices();
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            cameraSelect.innerHTML = '';
            videoDevices.forEach(device => {
                const option = document.createElement('option');
                option.value = device.deviceId;
                option.text = device.label || `Camera ${cameraSelect.length + 1}`;
                cameraSelect.appendChild(option);
            });
        }

        cameraSelect.addEventListener('change', async () => {
            await initCamera(cameraSelect.value);
        });

        // === Take photo ===
        function takeAndUploadPhoto() {
            const ctx = canvas.getContext('2d');
            canvas.width = PHOTO_WIDTH;
            canvas.height = PHOTO_HEIGHT;
            ctx.drawImage(video, 0, 0, PHOTO_WIDTH, PHOTO_HEIGHT);
            canvas.toBlob(async blob => {
                currentPhotoBlob = blob;
                photoPreview.src = URL.createObjectURL(blob);
                photoPreview.style.display = 'block';

                if (isRegistered && serverUrl) {
                    try {
                        const formData = new FormData();
                        formData.append('file', blob, 'photo.jpg');
                        const res = await fetch(`${serverUrl}/upload`, {
                            method: 'POST',
                            body: formData
                        });
                        const data = await res.json();
                        if (data.status === 'success') {
                            console.log(`Uploaded: ${data.filename}`);
                        } else {
                            console.error("Upload failed:", data.message);
                        }
                    } catch (e) {
                        console.error("Upload error:", e.message);
                    }
                } else {
                    console.warn("Not registered; skipping upload");
                }
            }, 'image/jpeg');
        }

        takePhotoBtn.addEventListener('click', takeAndUploadPhoto);

        automateBtn.addEventListener('click', () => {
            if (!isRegistered) {
                alert("Please register first");
                return;
            }

            const intervalSec = parseInt(intervalInput.value.trim());
            if (isNaN(intervalSec) || intervalSec <= 0) {
                alert("Please enter a valid interval (>= 1 second)");
                return;
            }

            if (automateTimer) {
                clearInterval(automateTimer);
                automateTimer = null;
                automateBtn.textContent = 'Automate';
                console.log("Automation stopped");
            } else {
                automateTimer = setInterval(takeAndUploadPhoto, intervalSec * 1000);
                automateBtn.textContent = 'Stop';
                console.log(`Automation started: every ${intervalSec} seconds`);
                takeAndUploadPhoto();
            }
        });

        fileInput.addEventListener('change', async (event) => {
            const file = event.target.files[0];
            if (file && isRegistered && serverUrl) {
                try {
                    const formData = new FormData();
                    formData.append('file', file);
                    const res = await fetch(`${serverUrl}/upload`, {
                        method: 'POST',
                        body: formData
                    });
                    const data = await res.json();
                    if (data.status === 'success') {
                        alert(`Uploaded: ${data.filename}`);
                    } else {
                        alert("Upload failed: " + data.message);
                    }
                } catch (e) {
                    alert("Upload failed: " + e.message);
                }
            } else if (!isRegistered) {
                alert("Please register first");
            }
        });

        testConnectionBtn.addEventListener('click', async () => {
            const ip = ipAddressInput.value.trim();
            const port = portNumberInput.value.trim();
            if (!ip || !port) return alert("Enter IP and port");
            try {
                const res = await fetch(`http://${ip}:${port}`);
                if (res.ok) alert("Connection OK");
            } catch (e) {
                alert("Connection failed: " + e.message);
            }
        });

        registerBtn.addEventListener('click', async () => {
            const ip = ipAddressInput.value.trim();
            const port = portNumberInput.value.trim();
            if (!ip || !port) return alert("Enter IP and port");
            serverUrl = `http://${ip}:${port}`;
            try {
                const endpoint = isRegistered ? 'unregister' : 'register';
                const res = await fetch(`${serverUrl}/${endpoint}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ deviceId })
                });
                const data = await res.json();
                if (data.status === 'success') {
                    isRegistered = !isRegistered;
                    registerBtn.textContent = isRegistered ? 'Unregister' : 'Register';
                    statusLabel.textContent = `Status: ${isRegistered ? 'Registered' : 'Unregistered'}`;
                    statusLabel.className = isRegistered ? 'registered' : 'unregistered';
                    uploadPhotoBtn.disabled = !isRegistered;

                    if (!isRegistered && automateTimer) {
                        clearInterval(automateTimer);
                        automateTimer = null;
                        automateBtn.textContent = 'Automate';
                    }
                }
            } catch (err) {
                alert("Registration failed: " + err.message);
            }
        });

        uploadPhotoBtn.addEventListener('click', async () => {
            if (!currentPhotoBlob || !isRegistered) return;
            try {
                const formData = new FormData();
                formData.append('file', currentPhotoBlob, 'photo.jpg');
                const res = await fetch(`${serverUrl}/upload`, {
                    method: 'POST',
                    body: formData
                });
                const data = await res.json();
                if (data.status === 'success') {
                    alert(`Uploaded: ${data.filename}`);
                }
            } catch (e) {
                alert("Upload failed: " + e.message);
            }
        });

        async function pollNotifications() {
            if (!isRegistered || !serverUrl) return;
            try {
                const res = await fetch(`${serverUrl}/notifications/${deviceId}`);
                const msgs = await res.json();
                msgs.forEach(msg => {
                    if (msg.result === 'normal') {
                        soundNormal.currentTime = 0;
                        soundNormal.play();
                    } else if (msg.result === 'blocked') {
                        soundBlocked.currentTime = 0;
                        soundBlocked.play();
                    } else if (msg.result === 'none') {
                        soundnone.currentTime = 0;
                        soundnone.play();
                    }
                });
            } catch (e) {
                console.error("Polling error:", e);
            }
        }

        setInterval(pollNotifications, 3000);

        window.addEventListener('DOMContentLoaded', async () => {
            await populateCameraList();
            await initCamera();
        });
    </script>
</body>
</html>
