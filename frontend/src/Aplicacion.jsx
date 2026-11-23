import { BrowserRouter, Routes, Route } from 'react-router-dom'

import App from './App.jsx'
import Inicio from './pages/Inicio.jsx'
import Navbar from './components/Navbar.jsx'

export default function Aplicacion() {
  return (
    <BrowserRouter>
      <Navbar />

      <Routes>
        <Route path="/" element={<Inicio />} />
        <Route path="/plataforma" element={<App />} />
      </Routes>
    </BrowserRouter>
  )
}
