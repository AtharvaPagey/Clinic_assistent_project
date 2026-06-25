import React from 'react';

export default function SelectedSymptoms({ symptoms, onRemove }) {
  // If no symptoms are selected, don't render the section at all
  if (!symptoms || symptoms.length === 0) return null;

  return (
    <div className="selected-section animate-in">
      <h3 className="selected-title">Selected Symptoms</h3>
      <div className="selected-tags-container">
        {symptoms.map((symptom, idx) => (
          <div key={idx} className="selected-tag">
            <span className="symptom-text">{symptom}</span>
            <span 
              className="remove-btn" 
              onClick={() => onRemove(symptom)}
              title={`Remove ${symptom}`}
            >
              ×
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}