
import React, {useMemo, useState} from "react";
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Popup,
  useMap
} from "react-leaflet";
import HeatLayer from "./HeatLayer";

const API = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

const colors = {
  "Low": "#16a36a",
  "Moderate": "#e3b341",
  "High": "#ed8b32",
  "Severe": "#dc4c4c",
  "No Travel": "#762d83"
};

function FitRoutes({routes}) {
  const map = useMap();

  React.useEffect(() => {
    if (routes?.length) {
      const all = routes.flatMap(r =>
        r.geometry.map(c => [c[1], c[0]])
      );

      if (all.length) {
        map.fitBounds(all, {padding: [30, 30]});
      }
    }
  }, [routes, map]);

  return null;
}

function fmtDuration(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.round((seconds % 3600) / 60);

  return h ? `${h}h ${m}m` : `${m}m`;
}

export default function App() {

  const [form, setForm] = useState({
    origin: "Coimbatore, India",
    destination: "Chennai, India",
    departure_datetime: "2026-12-16T08:00",
    load_weight_lb: "25000",
    sampling_interval_miles: "25"
  });

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(1);
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);

  const update = e =>
    setForm({...form, [e.target.name]: e.target.value});

  async function submit(e) {
    e.preventDefault();

    setLoading(true);
    setError("");
    setData(null);

    try {
      const response = await fetch(`${API}/api/routes/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          ...form,
          load_weight_lb: Number(form.load_weight_lb),
          sampling_interval_miles: Number(form.sampling_interval_miles),
          departure_datetime: new Date(
            form.departure_datetime
          ).toISOString()
        })
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.error || "Unable to calculate routes."
        );
      }

      setData(result);
      setSelected(result.recommended_route_id || 1);
      setHour(0);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const active = data?.routes?.find(r => r.id === selected);

  const heatPoints = useMemo(() => {
    if (!data) return [];

    return data.routes.flatMap(route =>
      route.checkpoints.map(cp => {
        const f = cp.forecast?.reduce(
          (best, x) =>
            Math.abs(x.hour - hour) <
            Math.abs((best?.hour ?? 999) - hour)
              ? x
              : best,
          null
        );

        if (!f) return null;

        const intensity = Math.min(
          1,
          Math.max(
            f.wind_mph / 65,
            f.rain_in_hr / 1.2,
            f.snow_in_hr / 3.5
          )
        );

        return [cp.lat, cp.lon, intensity];
      }).filter(Boolean)
    );
  }, [data, hour]);

  return (
    <div className="app">

      <header>
        <div>
         {/* <span className="eyebrow">
            SPOTTER · LOGISTICS INTELLIGENCE
          </span>*/}

          <h1>Weather-aware truck routing</h1>

          <p>
            Compare routes using forecast conditions,
            cargo weight and estimated arrival times.
          </p>
        </div>

       {/*<div className="status">
          ROUTE SAFETY ANALYSIS
        </div>*/}
      </header>

      <main>

        {/* Trip input form */}
        <section className="panel form-panel">

          <h2>Plan your trip</h2>

          <form onSubmit={submit}>

            <label>
              Origin
              <input
                name="origin"
                value={form.origin}
                onChange={update}
                required
                placeholder="City or address"
              />
            </label>

            <label>
              Destination
              <input
                name="destination"
                value={form.destination}
                onChange={update}
                required
                placeholder="City or address"
              />
            </label>

            <div className="two">

              <label>
                Departure date & time
                <input
                  type="datetime-local"
                  name="departure_datetime"
                  value={form.departure_datetime}
                  onChange={update}
                  required
                />
              </label>

              <label>
                Load weight (lb)
                <input
                  type="number"
                  min="0"
                  name="load_weight_lb"
                  value={form.load_weight_lb}
                  onChange={update}
                  required
                />
              </label>

            </div>

            <label>
              Weather sampling interval

              <select
                name="sampling_interval_miles"
                value={form.sampling_interval_miles}
                onChange={update}
              >
                <option value="10">Every 10 miles</option>
                <option value="25">Every 25 miles</option>
                <option value="50">Every 50 miles</option>
              </select>
            </label>

            <button disabled={loading}>
              {loading ? "Analyzing routes…" : "Find safest routes"}
              <span>→</span>
            </button>

          </form>

          {error && <div className="error">{error}</div>}

          <p className="hint">
            Weather forecasts are evaluated at each checkpoint's
            estimated arrival time.
          </p>

        </section>

        {/* Route results */}
        <section className="results">

          {data && (
            <>

              <div className="section-heading">

                <div>
                  <span className="eyebrow">
                    ANALYSIS RESULTS
                  </span>

                  <h2>
                    {data.origin}
                    <span className="arrow"> → </span>
                    {data.destination}
                  </h2>
                </div>

                <span className="count">
                  {data.routes_returned} route option(s)
                </span>

              </div>

              {/* LONG-DISTANCE NOTIFICATION */}
              {data?.route_message && (
                <div className="route-notice">

                  <div className="route-notice-icon">
                    ℹ️
                  </div>

                  <div>
                    <h3>Long-distance journey</h3>

                    <p>{data.route_message}</p>

                    <span>
                      Distance: {data.route_distance_km} km
                    </span>
                  </div>

                </div>
              )}

              {/* Route cards */}
              <div className="route-grid">

                {data.routes.map(r => (
                  <button
                    key={r.id}
                    className={`route-card ${
                      selected === r.id ? "chosen" : ""
                    }`}
                    onClick={() => setSelected(r.id)}
                  >

                    <div className="route-top">
                      <strong>{r.name}</strong>

                      {r.recommended && (
                        <span className="recommended">
                          BEST MATCH
                        </span>
                      )}
                    </div>

                    <div className="route-metrics">

                      <div>
                        <b>{r.distance_miles}</b>
                        <small>miles</small>
                      </div>

                      <div>
                        <b>{fmtDuration(r.duration_seconds)}</b>
                        <small>duration</small>
                      </div>

                      <div>
                        <b>{r.average_risk_score.toFixed(2)}</b>
                        <small>avg risk</small>
                      </div>

                    </div>

                    <div className="risk-strip">

                      {["Low", "Moderate", "High", "Severe", "No Travel"].map(l => (
                        <span
                          key={l}
                          style={{
                            width: `${
                              r.miles_by_level[l] /
                              Math.max(r.distance_miles, 1) * 100
                            }%`,
                            background: colors[l]
                          }}
                          title={`${l}: ${r.miles_by_level[l]} mi`}
                        />
                      ))}

                    </div>

                    <small className="risk-summary">
                      Severe {r.miles_by_level.Severe} mi ·
                      High {r.miles_by_level.High} mi ·
                      {r.checkpoints.length} checkpoints
                    </small>

                  </button>
                ))}

              </div>

            </>
          )}

          {/* Map */}
          <div className="map-heading">

            <div>
              <h2>Route map</h2>
              <p>
                Routes, checkpoint conditions and forecast corridor
              </p>
            </div>

            {data && (
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={showHeat}
                  onChange={e => setShowHeat(e.target.checked)}
                />
                Weather heatmap
              </label>
            )}

          </div>

          <div className="map-wrap">

            <MapContainer
              center={[20, 0]}
              zoom={3}
              scrollWheelZoom
              className="map"
            >

              <TileLayer
                attribution='&copy; OpenStreetMap contributors'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />

              {data && (
                <>

                  <FitRoutes routes={data.routes} />

                  {data.routes.map(r => (
                    <Polyline
                      key={r.id}
                      positions={r.geometry.map(c => [c[1], c[0]])}
                      pathOptions={{
                        color: r.recommended
                          ? "#0d9b79"
                          : colors[
                              r.checkpoints.reduce(
                                (a, c) =>
                                  c.risk.score > a.risk.score ? c : a,
                                r.checkpoints[0]
                              ).risk.level
                            ],
                        weight: r.id === selected ? 6 : 3,
                        opacity: r.id === selected ? 1 : 0.55
                      }}
                    />
                  ))}

                  {active?.checkpoints.map(cp => (
                    <CircleMarker
                      key={cp.index}
                      center={[cp.lat, cp.lon]}
                      radius={6}
                      pathOptions={{
                        color: "#fff",
                        weight: 2,
                        fillColor: colors[cp.risk.level],
                        fillOpacity: 1
                      }}
                    >

                      <Popup>
                        <b>{cp.risk.level} risk</b>
                        <br />
                        ETA: {new Date(cp.eta).toLocaleString()}
                        <br />
                        Wind: {cp.weather.wind_mph} mph
                        <br />
                        Rain: {cp.weather.rain_in_hr} in/hr
                        <br />
                        Snow: {cp.weather.snow_in_hr} in/hr
                        <br />
                        Interval: {cp.interval_miles} miles
                      </Popup>

                    </CircleMarker>
                  ))}

                  {showHeat && <HeatLayer points={heatPoints} />}

                </>
              )}

            </MapContainer>

          </div>

          <div className="legend">
            {Object.entries(colors).map(([k, v]) => (
              <span key={k}>
                <i style={{background: v}} />
                {k}
              </span>
            ))}
          </div>

          {/* Weather forecast slider */}
          {data && (
            <div className="forecast panel">

              <div className="forecast-top">

                <div>
                  <h3>Weather corridor forecast</h3>
                  <p>
                    Stored forecast · no new request while scrubbing
                  </p>
                </div>

                <strong>+{hour}h</strong>

              </div>

              <input
                className="slider"
                type="range"
                min="0"
                max="48"
                step="1"
                value={hour}
                onChange={e => setHour(Number(e.target.value))}
              />

              <div className="slider-labels">
                <span>Departure</span>
                <span>24 hours</span>
                <span>48 hours</span>
              </div>

            </div>
          )}

          {/* Checkpoint details */}
          {active && (
            <div className="panel checkpoint-panel">

              <div className="forecast-top">

                <div>
                  <h3>{active.name} checkpoints</h3>
                  <p>{active.recommendation_reason}</p>
                </div>

                <span
                  className="risk-pill"
                  style={{
                    background: colors[
                      active.checkpoints.reduce(
                        (a, c) =>
                          c.risk.score > a.risk.score ? c : a,
                        active.checkpoints[0]
                      ).risk.level
                    ]
                  }}
                >
                  {active.checkpoints.reduce(
                    (a, c) =>
                      c.risk.score > a.risk.score ? c : a,
                    active.checkpoints[0]
                  ).risk.level} max
                </span>

              </div>

              <div className="table-scroll">

                <table>

                  <thead>
                    <tr>
                      <th>Checkpoint</th>
                      <th>ETA</th>
                      <th>Wind</th>
                      <th>Rain</th>
                      <th>Snow</th>
                      <th>Risk</th>
                    </tr>
                  </thead>

                  <tbody>
                    {active.checkpoints.map(cp => (
                      <tr key={cp.index}>
                        <td>{cp.mile} mi</td>
                        <td>{new Date(cp.eta).toLocaleString()}</td>
                        <td>{cp.weather.wind_mph} mph</td>
                        <td>{cp.weather.rain_in_hr} in/hr</td>
                        <td>{cp.weather.snow_in_hr} in/hr</td>
                        <td>
                          <span
                            className="risk-text"
                            style={{color: colors[cp.risk.level]}}
                          >
                            {cp.risk.level}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>

                </table>

              </div>

            </div>
          )}

        </section>

      </main>

      <footer>
        Weather-Aware Truck Routing · Assessment prototype ·
        Verify official road and weather advisories before dispatch.
      </footer>

    </div>
  );
}
