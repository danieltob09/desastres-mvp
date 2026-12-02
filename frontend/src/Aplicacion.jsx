import { BrowserRouter, Routes, Route } from 'react-router-dom'

import App from './App.jsx'
import Inicio from './pages/Inicio.jsx'
import Login from './pages/Login.jsx'
import Administracion from './pages/Administracion.jsx'
import Navbar from './components/Navbar.jsx'
import RutaProtegida from './components/RutaProtegida.jsx'
import AuthProvider from './context/AuthProvider.jsx'

export default function Aplicacion() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Navbar />

        <Routes>
          <Route path="/" element={<Inicio />} />

          <Route path="/plataforma" element={<App />} />

          <Route path="/login" element={<Login />} />

          <Route
            path="/administracion"
            element={
              <RutaProtegida>
                <Administracion />
              </RutaProtegida>
            }
          />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
