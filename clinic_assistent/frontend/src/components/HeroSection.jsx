import React, { useState, useEffect, useRef } from 'react';

const STATIC_SUGGESTIONS = [
  "Fever",
  "Fatal Fatigue",
  "Fatigue",
  "Chest Pressure",
  "Nausea"
];

export default function HeroSection({ query, setQuery, onSelectSuggestion, onAddCustom }) {

  const [dynamicSuggestions, setDynamicSuggestions] = useState([]);
  const [isFetching, setIsFetching] = useState(false);

  const latestQueryRef = useRef(query);

  useEffect(() => {
    latestQueryRef.current = query;

    if (query.trim().length < 5) {
      setDynamicSuggestions([]);
      return;
    }

    const controller = new AbortController();
    setIsFetching(true);

    const fetchSuggestions = async () => {
      try {
        const res = await fetch(
          `http://localhost:8000/api/suggest-symptoms?q=${encodeURIComponent(query.trim())}`,
          { signal: controller.signal }
        );

        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();

        if (latestQueryRef.current === query) {
          setDynamicSuggestions(data.suggestions ?? []);
        }
      } catch (err) {
        if (err.name !== 'AbortError') {
          console.error('[HeroSection] suggest-symptoms error:', err);
          setDynamicSuggestions([]);
        }
      } finally {
        if (latestQueryRef.current === query) {
          setIsFetching(false);
        }
      }
    };

    fetchSuggestions();

    return () => controller.abort();
  }, [query]);


  const mergedSuggestions = [
    ...STATIC_SUGGESTIONS,
    ...dynamicSuggestions.filter(
      (d) => !STATIC_SUGGESTIONS.map(s => s.toLowerCase()).includes(d.toLowerCase())
    )
  ];

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      onAddCustom();
    }
  };

  return (
    <>
      <h2 className="hero-title">Symptom-to-Disease Predictor</h2>
      <div className="search-card">
        <div className="search-wrapper">
          <label className="search-label">Search Symptoms:</label>
          <div className="input-container">
            <svg
              className="search-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <circle cx="11" cy="11" r="8"></circle>
              <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
            </svg>
            <input
              type="text"
              className="search-input"
              placeholder="e.g. fever"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
            />
            {query.trim().length >= 2 && (
              <button className="add-symptom-btn animate-pop-in" onClick={onAddCustom}>
                + Add
              </button>
            )}
          </div>
        </div>

        <div className="suggestions-section">
          <h3 className="suggestions-title">
            Symptom Suggestions
            {/* Subtle loading indicator while ML fetch is in-flight */}
            {isFetching && (
              <span className="suggestions-loading"> ···</span>
            )}
          </h3>

          <div className="tags-container">
            {mergedSuggestions.map((suggestion, idx) => {
              // Mark dynamic results so they can be styled differently if desired
              const isDynamic = !STATIC_SUGGESTIONS
                .map(s => s.toLowerCase())
                .includes(suggestion.toLowerCase());

              return (
                <button
                  key={`${suggestion}-${idx}`}
                  className={`tag${isDynamic ? ' tag-dynamic' : ''}`}
                  onClick={() => onSelectSuggestion(suggestion)}
                  title={isDynamic ? 'ML suggestion' : undefined}
                >
                  {suggestion}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </>
  );
}