import { createContext, useContext, useState } from 'react'
import type { ReactNode } from 'react'

const MapPrivacy = createContext({ allowed: false, change: (_allowed: boolean) => {} })
export function MapPrivacyProvider({ children }: { children: ReactNode }) {
  const [allowed, change] = useState(false)
  return <MapPrivacy.Provider value={{ allowed, change }}>{children}</MapPrivacy.Provider>
}
export function MapPrivacyGate({ children, onList, onFilters }: { children: ReactNode; onList?: () => void; onFilters?: () => void }) {
  const { allowed, change } = useContext(MapPrivacy)
  if (allowed) return <>{children}</>
  return <section className="privacy-map-gate" aria-label="Externe Karte">
    <h2>Karte von OpenStreetMap</h2>
    <p>Erst nach deiner Zustimmung werden Kartenbilder von der OpenStreetMap Foundation geladen.
    Dabei erhält der Dienst insbesondere deine IP-Adresse, Browserdaten und die angefragten Kartenausschnitte.
    Die Kartendaten können weltweit über ein CDN ausgeliefert werden.</p>
    <p>Die Auswahl gilt für diese Sitzung und kann unten unter „Karte deaktivieren“ widerrufen werden.
    Die Veranstaltungsliste kannst du ohne externe Karte nutzen.</p>
    <button className="primary-btn" type="button" onClick={() => change(true)}>Externe Karte aktivieren</button>
    {onList && <p><button className="secondary-btn" type="button" onClick={onList}>Liste ohne Karte öffnen</button></p>}
    {onFilters && <p><button className="secondary-btn" type="button" onClick={onFilters}>Filter öffnen</button></p>}
    <p><a href="./datenschutz.html#karte">Datenschutz zur Karte</a></p>
  </section>
}
export function LegalLinks() {
  const { allowed, change } = useContext(MapPrivacy)
  return <nav className="legal-links" aria-label="Rechtliche Informationen">
    {import.meta.env.VITE_PUBLIC_PREVIEW && <span className="public-preview-notice">Öffentliche Testversion · Rechtliche Angaben noch unvollständig</span>}
    <a href="./impressum.html">Impressum</a>
    <a href="./datenschutz.html">Datenschutz</a>
    <a href="./hinweise.html">Quellen & Hinweise</a>
    {allowed && <button type="button" onClick={() => change(false)}>Karte deaktivieren</button>}
  </nav>
}
