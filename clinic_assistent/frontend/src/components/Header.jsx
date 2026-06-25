import React from 'react';

export default function Header({ user, onLoginClick, onSignupClick, onLogout, activeTab, setActiveTab }) {
  return (
    <header className="header">
      <div className="logo-container" onClick={() => setActiveTab('symptoms')} style={{ cursor: 'pointer' }}>
        <svg 
          width="28" 
          height="28" 
          viewBox="0 0 24 24" 
          fill="none" 
          stroke="var(--primary-blue)" 
          strokeWidth="2.5" 
          strokeLinecap="round" 
          strokeLinejoin="round"
        >
          <path d="M12 2v20M2 12h20" />
        </svg>
        <h1 className="logo-title">DIAGNOSE_AI</h1>
      </div>

      <nav className="header-nav">
        <button 
          className={`nav-link ${activeTab === 'symptoms' ? 'active' : ''}`}
          onClick={() => setActiveTab('symptoms')}
        >
          Symptom Checker
        </button>
        <button 
          className={`nav-link ${activeTab === 'reports' ? 'active' : ''}`}
          onClick={() => setActiveTab('reports')}
        >
          Report Analyzer
        </button>
      </nav>

      <div className="header-actions" style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        {user ? (
          <>
            <span style={{ fontWeight: 600, color: 'var(--text-dark)' }}>Hi, {user.split('@')[0]}</span>
            <button className="btn-login" onClick={onLogout}>Logout</button>
          </>
        ) : (
          <>
            <button className="btn-login" onClick={onLoginClick}>Log In</button>
            <button className="btn-signup" onClick={onSignupClick}>Sign Up</button>
          </>
        )}
      </div>
    </header>
  );
}
