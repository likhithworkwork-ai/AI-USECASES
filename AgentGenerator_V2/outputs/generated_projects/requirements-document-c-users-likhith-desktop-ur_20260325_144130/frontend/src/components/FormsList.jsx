import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';

function FormsList() {
  const [forms, setForms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchForms = async () => {
      try {
        // The proxy configured in package.json (from T10) handles routing to http://localhost:5000
        const response = await fetch('/forms'); 
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();
        setForms(data);
      } catch (e) {
        setError(e);
      } finally {
        setLoading(false);
      }
    };

    fetchForms();
  }, []); // Empty dependency array means this runs once on mount

  if (loading) {
    return <div className="container mt-4">Loading forms...</div>;
  }

  if (error) {
    return <div className="container mt-4 text-danger">Error: {error.message}</div>;
  }

  return (
    <div className="container mt-4">
      <h2>Available Forms</h2>
      {forms.length === 0 ? (
        <p>No forms available.</p>
      ) : (
        <ul className="list-group">
          {forms.map((form) => (
            <li key={form.id} className="list-group-item d-flex justify-content-between align-items-center">
              <Link to={`/form/${form.id}`} className="btn btn-link p-0 text-decoration-none fs-5">
                {form.name}
              </Link>
              <span className="badge bg-primary rounded-pill">ID: {form.id}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default FormsList;
