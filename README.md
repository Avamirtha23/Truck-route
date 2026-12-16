# Weather-Aware Truck Routing

React (Vite) + Django REST Framework application for the Spotter Full Stack Developer assessment.

## Features
- Three alternative HGV routes from OpenRouteService (when the provider returns three alternatives).
- Weather checkpoints at a configurable fixed interval (10, 25, or 50 miles; default 25).
- Checkpoint arrival estimates derived from OpenRouteService step durations.
- Open-Meteo hourly weather forecasts (wind mph, precipitation inches/hour, snowfall inches/hour).
- Weather and load risk classification, route ranking, route summaries, Leaflet map and forecast-hour heat layer.
- Backend weather cache. Moving the forecast slider does not call the API.

## 1. Requirements
- Python 3.10+
- Node.js 18+
- OpenRouteService API key

Open-Meteo forecast is public and does not require a key. If you have a separate weather API key, this starter uses Open-Meteo by default; tell me the provider name and I can adapt the weather client.

## 2. Backend setup
Open a terminal in `backend`:

```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Open `backend/.env` and paste your OpenRouteService key into `ORS_API_KEY`.

Run:
```bash
python manage.py migrate
python manage.py runserver
```

API endpoint: `POST http://127.0.0.1:8000/api/routes/`

Example JSON:
```json
{
  "origin": "Coimbatore, India",
  "destination": "Chennai, India",
  "departure_datetime": "2026-12-16T08:00:00+05:30",
  "load_weight_lb": 25000,
  "sampling_interval_miles": 25
}
```

## 3. Frontend setup
Open another terminal in `frontend`:

```bash
npm install
copy .env.example .env
npm run dev
```

Open the Vite URL (normally http://localhost:5173).

## 4. API keys
- Put the routing key only in `backend/.env`; never put it in React or commit `.env`.
- `backend/.env.example` is safe to commit.
- Open-Meteo is configured in `backend/routes/weather.py`. It currently needs no API key.

## 5. Risk assumptions
- Threshold intervals are lower-inclusive and upper-exclusive, as specified in the build plan.
- The checkpoint level is the worst of wind, rain and snow.
- Load rules can only increase risk.
- Sampling uses one fixed interval selected by the user (10/25/50 miles), default 25 miles.
- Each checkpoint represents the interval since the previous checkpoint; that interval's miles are assigned to its risk level.
- Checkpoint ETA uses ORS step durations mapped onto route geometry. If step geometry metadata is unavailable, the backend uses route duration distributed by route distance as a documented fallback.
- Weather is selected from the forecast hour nearest the checkpoint ETA.
- Route ordering: No Travel routes last, then fewest Severe miles, fewest High miles, lowest average risk score, shortest duration.
- The heatmap slider selects a stored forecast hour from 0–48 hours after departure; it does not make a request on slider movement.
- Open-Meteo forecast availability depends on its forecast horizon and supported locations.

## 6. Notes / limitations
- ORS may return fewer than three alternatives for some origin/destination pairs. The API reports the number returned rather than fabricating routes.
- Geocoding and route availability depend on ORS coverage and API limits.
- This is an assessment prototype, not a certified dispatch/safety system. Always check official road and weather advisories.
