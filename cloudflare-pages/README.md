# Chronik Cloudflare Pages mirror

Public address: https://chronik-mittelalter.pages.dev/

The Pages worker serves the current https://slavon0007.github.io/chronik/ deployment. Daily event updates and future app deployments therefore reach both addresses. GitHub Pages must remain enabled; this is a mirror, not an independent hosting migration.

## Deployment

1. Build the app normally and prepare the complete contents of `dist/` as the upload directory.
2. Copy `_worker.js` from this directory into the upload directory root. Upload the complete directory or a ZIP with its contents at the archive root using Pages Direct Upload.
3. In both Production and Preview settings, add a service binding named `ORGANIZER` targeting the existing `chronik-organizer` Worker with its default entrypoint. Redeploy after changing bindings.
4. Check the preview before publishing production: app and data load; `/api/events` and `/api/artisans` return JSON; empty POST bodies to `/api/submissions` and `/api/artisans` with the preview Origin return validation errors, not server errors.

API requests use the service binding and the existing backend/database. Browser JavaScript is rewritten to use the current site's `/api` endpoints. Original client IPs are forwarded for the backend rate limit. Writes from another Origin are rejected.

The mirror substitutes its own Cloudflare Web Analytics token. It also disables browser automatic translation, which was observed to break React tab switching. German app text is preserved.

The existing GitHub Pages deployment, scraper schedules, organizer Worker and D1 data do not need changes. No credentials are stored in this directory; the analytics token is public.
