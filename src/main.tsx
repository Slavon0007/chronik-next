import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import './leaflet-global'
import 'leaflet.markercluster'
import './fonts.css'
import './styles.css'
import App from './App'
import { MapPrivacyProvider } from './components/MapPrivacy'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MapPrivacyProvider><App /></MapPrivacyProvider>
  </StrictMode>,
)
