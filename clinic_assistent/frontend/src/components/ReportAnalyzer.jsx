import React, { useState } from 'react';
import PredictionResults from './PredictionResults';

export default function ReportAnalyzer() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [analysis, setAnalysis] = useState(null);

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleAnalyze = async () => {
    if (!file) return;

    setLoading(true);
    setAnalysis(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch('http://localhost:8000/api/analyze-report', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) throw new Error('Failed to analyze report');

      const data = await response.json();
      setAnalysis(data);
    } catch (error) {
      console.error('Analysis error:', error);
      alert('Error analyzing report. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="analyzer-container">
      <div className="upload-section card">
        <h2 className="section-title">Upload Lab Report</h2>
        <p className="section-subtitle">Support for PDF, JPG, and PNG medical reports</p>
        
        <div className={`drop-zone ${file ? 'has-file' : ''}`}>
          <input 
            type="file" 
            id="file-upload" 
            accept=".pdf,.jpg,.jpeg,.png" 
            onChange={handleFileChange}
            className="file-input"
          />
          <label htmlFor="file-upload" className="file-label">
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            <span>{file ? file.name : 'Click or Drag Report Here'}</span>
          </label>
        </div>

        <button 
          className="btn-analyze" 
          onClick={handleAnalyze} 
          disabled={!file || loading}
        >
          {loading ? 'Scanning Report...' : 'Analyze My Report'}
        </button>

        {analysis?.diseases && Object.keys(analysis.diseases).length > 0 && (
          <div className="report-predictions-section card report-predictions-inline">
            <h3 className="card-title">Predicted Diseases</h3>
            <PredictionResults
              predictions={analysis.diseases}
              diseaseNames={Object.keys(analysis.diseases)}
            />
          </div>
        )}
      </div>

      {analysis && (
        <div className="analysis-results animate-in">
          <div className="result-card summary-card">
            <h3 className="card-title">Executive Summary</h3>
            <p className="summary-text">{analysis.summary}</p>
          </div>

          <div className="biomarkers-grid">
            {(analysis.biomarkers || []).map((marker, index) => (
              <div key={index} className={`marker-card ${marker.status.toLowerCase()}`}>
                <div className="marker-header">
                  <span className="marker-name">{marker.name}</span>
                  <span className={`marker-status status-${marker.status.toLowerCase()}`}>
                    {marker.status}
                  </span>
                </div>
                <div className="marker-value">{marker.value}</div>
                <div className="marker-range">Reference: {marker.range}</div>
              </div>
            ))}
          </div>

          <div className="recommendations-section card">
            <h3 className="card-title">Health Recommendations</h3>
            <ul className="rec-list">
              {(analysis.recommendations || []).map((rec, index) => (
                <li key={index} className="rec-item">
                  <span className="rec-icon">✦</span>
                  {rec}
                </li>
              ))}
            </ul>
            <div className="disclaimer">
              Disclaimer: This AI analysis is for informational purposes only and does not substitute professional medical advice.
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
