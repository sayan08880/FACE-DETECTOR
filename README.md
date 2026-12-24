# AI FACE DETECTOR

A web-based face detection application built with **Python, Flask, YOLOv8n, PyTorch, OpenCV, and SQLite**. It provides a dark Liquid Glass interface for image uploads, face detection, confidence analysis, threshold comparison, and detection history.



---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Application Workflow](#application-workflow)
- [Technology Stack](#technology-stack)
- [Model Information](#model-information)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Local Installation](#local-installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [REST API Documentation](#rest-api-documentation)
- [Database Architecture](#database-architecture)
- [Image Privacy and Storage](#image-privacy-and-storage)
- [Render Deployment](#render-deployment)
- [Testing](#testing)
- [Performance and Limitations](#performance-and-limitations)
- [Troubleshooting](#troubleshooting)
- [Security](#security)
- [Licensing](#licensing)
- [Contributing](#contributing)

## Overview

AI Face Detector accepts a JPG, JPEG, or PNG image and uses a locally stored YOLOv8n model to locate faces. The application returns numbered bounding boxes, individual confidence scores, image-level statistics, and an annotated image preview.

It also includes a dashboard, confidence-threshold comparison, analytics charts, and SQLite-backed detection history.

The application processes uploaded image bytes in memory. Original and annotated images are not saved to the server filesystem or database.

## Features

### Face Detection
- Detect multiple faces in a single image.
- Draw numbered bounding boxes around detected faces.
- Display an individual confidence score for each detection.
- Return bounding-box coordinates relative to the original image.
- Support JPG, JPEG, and PNG images.
- Correct image orientation using EXIF metadata.

### Confidence Controls
- Adjustable confidence threshold from 5% to 95%.
- Default threshold: 45%.
- Presets: 25%, 35%, 45%, 55%, 65%, and 75%.
- Compare multiple thresholds using one inference run.
- View face counts and confidence statistics for each threshold.

A higher threshold is stricter and generally returns fewer detections. A lower threshold may return more candidate faces, including false positives.

### Results and Image Viewer
- Original and annotated image previews.
- Original, annotated, and side-by-side viewing modes.
- Zoom and fit-to-screen controls.
- Download annotated images.
- Face count, average confidence, highest confidence, and lowest confidence.
- Processing time and image dimensions.

### Dashboard and Analytics
- Total images analysed.
- Total faces detected.
- Average confidence and processing time.
- Current-image confidence distribution.
- Historical confidence distribution.
- Recent detection trends.
- Model information read from the loaded checkpoint.

### Detection History
- Store detection statistics and face coordinates.
- Paginated history.
- View individual detection details.
- Delete individual history records.
- Delete all history with explicit confirmation.

### Security and Validation
- Upload size and image pixel limits.
- File extension and actual image-format validation.
- Corrupt-image handling.
- In-memory upload processing.
- Optional HTTP Basic Authentication.
- Security response headers.
- API responses marked as non-cacheable.
- Health endpoint for application, model, and database status.

## Application Workflow

1. Open the dashboard and check application health.
2. Navigate to Detection.
3. Select or drag and drop a JPG, JPEG, or PNG image.
4. Choose a confidence threshold.
5. Run face detection.
6. Review numbered bounding boxes and confidence scores.
7. Compare thresholds if required.
8. Explore analytics and detection history.
9. Download the annotated image if needed.

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend language | Python | Application logic |
| Web framework | Flask | Web application and REST API |
| Detection model | Ultralytics YOLOv8n | Face localisation |
| Machine learning | PyTorch | Model inference |
| Image processing | OpenCV | Bounding boxes and image encoding |
| Image decoding | Pillow | Image validation and decoding |
| Numerical processing | NumPy | Image arrays and calculations |
| Database | SQLite | Detection history |
| ORM | Flask-SQLAlchemy / SQLAlchemy | Database operations |
| Migrations | Flask-Migrate / Alembic | Schema management |
| Production server | Gunicorn | WSGI server |
| Frontend | HTML5, CSS3, JavaScript | User interface |
| Charts | Chart.js | Analytics visualisation |

## How Detection Works

1. The browser sends the image to the Flask API as multipart form data.
2. The backend validates the extension, image format, upload size, and pixel count.
3. Pillow decodes the image and applies EXIF orientation correction.
4. The image is converted into an OpenCV-compatible BGR array.
5. The loaded YOLOv8n model performs inference at a 640-pixel input size.
6. The detector returns face bounding boxes and confidence scores.
7. Results are ordered by descending confidence.
8. OpenCV draws numbered boxes and labels.
9. The annotated image is encoded as JPEG.
10. The API returns detection data, statistics, and an annotated image data URL.
11. Detection metadata is saved in SQLite. Image bytes are not saved.

The model is loaded once when an application worker starts. Inference is protected by a lock because the Ultralytics predictor is not treated as thread-safe.

### Understanding Confidence Scores

A confidence score is the model's detection score. It is **not a calibrated probability that a face is truly present**, and it is not an identity-match score.

For example, a score of 0.85 is displayed as 85%, but it does not guarantee an 85% probability of correctness.

## Model Information

| Property | Value |
|---|---|
| Model family | YOLOv8 |
| Model size | YOLOv8n (Nano) |
| Task | Object detection |
| Class | face |
| Checkpoint | models/best.pt |
| Input size | 640 pixels |
| Maximum detections | 1,000 |
| Dataset | WIDER FACE |
| Training images | 12,880 |
| Validation images | 3,226 |
| Face annotations | 196,106 |
| Training epochs | 30 |

### Reported Model Metrics

| Metric | Reported value |
|---|---:|
| Precision | 84.0% |
| Recall | 58.8% |
| mAP@50 | 67.4% |
| mAP@50–95 | 35.8% |

These values are the metrics recorded in the model checkpoint. They are not guaranteed results for every image. The reported recall indicates that some faces may be missed.

The application reads model information from the loaded checkpoint through the model-info API.

## Project Structure

~~~text
FACE-DETECTOR/
├── app.py
├── config.py
├── requirements.txt
├── render.yaml
├── .env.example
├── .gitignore
│
├── backend/
│   ├── __init__.py
│   ├── routes.py
│   ├── detector.py
│   ├── validators.py
│   ├── image_processor.py
│   ├── storage.py
│   ├── analytics.py
│   ├── database.py
│   └── models.py
│
├── models/
│   └── best.pt
│
├── migrations/
│   └── ...
│
├── instance/
│   └── face_detection.db
│
├── templates/
│   └── index.html
│
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── app.js
│   └── assets/
│       └── chart.umd.js
│
├── tests/
│   └── ...
│
└── TestImage/
    └── ...
~~~

| File or directory | Responsibility |
|---|---|
| app.py | Application entry point |
| config.py | Environment-driven configuration |
| backend/__init__.py | Flask app factory, logging, authentication, security headers, error handling, and model initialisation |
| backend/routes.py | Page routes and REST API |
| backend/detector.py | YOLO model loading, health checks, and inference |
| backend/validators.py | Upload, image, confidence, and parameter validation |
| backend/image_processor.py | Numbered bounding boxes and JPEG encoding |
| backend/storage.py | In-memory upload handling and data URL generation |
| backend/analytics.py | Confidence statistics and threshold comparison |
| backend/database.py | SQLite initialisation and database queries |
| backend/models.py | SQLAlchemy database models |
| migrations/ | Alembic database migration scripts |
| models/best.pt | Trained YOLOv8n checkpoint |
| templates/ | Flask HTML templates |
| static/css/ | Frontend styling |
| static/js/ | Browser-side application logic |
| static/assets/ | Frontend assets, including Chart.js |
| tests/ | Automated tests |
| TestImage/ | Project sample images, if included |

Runtime-generated files, such as the SQLite database, may not exist in a fresh clone. They are created when the application runs.

## Requirements

- Python 3.13 is the configured deployment runtime.
- pip and Python virtual-environment support.
- The trained checkpoint at models/best.pt.
- Sufficient RAM for PyTorch, the model, and image processing.
- Internet access for initial dependency installation.

CPU inference is supported. An NVIDIA GPU is optional. Integrated Intel graphics do not provide CUDA acceleration for this configuration.

## Local Installation

### 1. Clone the Repository

~~~bash
git clone https://github.com/sayan08880/FACE-DETECTOR.git
cd FACE-DETECTOR
~~~

Check that the model file exists:

~~~bash
ls -lh models/best.pt
~~~

If the checkpoint is missing, place the authorised project model file at models/best.pt. Detection cannot run without it.

### 2. Install System Dependencies (Arch Linux)

~~~bash
sudo pacman -S --needed python python-pip
~~~

### 3. Create a Virtual Environment

~~~bash
python -m venv .venv
source .venv/bin/activate
~~~

For Fish shell:

~~~fish
source .venv/bin/activate.fish
~~~

### 4. Install CPU-Only PyTorch

Install CPU wheels first to avoid downloading unnecessary CUDA libraries:

~~~bash
pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
~~~

### 5. Install Project Dependencies

~~~bash
pip install -r requirements.txt
~~~

### 6. Configure Environment Variables

Optionally create a local environment file:

~~~bash
cp .env.example .env
~~~

Edit the values when required.

### 7. Start the Application

~~~bash
python app.py
~~~

Open the following address:

**http://127.0.0.1:5000**

The database and its tables are initialised by the application.

### Optional: NVIDIA GPU

For an NVIDIA CUDA environment, install a PyTorch build compatible with your CUDA driver and runtime instead of the CPU-only build. Set:

~~~env
DEVICE=auto
~~~

The detector uses CUDA when PyTorch reports it is available; otherwise it uses CPU. Use the official PyTorch installation selector to choose a compatible installation command.

## Configuration

All settings are optional. Defaults are defined in config.py.

| Variable | Default | Description |
|---|---|---|
| HOST | 127.0.0.1 | Local Flask bind address |
| PORT | 5000 | Application port |
| MODEL_PATH | models/best.pt | YOLO checkpoint path |
| DATABASE_PATH | instance/face_detection.db | SQLite database path |
| DEVICE | cpu | Inference device: cpu, auto, or cuda |
| TORCH_THREADS | 0 | PyTorch CPU thread count; 0 uses its default |
| MAX_UPLOAD_MB | 10 | Maximum upload size in MB |
| MAX_IMAGE_PIXELS | 25000000 | Maximum decoded image pixel count |
| STORE_FILENAMES | false | Whether to save the original filename in history |
| APP_PASSWORD | empty | Enables HTTP Basic Authentication when set |
| API_BASE_URL | empty | Render API URL used when the frontend is hosted separately |
| CORS_ALLOWED_ORIGINS | empty | Comma-separated exact Cloudflare frontend origins |
| AUTO_MIGRATE | true | Run database migrations at startup |
| LOG_LEVEL | INFO | Application logging level |

Example .env:

~~~env
HOST=127.0.0.1
PORT=5000
DEVICE=cpu
TORCH_THREADS=1
MAX_UPLOAD_MB=10
APP_PASSWORD=change-this-to-a-long-random-password
STORE_FILENAMES=false
~~~

Never commit your real .env file or expose passwords and credentials in public repositories.

## Running the Application

Development:

~~~bash
python app.py
~~~

Production-style local run:

~~~bash
gunicorn app:app --bind 127.0.0.1:5000 --workers 1 --threads 4 --timeout 120
~~~

For a hosted service that supplies a port, bind Gunicorn to 0.0.0.0:$PORT as configured in render.yaml.

## REST API Documentation

All API endpoints use the /api prefix.

### Response Format

Successful response:

~~~json
{
  "success": true
}
~~~

Error response:

~~~json
{
  "success": false,
  "error": {
    "code": "invalid_request",
    "message": "A description of the problem."
  }
}
~~~

### Endpoint Summary

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/detect | Detect faces and save detection metadata |
| POST | /api/compare | Compare confidence thresholds without saving history |
| GET | /api/history | Get paginated detection history |
| GET | /api/history/<id> | Get one record with face results |
| GET | /api/history/statistics | Get historical analytics |
| DELETE | /api/history/<id> | Delete one history record |
| DELETE | /api/history | Delete all history after confirmation |
| GET | /api/health | Check application, model, and database |
| GET | /api/model-info | Get loaded model and configuration information |

### 1. Detect Faces

**Request:** POST /api/detect

Content type: multipart/form-data

| Field | Type | Required | Description |
|---|---|---|---|
| image | File | Yes | JPG, JPEG, or PNG image |
| confidence | Number | No | Threshold from 0.05 to 0.95; default 0.45 |

Example:

~~~bash
curl -X POST http://127.0.0.1:5000/api/detect \
  -F "image=@photo.jpg" \
  -F "confidence=0.45"
~~~

The response includes:
- detection_id and saved_to_history.
- statistics: face count, confidence summary, processing time, dimensions, and threshold.
- faces: face number, confidence score, and bounding-box coordinates.
- confidence_distribution: counts grouped into confidence ranges.
- annotated_image: base64-encoded JPEG data URL.

### 2. Compare Confidence Thresholds

**Request:** POST /api/compare

Content type: multipart/form-data

| Field | Type | Required | Description |
|---|---|---|---|
| image | File | Yes | JPG, JPEG, or PNG image |
| thresholds | Comma-separated numbers | No | Thresholds from 0.05 to 0.95; defaults to configured presets |

Example:

~~~bash
curl -X POST http://127.0.0.1:5000/api/compare \
  -F "image=@photo.jpg" \
  -F "thresholds=0.25,0.45,0.65,0.85"
~~~

The endpoint performs one inference using the lowest requested threshold and filters the resulting scores for each threshold. It returns results, inference_runs, inference_threshold, and processing_time. It does not create a history entry.

### 3. Get Detection History

~~~http
GET /api/history?page=1&per_page=10
~~~

- page defaults to 1.
- per_page defaults to 10.
- per_page accepts values from 1 to 100.

### 4. Get One History Record

~~~http
GET /api/history/1
~~~

Returns the selected detection record and its saved face results.

### 5. Get Historical Statistics

~~~http
GET /api/history/statistics
~~~

Returns aggregate detection counts, average confidence, average processing time, confidence distribution, and recent detections.

### 6. Delete One History Record

~~~bash
curl -X DELETE http://127.0.0.1:5000/api/history/1
~~~

### 7. Delete All History

Explicit JSON confirmation is required:

~~~bash
curl -X DELETE http://127.0.0.1:5000/api/history \
  -H "Content-Type: application/json" \
  -d '{"confirm": true}'
~~~

### 8. Health Check

~~~http
GET /api/health
~~~

Checks the application, loaded model, and database. Returns HTTP 503 if a required component is unhealthy. This is also the Render health-check endpoint.

### 9. Model Information

~~~http
GET /api/model-info
~~~

Returns information read from the loaded checkpoint, confidence settings, supported upload formats, and upload limits.

## Database Architecture

The application uses SQLite. The default database location is:

**instance/face_detection.db**

Override it using DATABASE_PATH.

### detection_history

Stores one record per successful detection request.

| Column | Description |
|---|---|
| id | Primary key |
| image_filename | Optional sanitised original filename; null by default |
| total_faces | Number of detected faces |
| average_confidence | Average face score; null if no faces |
| highest_confidence | Highest face score |
| lowest_confidence | Lowest face score |
| confidence_threshold | Threshold used for detection |
| processing_time | Processing time in seconds |
| image_width | Original image width |
| image_height | Original image height |
| created_at | UTC timestamp, indexed |

### detection_results

Stores one record per detected face.

| Column | Description |
|---|---|
| id | Primary key |
| detection_id | Foreign key to detection_history |
| face_number | Number assigned to the face |
| confidence_score | Model confidence score |
| bounding_box | JSON coordinates: x1, y1, x2, y2, width, height |

The relationship uses cascading deletion. Deleting a history record also deletes its associated face-result rows.

### Database Migrations

Database migrations are managed using Flask-Migrate and Alembic. Automatic migrations are enabled by default. Set AUTO_MIGRATE=false to disable startup migrations.

After changing backend/models.py, create and apply a migration:

~~~bash
flask --app app db migrate -m "describe change"
flask --app app db upgrade
~~~

## Image Privacy and Storage

Image bytes are handled in memory. The original and annotated images are **not written to the server filesystem or stored in SQLite**.

- Uploaded images are held in RAM, decoded, and processed.
- The annotated JPEG is returned as a data URL.
- The browser uses Blob URLs for image previews. These are cleared when the session is cleared or the page is refreshed.
- SQLite stores detection metadata, confidence scores, and bounding boxes—not image pixels.
- Original filenames are not stored by default. Set STORE_FILENAMES=true only if this metadata is needed.

This reduces persistent storage of face images, but it does not make the application anonymous or risk-free. Images are transmitted to the server for inference and processed in memory. Only process images you have permission to use.

## Render Deployment

The repository includes a render.yaml Blueprint configuration.

### Deployment Steps

1. Push the project to your GitHub repository.
2. Open the [Render Dashboard](https://dashboard.render.com/).
3. Select **New → Blueprint**.
4. Connect the FACE-DETECTOR repository.
5. Review the service configuration from render.yaml.
6. Set a strong APP_PASSWORD when prompted.
7. Deploy and wait for the build and health check.
8. Open the generated service URL and authenticate.

### Cloudflare Pages frontend

The browser code supports a separate Cloudflare Pages frontend. Configure the deployments as follows:

1. On Render, set `CORS_ALLOWED_ORIGINS` to the exact Cloudflare site URL, for example `https://your-site.pages.dev`.
2. In the Cloudflare-served page, set `window.FACE_API_URL` to the Render service URL before loading `static/js/app.js`, for example `window.FACE_API_URL = "https://your-service.onrender.com"`.
3. Keep `APP_PASSWORD` set on Render. The frontend sends the browser's authentication credentials over HTTPS.

If the Flask template is served directly by Render, leave `API_BASE_URL` empty; same-origin requests continue to work.

### Current Blueprint Configuration

The checked-in render.yaml specifies:

- Python runtime version 3.13.5.
- Free web-service plan.
- One service instance.
- CPU-only PyTorch installation.
- DEVICE=cpu.
- TORCH_THREADS=1.
- One Gunicorn worker and four threads.
- Health check at /api/health.
- APP_PASSWORD supplied as a non-synchronised secret.

### Important Deployment Limitations

**Memory:** PyTorch and the model require substantial memory. Render's Free plan has limited RAM, so the application may fail to build, start, or remain healthy if available memory is insufficient. The Blueprint currently selects Free, but successful operation on that plan is not guaranteed. Use a service with more RAM if it runs out of memory.

**Persistent database:** The current Blueprint does not configure a persistent disk. The SQLite database is stored on the service filesystem and may be lost when the service restarts, is redeployed, or its instance is replaced. For durable history, attach persistent storage on a suitable plan and set DATABASE_PATH to a path on that disk, such as /var/data/face_detection.db.

**Single instance:** Keep one instance and one Gunicorn worker when using this SQLite database. The application uses threads for request handling and a lock around inference. SQLite is not configured here as a multi-instance shared database.

**Cold starts:** Free services may spin down after inactivity and take time to wake when a new request arrives.

**Authentication:** Set APP_PASSWORD. Without it, anyone who can access the public URL may be able to view and delete detection history.

## Testing

Run the automated test suite from the project root with the virtual environment activated:

~~~bash
pytest -q
~~~

Some tests use the real model checkpoint and sample images. Ensure the model file and test dependencies are available.

## Performance and Limitations

- CPU inference processes one image at a time. Concurrent inference requests wait for the detector lock.
- The model input size is 640 pixels.
- Small, distant, blurred, occluded, or crowded faces may be missed.
- Maximum detections per image: 1,000.
- Default maximum upload size: 10 MB.
- Default maximum image size: 25 megapixels.
- Supported formats: JPG, JPEG, and PNG.
- Confidence scores are model scores, not calibrated probabilities.
- Results depend on image quality, lighting, angle, face size, occlusion, and training data.
- This project is not designed for face recognition, identity verification, surveillance, or safety-critical decisions.

## Troubleshooting

| Problem | Possible solution |
|---|---|
| externally-managed-environment | Create and activate the virtual environment before installing packages. |
| PyTorch wheel cannot be installed | Check your Python version and use the CPU installation command above. The deployment configuration uses Python 3.13.5. |
| Model unavailable or health check returns 503 | Confirm models/best.pt exists, is readable, and is a valid Ultralytics checkpoint. Check server logs. |
| Database directory permission error | Ensure the parent directory for DATABASE_PATH is writable. |
| Port already in use | Try PORT=8000 python app.py. |
| Render runs out of memory | Use a service with more RAM and keep TORCH_THREADS=1. |
| History disappears after deployment | Attach persistent storage and point DATABASE_PATH to the mounted disk. |
| SQLite reports database locked | Use one application instance and one Gunicorn worker. |
| No faces detected | Try a lower confidence threshold and a clearer image. |
| Some faces are missing | Small or occluded faces can be difficult to detect, especially after resizing to 640 pixels. |

## Security

- Never commit .env files, passwords, tokens, or private credentials.
- Use a strong APP_PASSWORD for public deployments.
- Use HTTPS for public deployments.
- Do not expose the development server directly to the public internet.
- Obtain appropriate permission before processing uploaded images.
- Optional Basic Authentication uses one shared password; it is not a user-management system.
- Keep Python dependencies and the host environment updated.

## Licensing

- **Ultralytics YOLOv8:** Ultralytics software is distributed under AGPL-3.0, with separate enterprise licensing available. Review the current [Ultralytics licensing terms](https://www.ultralytics.com/license) before redistributing this project or offering it as a hosted service.
- **Chart.js:** MIT License.
- **Other dependencies:** Each dependency has its own licence. Review those terms before redistribution.
- **Model and dataset:** Check the applicable terms for the trained checkpoint and WIDER FACE dataset before redistributing model weights or dataset material.

This README does not grant rights to third-party software, model weights, or datasets.

## Contributing

Contributions, bug reports, and improvements are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes and add or update tests.
4. Run pytest -q.
5. Open a pull request describing the change.

Do not commit uploaded private images, local databases, environment files, or credentials.

---

## Author

**Sayan Mahalanavis**

GitHub: [@sayan08880](https://github.com/sayan08880)

Project: [FACE-DETECTOR](https://github.com/sayan08880/FACE-DETECTOR)

