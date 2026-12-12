# Smart Irrigation Agent

## Run the app
First time:

    python3 -m venv backend/.venv
    backend/.venv/bin/pip install -r backend/requirements.txt
    npm --prefix frontend install

Trained models are not stored in git. Create them once:

    cd model
    ../backend/.venv/bin/python train_colab.py --data ../data/irrigation_clean.csv --out artifacts
    ../backend/.venv/bin/python train_forecast.py --data ../data/irrigation_clean.csv
    cd ..

The landing page video is not stored in git either. Without it a drawn landscape is shown. To add it
([Mixkit free licence](https://mixkit.co/license/#videoFree)):

    curl -o frontend/public/landscape.mp4 https://assets.mixkit.co/videos/41397/41397-1080.mp4

Then, in two terminals:

    backend/.venv/bin/uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
    npm --prefix frontend run dev

Open http://localhost:5173, or `http://<this-computer's-IP>:5173` from another PC on the same
network (find the IP with `ipconfig getifaddr en0`). There is no login, so use a trusted network.
 For free-form chat, copy `backend/.env.example` to
`backend/.env` and add an Anthropic API key (usage is billed to that key).

## Train the model on this computer
    cd model
    ../backend/.venv/bin/python train_colab.py --data ../data/irrigation_clean.csv --out artifacts

Restart the backend afterwards.

## Or train in Google Colab
1. `python3 model/make_colab_bundle.py`
2. Open `model/train_colab.ipynb` in Colab and upload `model/colab_bundle.zip` when asked.
3. Run the cells, then put the two downloaded files in `model/artifacts/`.
4. Restart the backend. `/api/state` should report the model as `active`.

## Sensor health check
Before anything else the agent asks whether the reading can be believed. A probe that is
unplugged, stuck or jumping stops watering. Results: `model/reports/SENSOR_REPORT.md`.

## Agent flow (LangGraph)

    reading -> assess --blocked--> pause -> end
                  |
                  +---clear----> predict -> plan -> end   (SCHEDULE | KEEP | MONITOR)

| Setting | Default | Meaning |
|---|---|---|
| wet_below | 520 | at or below: moisture met, pause |
| dry_above | 580 | at or above: water |
| between | | model decides; without a model, monitor |
| critical_above | 610 | water immediately, even at midday |

Cycles otherwise start in cool hours (05-09, 17-21).

## Forecast, database and reports

    cd model
    ../backend/.venv/bin/python train_forecast.py --data ../data/irrigation_clean.csv
    ../backend/.venv/bin/python evaluate.py --data ../data/irrigation_clean.csv
    ../backend/.venv/bin/python train_sensor_check.py --data ../data/irrigation_clean.csv

Readings, decisions and cycles are stored in `data/irrigation.db` (SQLite). **Start over** clears it.

- `model/reports/MODEL_REPORT.md` - model evaluation
- `eda/EDA_REPORT.md` - data findings and limits
