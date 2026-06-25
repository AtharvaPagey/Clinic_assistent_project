import React, { useState } from 'react';
import Header from './components/Header';
import HeroSection from './components/HeroSection';
import SelectedSymptoms from './components/SelectedSymptoms';
import ReportAnalyzer from './components/ReportAnalyzer';
import LoginModal from './components/LoginModal';
import SignupModal from './components/SignupModal';
import PredictionResults from './components/PredictionResults';
import './index.css';

function App() {
  const [activeTab, setActiveTab] = useState('symptoms');
  const [query, setQuery] = useState('');
  const [selectedSymptoms, setSelectedSymptoms] = useState(['Cough', 'Headache']);
  const [predictions, setPredictions] = useState({});
  const [loading, setLoading] = useState(false);

  const [userEmail, setUserEmail] = useState(null);
  const [showLogin, setShowLogin] = useState(false);
  const [showSignup, setShowSignup] = useState(false);

  const handleSelectSuggestion = (suggestion) => {
    if (!selectedSymptoms.includes(suggestion)) {
      setSelectedSymptoms([...selectedSymptoms, suggestion]);
    }
  };

  const handleAddCustomSymptom = () => {
    const trimmed = query.trim();
    if (trimmed.length >= 2 && !selectedSymptoms.includes(trimmed)) {
      setSelectedSymptoms([...selectedSymptoms, trimmed]);
      setQuery('');
    }
  };

  const handleRemoveSymptom = (symptom) => {
    setSelectedSymptoms(selectedSymptoms.filter(s => s !== symptom));
  };

  const handlePredict = async () => {
    if (selectedSymptoms.length === 0) return;
    
    setLoading(true);
    setPredictions({});
    try {
      const response = await fetch('http://localhost:8000/api/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symptoms: selectedSymptoms })
      });
      const data = await response.json();
      setPredictions(data);
    } catch (error) {
      console.error("Error fetching prediction:", error);
      alert("Failed to connect to backend.");
    } finally {
      setLoading(false);
    }
  };

  const handleLoginSuccess = (token, email) => {
    setUserEmail(email);
    localStorage.setItem('token', token);
    setShowLogin(false);
  };

  const handleSignupSuccess = (email) => {
    setUserEmail(email);
    setShowSignup(false);
    alert("Signup successful!");
  };

  const handleLogout = () => {
    setUserEmail(null);
    localStorage.removeItem('token');
  };

  const diseaseNames = Object.keys(predictions);
  const topMatch = diseaseNames[0];
  const otherPossibilities = diseaseNames.slice(1);

  return (
    <>
      <Header 
        user={userEmail}
        onLoginClick={() => setShowLogin(true)}
        onSignupClick={() => setShowSignup(true)}
        onLogout={handleLogout}
        activeTab={activeTab}
        setActiveTab={setActiveTab}
      />
      <main className="app-container">
        {activeTab === 'symptoms' ? (
          <>
            <HeroSection 
              query={query} 
              setQuery={setQuery} 
              onSelectSuggestion={handleSelectSuggestion}
              onAddCustom={handleAddCustomSymptom} 
            />
            
            <SelectedSymptoms symptoms={selectedSymptoms} onRemove={handleRemoveSymptom} />
            
            <button className="btn-predict" onClick={handlePredict} disabled={loading}>
              {loading ? "Analyzing Pipeline..." : "Predict Disease"}
            </button>

            {diseaseNames.length > 0 && (
              <PredictionResults predictions={predictions} diseaseNames={diseaseNames} />
            )}
          </>
        ) : (
          <ReportAnalyzer />
        )}
      </main>

      {showLogin && (
        <LoginModal 
          onClose={() => setShowLogin(false)} 
          onLoginSuccess={handleLoginSuccess}
        />
      )}
      {showSignup && (
        <SignupModal 
          onClose={() => setShowSignup(false)} 
          onSignupSuccess={handleSignupSuccess}
        />
      )}
    </>
  );
}

export default App;