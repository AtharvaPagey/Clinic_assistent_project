import React, { useState } from 'react';

export default function LoginModal({ onClose, onLoginSuccess }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      const response = await fetch('http://localhost:8000/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, role: 'patient' })
      });

      const data = await response.json();

      if (!response.ok) {
        const errorMessage = typeof data.detail === 'object' 
          ? data.detail[0]?.msg 
          : data.detail;
        throw new Error(errorMessage || "Login failed");
      }

      onLoginSuccess(data.token, email);
      onClose();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <button className="close-btn" onClick={onClose}>&times;</button>
        <h2>Log In</h2>
        
        {error && (
          <p className="error-text" style={{ color: '#ff4d4f', textAlign: 'center', marginBottom: '10px' }}>
            {error}
          </p>
        )}

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-group">
            <label>Email</label>
            <input 
              type="email" 
              value={email} 
              onChange={e => setEmail(e.target.value)} 
              required 
            />
          </div>

          <div className="form-group">
            <label>Password</label>
            <input 
              type="password" 
              value={password} 
              onChange={e => setPassword(e.target.value)} 
              required 
            />
          </div>

          <button type="submit" className="btn-predict btn-block">
            Sign In
          </button>
        </form>
      </div>
    </div>
  );
}