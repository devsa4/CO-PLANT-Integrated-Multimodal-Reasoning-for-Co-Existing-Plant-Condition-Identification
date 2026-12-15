# CO-PLANT soil predictor

The portable Gradient Boosting model takes 12 soil measurements and returns a fertility prediction, a model score, NPK readings and optional SHAP contributions. It runs locally on CPU with NumPy. Inference requires no training dataset, GPU, scikit-learn, joblib or external service.

## Quick start

Keep the folder named `soil_artifacts`. Run these commands from its **parent directory** in your backend environment. Python 3.12 is recommended.

```bash
python -m pip install -r soil_artifacts/requirements.txt
python -m soil_artifacts.example
```

The bundled example should return **Fertile** with a score of **99.11**. It assumes compatible NPK measurements for demonstration.

## Python integration

```python
from soil_artifacts.example import soil_input
from soil_artifacts.soil_predictor import soil_report

report = soil_report(soil_input)
print(report)
```

Replace `soil_input` with the request dictionary in your application. Return the resulting dictionary directly from a JSON endpoint. The model loads once when the module is imported.

| Keyword option | Default | Effect |
|---|---|---|
| `npk_confirmed` | `False` | Keeps N, P and K visible with status `Unassessed`. Set to `True` only after verifying all three measurements against the lab requirements below. It does not control the other eight status classes. |
| `include_shap` | `True` | Returns the three largest contributions by absolute size. Set to `False` for faster responses without the `shap` key. |

## Input JSON

Send exactly these 12 case-sensitive keys as finite, nonnegative numbers. pH must be between 0 and 14 inclusive. Omit units from the numeric values. Keep crop names and other metadata outside this dictionary. Never substitute zero for a missing test.

```json
{
  "N": 250,
  "P": 15,
  "K": 350,
  "pH": 6.8,
  "EC": 0.45,
  "OC": 0.65,
  "S": 12.5,
  "Zn": 0.8,
  "Fe": 5.2,
  "Cu": 0.9,
  "Mn": 7.5,
  "B": 0.6
}
```

### Measurement guide

