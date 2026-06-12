import React, { useState } from "react";
import SamplePicker from "./components/SamplePicker.jsx";
import ClipUpload from "./components/ClipUpload.jsx";
import AnalysisView from "./components/AnalysisView.jsx";
import { analyzeSample, analyzeBundledClip, analyzeUploaded } from "./api.js";

export default function App() {
  const [tab, setTab] = useState("upload");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  async function run(promise) {
    setBusy(true);
    setError(null);
    try {
      setResult(await promise);
    } catch (e) {
      setError(e.message);
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar__brand">
          <span className="topbar__logo">A</span>
          <div>
            <div className="topbar__name">ATHENA</div>
            <div className="topbar__tag">VAR DECISION SUPPORT SYSTEM</div>
          </div>
        </div>
        <div className="topbar__status">● SYSTEM ONLINE</div>
      </header>

      {!result && (
        <>
          <div className="hero">
            <h1>AI-Powered <span>VAR Analysis</span></h1>
            <p>
              Upload a match clip and ATHENA will detect players, compute the
              offside line, and deliver a decision with confidence scoring.
            </p>
          </div>

          <nav className="tabs">
            <button className={tab === "upload" ? "active" : ""}
                    onClick={() => setTab("upload")}>
              Upload a clip
            </button>
            <button className={tab === "samples" ? "active" : ""}
                    onClick={() => setTab("samples")}>
              Sample situations
            </button>
          </nav>

          <section className="panel">
            {tab === "samples" ? (
              <SamplePicker onAnalyze={(name) => run(analyzeSample(name))} busy={busy} />
            ) : (
              <ClipUpload
                onAnalyzeUploaded={(token, mf, H) => run(analyzeUploaded(token, mf, H))}
                onAnalyzeBundled={(mf, sample) => run(analyzeBundledClip(mf, sample))}
                busy={busy}
              />
            )}
          </section>
          {busy && (
            <p className="working">Analysing… player detection runs offline on
              CPU; a 10-second clip takes a minute or two.</p>
          )}
        </>
      )}

      {error && <p className="error">⚠ {error}</p>}

      {result && <AnalysisView result={result} onReset={() => setResult(null)} />}

      <footer className="foot">
        ATHENA reports probabilities and cites the Laws of the Game. It supports
        the referee; it does not replace one.
      </footer>
    </div>
  );
}
