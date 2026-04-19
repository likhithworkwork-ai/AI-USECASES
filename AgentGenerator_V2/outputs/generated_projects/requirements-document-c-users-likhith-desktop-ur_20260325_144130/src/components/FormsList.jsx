import React, { useEffect, useState } from 'react';

function FormsList() {
  const [forms, setForms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchForms = async () => {
      try {
        // The proxy in package.json will redirect /forms to http://localhost:5000/forms
        const response = await fetch('/forms');
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();
        setForms(data);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    };

    fetchForms();
  }, []);

  if (loading) {
    return <div>Loading forms...</div>;
  }

  if (error) {
    return <div>Error: {error}. Make sure the Flask backend is running on http://localhost:5000.</div>;
  }

  return (
    <div>
      <h1>Available Forms</h1>
      {forms.length === 0 ? (
        <p>No forms found. Upload an Excel file to create one!</p>
      ) : (
        <ul>
          {forms.map(form => (
            <li key={form.id}>
              <a href={`/form/${form.id}`}>{form.name} (ID: {form.id})</a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default FormsList;
