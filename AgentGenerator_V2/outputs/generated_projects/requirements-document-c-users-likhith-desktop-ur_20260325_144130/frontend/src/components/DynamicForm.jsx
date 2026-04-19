import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';

const DynamicForm = () => {
  const { formId } = useParams();
  const [formSchema, setFormSchema] = useState(null);
  const [formData, setFormData] = useState({});
  const [formErrors, setFormErrors] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchFormSchema = async () => {
      try {
        const response = await fetch(`/form/${formId}`);
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();
        setFormSchema(data);
        // Initialize formData with empty strings or default values
        const initialFormData = {};
        data.fields.forEach(field => {
          initialFormData[field.name] = '';
        });
        setFormData(initialFormData);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchFormSchema();
  }, [formId]);

  const validateField = (fieldName, value) => {
    const field = formSchema.fields.find(f => f.name === fieldName);
    if (field && field.required && !value.trim()) {
      return `${field.label} is required.`;
    }
    return '';
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prevData => ({
      ...prevData,
      [name]: value,
    }));

    // Validate field on change
    const errorMessage = validateField(name, value);
    setFormErrors(prevErrors => ({
      ...prevErrors,
      [name]: errorMessage,
    }));
  };

  const validateForm = () => {
    const newErrors = {};
    formSchema.fields.forEach(field => {
      const errorMessage = validateField(field.name, formData[field.name] || '');
      if (errorMessage) {
        newErrors[field.name] = errorMessage;
      }
    });
    setFormErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (validateForm()) {
      console.log('Form is valid. Submitting data:', formData);
      // Placeholder for actual submission to T9's POST /submit endpoint
      try {
        const response = await fetch('/submit', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ form_id: formId, data: formData }),
        });

        if (!response.ok) {
          throw new Error(`Submission failed with status: ${response.status}`);
        }

        const result = await response.json();
        console.log('Submission successful:', result);
        alert('Form submitted successfully!');
        // Optionally reset form or redirect
      } catch (submitError) {
        console.error('Error submitting form:', submitError);
        alert(`Error submitting form: ${submitError.message}`);
      }
    } else {
      console.log('Form has errors. Please correct them.');
    }
  };

  if (loading) {
    return <div>Loading form...</div>;
  }

  if (error) {
    return <div>Error: {error}</div>;
  }

  if (!formSchema) {
    return <div>No form schema found.</div>;
  }

  return (
    <div style={{ padding: '20px', maxWidth: '600px', margin: 'auto', border: '1px solid #ccc', borderRadius: '8px' }}>
      <h2>{formSchema.name || 'Dynamic Form'}</h2>
      <form onSubmit={handleSubmit}>
        {formSchema.fields.map((field) => (
          <div key={field.name} style={{ marginBottom: '15px' }}>
            <label htmlFor={field.name} style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
              {field.label}
              {field.required && <span style={{ color: 'red', marginLeft: '5px' }}>*</span>}
            </label>
            {field.type === 'text' && (
              <input
                type="text"
                id={field.name}
                name={field.name}
                value={formData[field.name] || ''}
                onChange={handleChange}
                style={{ width: '100%', padding: '8px', border: `1px solid ${formErrors[field.name] ? 'red' : '#ccc'}`, borderRadius: '4px' }}
              />
            )}
            {field.type === 'number' && (
              <input
                type="number"
                id={field.name}
                name={field.name}
                value={formData[field.name] || ''}
                onChange={handleChange}
                style={{ width: '100%', padding: '8px', border: `1px solid ${formErrors[field.name] ? 'red' : '#ccc'}`, borderRadius: '4px' }}
              />
            )}
            {formErrors[field.name] && (
              <p style={{ color: 'red', fontSize: '0.8em', marginTop: '5px' }}>{formErrors[field.name]}</p>
            )}
          </div>
        ))}
        <button type="submit" style={{ padding: '10px 20px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px', cursor: 'pointer' }}>
          Submit
        </button>
      </form>
    </div>
  );
};

export default DynamicForm;
