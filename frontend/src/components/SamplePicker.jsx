import React, { useEffect, useState } from "react";
import { getSamples } from "../api.js";

export default function SamplePicker({ onAnalyze, busy }) {
  const [samples, setSamples] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    getSamples()
      .then(setSamples)
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <p className="error">
        Couldn’t reach the API ({error}). Is the backend running on :8000?
      </p>
    );
  }

  return (
    <div className="samples">
      <p className="hint">
        Run a built-in situation through the full pipeline — no video or GPU
        needed. Each one is hand-authored in pitch coordinates.
      </p>
      <ul>
        {samples.map((s) => (
          <li key={s.name}>
            <button
              className="sample"
              disabled={busy}
              onClick={() => onAnalyze(s.name)}
            >
              <span className="sample__name">{s.name.replace(/_/g, " ")}</span>
              <span className="sample__desc">{s.description}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
