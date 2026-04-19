import React from 'react';
import { Routes, Route, Link } from 'react-router-dom';
import Home from './components/Home';
import FormsList from './components/FormsList';

function App() {
  return (
    <div className="App">
      <nav>
        <ul>
          <li>
            <Link to="/">Home</Link>
          </li>
          <li>
            <Link to="/forms">View Forms</Link>
          </li>
        </ul>
      </nav>

      <hr />

      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/forms" element={<FormsList />} />
        {/* Placeholder for form display page - actual implementation not part of T10 */}
        <Route path="/form/:id" element={<div>Form Display Page for ID: {':id'} (To be implemented)</div>} />
      </Routes>
    </div>
  );
}

export default App;