**Units are provisional.** The [published study](https://doi.org/10.1038/s41598-026-50366-9) reports the units below. Its summary statistics differ from the training CSV. Verify the source units, lab methods and label definitions before using the predictions for field decisions. The module performs no unit conversion.

| Key | Measurement | Reported unit |
|---|---|---|
| N | Nitrogen | kg/ha |
| P | Phosphorus | kg/ha |
| K | Potassium | kg/ha |
| pH | Soil pH | Unitless |
| EC | Electrical conductivity | dS/m |
| OC | Organic carbon | % |
| S | Sulphur | mg/kg |
| Zn | Zinc | mg/kg |
| Fe | Iron | mg/kg |
| Cu | Copper | mg/kg |
| Mn | Manganese | mg/kg |
| B | Boron | mg/kg |

## Example output

The bundled example calls `soil_report(soil_input, npk_confirmed=True)` and returns this JSON.

```json
{
  "fertility": "Fertile",
  "model_score": 99.11,
  "nutrients": {
    "N": {"value": 250.0, "status": "Adequate"},
    "P": {"value": 15.0, "status": "Adequate"},
    "K": {"value": 350.0, "status": "High"},
    "pH": {"value": 6.8, "status": "Neutral"},
    "EC": {"value": 0.45, "status": "Normal"},
    "OC": {"value": 0.65, "status": "Medium"},
    "S": {"value": 12.5, "status": "Adequate"},
    "Zn": {"value": 0.8, "status": "Adequate"},
    "Fe": {"value": 5.2, "status": "Adequate"},
    "Cu": {"value": 0.9, "status": "Adequate"},
    "Mn": {"value": 7.5, "status": "Adequate"},
    "B": {"value": 0.6, "status": "Adequate"}
  },
  "shap": {"P": 35.83, "N": 5.04, "S": 4.32}
}
```

- **Fertility** uses the provisional labels Less Fertile (0), Fertile (1) and Highly Fertile (2).
- **Model score** is the predicted class score on a 0–100 scale. It is uncalibrated. A score of 99.11 does not imply 99.11% accuracy.
- **Nutrients** uses separate rules for available elemental N, P and K measured in kg/ha with comparable lab methods. Check whether the report gives P₂O₅ or K₂O instead of elemental P or K. Leave confirmation off if uncertain.
- **SHAP** values show how each feature moved the predicted class score in percentage points relative to a 16-row background. Positive values raise that score. Negative values lower it. The top three omit other contributions and cannot establish a nutrient deficiency.

The predictor also returns general screening statuses for the other eight soil inputs. pH is classed as Acidic below 6.5, Neutral from 6.5 through 7.5, and Alkaline above 7.5. EC is Normal below 1 dS/m, Critical from 1 through 2, and Injurious above 2. OC is Low below 0.5%, Medium from 0.5 through 0.75%, and High above 0.75%. The critical limits are S 10, Zn 0.6, Fe 4.5, Cu 0.2, Mn 2.5 and B 0.5 mg/kg; values below a limit are Low and values at or above it are Adequate. These are screening labels, not crop-specific fertilizer recommendations. The S and micronutrient limits assume the compatible extraction methods described in the official [Soil Sampling & Testing Manual](https://soilhealth.dac.gov.in/files/Manual/14072023Manual_Class_9_10.pdf); pH and OC classes follow the [ICAR-NBSS&LUP training manual](https://icar-nbsslup.org.in/wp-content/uploads/2021/Training_manuals/NBSS%26LUP_TrainingManual.pdf). EC bands follow the published [soil-test rating chart](https://or.niscpr.res.in/index.php/JIAEM/article/download/896/152). Test methods and extraction ratios can change interpretation, so retain `Unassessed` for NPK unless the lab method and units are verified.

The [TNAU soil rating chart](https://agritech.tnau.ac.in/agriculture/agri_soil_soilratingchart.html) provides the general medium bands shown as Adequate. These bands do not establish crop-specific targets or fertilizer doses.

| Available nutrient | Low | Adequate, inclusive | High |
|---|---:|---:|---:|
| N (kg/ha) | <240 | 240–480 | >480 |
| P (kg/ha) | <11 | 11–22 | >22 |
| K (kg/ha) | <110 | 110–280 | >280 |

## Optional FastAPI endpoint

Install the web dependencies separately with `python -m pip install fastapi uvicorn`. Save this example as `app.py` **beside** the soil_artifacts folder, or add the route to an existing FastAPI app.

```python
from fastapi import FastAPI, HTTPException
from soil_artifacts.soil_predictor import soil_report

app = FastAPI()

@app.post("/soil/predict")
def predict(profile: dict, include_shap: bool = True):
    try:
        return soil_report(profile, npk_confirmed=False, include_shap=include_shap)
    except (ValueError, TypeError, OverflowError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
```

Run `python -m uvicorn app:app --reload` for local development. Open [the interactive docs](http://127.0.0.1:8000/docs), select **POST /soil/predict**, click **Try it out**, and paste the input JSON directly into the request body.

The endpoint leaves the N, P and K statuses **Unassessed** unless its caller confirms compatible lab units. The other eight values receive the general screening statuses documented above. The bundled demonstration assumes NPK confirmation. Use `POST /soil/predict?include_shap=false` to skip explanations. Invalid measurements return HTTP 422.

## Frontend and RAG handoff

Display the fertility label, score and all 12 measured soil values with their statuses. Keep NPK `Unassessed` when units are unknown. Send crop context, the original measurements, verified units and the result separately to the RAG assistant. These statuses are screening classes, not crop-specific fertilizer doses; avoid inferring fertilizer doses from SHAP scores.

## Files to commit

Upload the extracted folder with these files. Exclude virtual environments and Python caches.

```text
soil_artifacts/
├── __init__.py
├── soil_predictor.py
├── soil_weights.npz
├── requirements.txt
├── example.py
├── evaluation.json
├── cv_results.csv
└── README.md
```

Keep `soil_weights.npz` beside `soil_predictor.py`. It contains the trained trees and SHAP background. The two evaluation files document model selection and testing. They are optional at runtime.

## Evaluation and troubleshooting

The model was fitted on 704 development rows. It classified 154 of 176 held-out samples correctly (87.5% accuracy, 0.7143 macro F1). It identified only 3 of 8 Highly Fertile samples. Treat this class with particular caution.

- **No module named soil_artifacts** — Run Python from the folder containing soil_artifacts. Check for an extra nested folder after extraction.
- **Missing soil_weights.npz** — Confirm the weights were committed and downloaded with the predictor.
- **An error mentioning _loss or joblib** — An older predictor is loaded. Replace the old package with the portable folder and restart the Jupyter kernel or backend process. Import soil_report again.
