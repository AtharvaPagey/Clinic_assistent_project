import React, { useState } from 'react';

function formatScore(score) {
  if (typeof score !== 'number') return '0.0%';
  const pct = score <= 1 ? score * 100 : score;
  return pct.toFixed(1) + '%';
}

export default function PredictionResults({ predictions, diseaseNames }) {
  const [openIndex, setOpenIndex] = useState(0); 

  return (
    <div className="predictions-accordion">
      {diseaseNames.map((name, i) => {
        const d = predictions[name];
        if (!d) return null; // Safety check

        const isOpen = openIndex === i;
        const isTop = i === 0;

        return (
          <div
            key={name}
            className={`accordion-card ${isTop ? 'top-match' : ''} ${isOpen ? 'open' : ''}`}
            onClick={() => setOpenIndex(isOpen ? null : i)}
          >
            <div className="accordion-header">
              <div className="accordion-title-row">
                {isTop && <span className="badge-top">Primary Match</span>}
                <h3 className="accordion-disease-name">{name}</h3>
              </div>
              <div className="accordion-meta">
                <span className="accordion-score">Match: {formatScore(d.score)}</span>
                <span className={`accordion-chevron ${isOpen ? 'rotated' : ''}`}>▾</span>
              </div>
            </div>

            {isOpen && (
              <div className="accordion-body" onClick={e => e.stopPropagation()}>
                
                {/* 1. Numbers from the Backend */}
                <div className="acc-item">
                  <strong>Analysis Details</strong>
                  <p>Symptoms Matched: {d.symptomsMatched ?? 0}</p>
                </div>

                {/* 2. Restored Detailed Data Blocks */}
                {d.definition && (
                  <div className="acc-item">
                    <strong>What it is</strong>
                    <p>{d.definition}</p>
                  </div>
                )}

                {d.logic && (
                  <div className="acc-item">
                    <strong>Why these symptoms?</strong>
                    <p>{d.logic}</p>
                  </div>
                )}

                {d.risks && (
                  <div className="acc-item">
                    <strong>Risk factors</strong>
                    <p>{d.risks}</p>
                  </div>
                )}

                {d.doctor_advice && (
                  <div className="acc-item warning">
                    <strong>When to see a doctor</strong>
                    <p>{d.doctor_advice}</p>
                  </div>
                )}

                {d.recommendations?.length > 0 && (
                  <div className="acc-item">
                    <strong>Recommendations</strong>
                    <ul>
                      {d.recommendations.map((rec, j) => <li key={j}>{rec}</li>)}
                    </ul>
                  </div>
                )}
                
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}