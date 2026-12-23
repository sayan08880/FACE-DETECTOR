# AI Face Detector

Flask + YOLOv8n (your `models/best.pt`) + SQLite, with a dark Liquid Glass UI.
It detects faces; it does not recognise or identify people.

## Run locally (Arch Linux)

```bash
sudo pacman -S --needed python python-pip unzip
unzip AI-FACE-DETECTION.zip
cd AI-FACE-DETECTION

python -m venv .venv
source .venv/bin/activate          # fish: source .venv/bin/activate.fish

# CPU build of PyTorch first - without this pip downloads several GB of CUDA libraries
pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

python app.py
```

Open http://127.0.0.1:5000. The database and its tables are created on first start.
Next time: `source .venv/bin/activate && python app.py`.

Production-style run:

```bash
gunicorn app:app --bind 127.0.0.1:5000 --workers 1 --threads 4 --timeout 120
```

NVIDIA GPU (optional): install the normal build (`pip install torch==2.16.0 torchvision==0.29.2`)
and set `DEVICE=auto` in `.env`.

## Architecture

| File | Job |
|------|-----|
| `app.py`, `config.py` | Entry point, environment settings |
| `backend/__init__.py` | App factory, logging, errors, security headers, optional password |
| `backend/routes.py` | REST API |
| `backend/detector.py` | Model load (once per worker), locked inference, model info |
| `backend/validators.py` | Upload, image and parameter validation |
| `backend/image_processor.py` | Numbered boxes, JPEG encoding |
| `backend/storage.py` | In-memory upload handling |
| `backend/analytics.py` | Confidence statistics and threshold comparison |
| `backend/database.py`, `models.py` | All database code |
| `migrations/` | Alembic schema |

## Model

YOLOv8n, one class (`face`), trained on WIDER FACE (12,880 training / 3,226 validation
images, 196,106 annotations), 30 epochs at 640 px. Metrics stored in the checkpoint:
precision 84.0%, recall 58.8%, mAP50 67.4%, mAP50-95 35.8%.

A confidence score is the model's detection score, not a probability of being correct.

## Database

SQLite at `instance/face_detection.db` (override with `DATABASE_PATH`).

- `detection_history`: id, image_filename, total_faces, average/highest/lowest_confidence
  (NULL when no face), confidence_threshold, processing_time, image_width, image_height, created_at (UTC, indexed)
- `detection_results`: id, detection_id (FK, `ON DELETE CASCADE`, indexed), face_number,
  confidence_score, bounding_box (JSON)

Migrations run automatically at startup (`AUTO_MIGRATE=false` to disable). After changing
`backend/models.py`:

```bash
flask --app app db migrate -m "describe change"
flask --app app db upgrade
```

## Image handling

Images are never written to disk or to the database. Uploads are held in RAM, processed,
and the annotated JPEG is returned inside the JSON response. The browser keeps both images
as Blob URLs, which disappear on refresh or **Clear Session**. This keeps photos of people
off the server. History stores numbers and, by default, the original filename
(`STORE_FILENAMES=false` turns that off).

## API

Success: `{"success": true, ...}`. Failure: `{"success": false, "error": {"code", "message"}}`.

| Method and path | Notes |
|---|---|
| `POST /api/detect` | multipart `image`, `confidence` (0.05-0.95, default 0.45) |
| `POST /api/compare` | multipart `image`, `thresholds` (optional, e.g. `0.25,0.5`); not saved |
| `GET /api/history?page=1&per_page=10` | paginated |
| `GET /api/history/<id>` | one record with faces |
| `GET /api/history/statistics` | historical analytics |
| `DELETE /api/history/<id>` | delete one |
| `DELETE /api/history` | body `{"confirm": true}` |
| `GET /api/health` | app, model, database; 503 if any fails |
| `GET /api/model-info` | configuration read from the loaded model |

```bash
curl --form "image=@photo.jpg" --form-string "confidence=0.45" http://127.0.0.1:5000/api/detect
```

`/api/compare` runs one inference at the lowest threshold and filters the scores.
Non-maximum suppression only lets higher-scoring boxes remove lower ones, so this equals
separate runs; a test checks it against real inference.

## Testing

```bash
pytest -q
```

Uses the real model and two sample photos bundled with Ultralytics.

## Deploy to Render

1. Push this folder to a GitHub repository, including `models/best.pt` (6.5 MB).
2. Render: **New > Blueprint**, pick the repository. `render.yaml` is used.
3. Enter an `APP_PASSWORD`. Any username works with it.

**Cost and memory.** `render.yaml` selects the Standard plan (2 GB, paid). Free and Starter
have 512 MB; PyTorch plus this app may not fit, and that has not been tested here. To try
the free plan: set `plan: free`, delete the `disk` block and the `DATABASE_PATH` variable.

**Persistence.** A persistent disk needs a paid plan and is mounted at `/var/data`.
Without one, the filesystem is temporary and history is lost on every restart or redeploy.
Free services also spin down after 15 minutes idle and take about a minute to wake.

**Keep one instance and one Gunicorn worker.** SQLite is a single file; threads handle
concurrency and inference is serialised by a lock.

**Public access.** Without `APP_PASSWORD`, anyone with the URL can view and delete history.

## Performance limits

- CPU inference handles one image at a time; extra requests wait.
- Input is resized to 640 px, so very small faces in large crowd photos are often missed.
- At most 1000 faces per image, 10 MB and 25 megapixels per upload.

## Troubleshooting

| Problem | Fix |
|---|---|
| `externally-managed-environment` | Activate the virtual environment first |
| No matching `torch` | Check `python --version`; create the venv with Python 3.13 (`uv venv --python 3.13`, then `uv pip install ...`) |
| `/api/health` returns 503 | Check `models/best.pt` exists and read the server log |
| Port in use | `PORT=8000 python app.py` |
| Permission error on `/var/data` | Disk not attached; remove `DATABASE_PATH` |
| Render restarts / out of memory | Use a larger plan, keep `TORCH_THREADS=1` |
| `database is locked` | Make sure only one app process uses the database |

## Licence note

Ultralytics YOLOv8 is AGPL-3.0 (or a paid licence), which matters if you distribute the app
or offer it as a service. Chart.js (bundled in `static/assets`) is MIT.
