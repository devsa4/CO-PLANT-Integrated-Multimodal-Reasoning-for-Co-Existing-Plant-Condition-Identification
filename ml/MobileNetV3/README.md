# CO-PLANT Leaf Diagnosis API

Upload one leaf photo to `POST /predict` to get a predicted condition and a confidence score. The FastAPI service loads the trained MobileNetV3-Large model once at startup and can run on a CPU.

Example response

```json
{
  "diagnosis": "Early Blight",
  "confidence": 98.76
}
```

## Run locally

### 1. Get the files

Clone this repository or download and extract its ZIP. Open a terminal in the directory containing `server.py`. Use Python 3.12 for the commands below.

| File | Purpose |
| --- | --- |
| `best.pt` | Trained weights and the ordered list of 38 classes |
| `leaf_predictor.py` | Image preprocessing, prediction and FastAPI routes |
| `server.py` | Uvicorn server entry point |
| `requirements.txt` | Python dependencies |
| `predictLeaf.js` | Browser helper for uploading a photo |

Keep `best.pt` beside `leaf_predictor.py` or set `CPLANT_CHECKPOINT` to the full path of the checkpoint. If the file is missing, obtain it from the model developer before starting the service.

### 2. Create and activate a virtual environment

**Windows Command Prompt**

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
```

**Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies and start the API

These commands target a CPU deployment on Windows or Linux x86-64. Run them in the activated environment.

```sh
python -m pip install torch==2.15.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python server.py
```

Keep this terminal open while using the local API. On subsequent launches, activate the environment and run `python server.py`.

### 4. Check the service and make a prediction

1. Open [GET /health](http://127.0.0.1:8000/health) on the computer running the service. A successful startup returns `"status": "ready"` along with the model name, class count and device.
2. Open [the interactive API docs](http://127.0.0.1:8000/docs) and expand **POST /predict**.
3. Select **Try it out**, choose a leaf photo in the **file** field and click **Execute**.
4. Check for HTTP 200 and a response containing `diagnosis` and `confidence`.

To send the same request from a second terminal, replace `sample.jpg` with a path to a photo. On Windows CMD, use `curl.exe` if needed.

```sh
curl -F "file=@sample.jpg" http://127.0.0.1:8000/predict
```

## Deploy on a host server

Connect the GitHub repository to a host that runs Python web services. Set the working directory to the folder containing `server.py`. If the model lives in a larger app repository, use the model subdirectory as the service root.

| Setting | Value |
| --- | --- |
| Python | 3.12 |
| Build | Run both pip install commands from step 3, in order |
| Start | `python server.py` |
| Health check | `/health` |
| Bind address | `0.0.0.0` |
| Port | The host's `PORT` value, defaulting to `8000` |

Set environment variables in the host's service settings before startup.

| Variable | When to set it | Example |
| --- | --- | --- |
| `PORT` | The host assigns a listening port | `8000` |
| `CPLANT_CHECKPOINT` | The model is mounted outside the source directory | `/models/best.pt` |
| `CPLANT_ORIGINS` | The browser calls the API directly from another origin | `https://app.example.com,http://localhost:5173` |

Each allowed origin includes its scheme, hostname and port when applicable. Omit paths and trailing slashes. Restart the service after changing these values.

Once deployed, open `https://YOUR-API-HOST/health` and repeat the photo upload at `https://YOUR-API-HOST/docs`. Use the deployed HTTPS address in the application. A browser interprets `localhost` as the device running that browser.

## Connect the application

### Browser or PWA

Copy `predictLeaf.js` into the frontend source folder. Pass a browser File from an image picker. The helper builds the multipart request and returns the parsed result.

```js
import { predictLeaf } from "./predictLeaf.js";

async function onPhotoSelected(event) {
  const file = event.target.files?.[0];
  if (!file) return;

  try {
    const result = await predictLeaf(file, "https://YOUR-API-HOST");
    console.log(result.diagnosis, result.confidence + "%");
  } catch (error) {
    console.error("Prediction failed", error.message);
  }
}
```

Replace the placeholder with the API origin. The helper appends `/predict` automatically. If your app backend proxies `/predict` on the frontend's own origin, call `predictLeaf(file)` with one argument.

### Existing Python backend

With the module on the Python import path, initialize the predictor once at application startup and reuse it for each request. It accepts uploaded bytes, a local image path or a PIL image.

```python
from leaf_predictor import LeafPredictor

predictor = LeafPredictor()

def diagnose_leaf(uploaded_bytes):
    return predictor.predict(uploaded_bytes)
```

## API reference

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/health` | Report readiness, model name, class count and device |
| POST | `/predict` | Classify one uploaded photo |
| GET | `/docs` | Open the interactive API documentation |

Send `multipart/form-data` with the field name `file`. The API accepts a single still JPEG, PNG or WebP up to 10 MiB and 25 megapixels.

| HTTP status | Meaning | Action |
| --- | --- | --- |
| 200 | Prediction returned | Read `diagnosis` and `confidence` |
| 400 | Unreadable, animated, unsupported or over 25 megapixels | Use a smaller, valid still photo |
| 413 | File exceeds 10 MiB | Compress or resize the photo |
| 422 | Missing or invalid upload field | Send a file in the field named `file` |

## Interpreting results

The model was trained on PlantVillage. It selects one of 38 crop-condition labels and displays only the condition, including `Healthy` where applicable. The confidence value is the top label's softmax score expressed as a percentage. It is uncalibrated and does not measure disease severity. Scores for the same condition across crops are not added together.

The model always selects a supported label. Photos of unsupported plants, unrelated objects or unfamiliar field conditions can still receive high scores. Present the result as a predicted condition.

## Troubleshooting

- **Checkpoint fails to load** — Verify that the deployed file contains the trained MobileNetV3-Large weights and class list. The loader expects the keys `model_state_dict` and `classes`.
- **The docs work but the browser app fails** — Check the deployed API URL and the exact frontend origin in `CPLANT_ORIGINS`. Restart the service after editing it.
- **The host rejects an upload before it reaches the API** — Check the host or proxy request limit. Allow room for multipart headers above the 10 MiB file limit.
