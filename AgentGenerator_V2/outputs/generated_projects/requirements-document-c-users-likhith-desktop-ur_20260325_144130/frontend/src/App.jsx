import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import FormsList from './components/FormsList';
import DynamicForm from './components/DynamicForm'; // Import the new component

function App() {
  return (
    <Router>
      <div style={{ fontFamily: 'Arial, sans-serif', padding: '20px' }}>
        <nav style={{ marginBottom: '20px', borderBottom: '1px solid #eee', paddingBottom: '10px' }}>
          <Link to="/" style={{ textDecoration: 'none', color: '#007bff', fontWeight: 'bold' }}>Home (Forms List)</Link>
        </nav>
        <Routes>
          <Route path="/" element={<FormsList />} />
          <Route path="/form/:formId" element={<DynamicForm />} /> {/* New route for dynamic forms */}
        </Routes>
      </div>
    </Router>
  );
}

export default App;
