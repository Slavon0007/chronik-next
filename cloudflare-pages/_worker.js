// Cloudflare Pages mirror of the automatically deployed GitHub Pages site.
// Deploy with the complete static build; see README.md for bindings and upload steps.
const SITE = 'https://slavon0007.github.io'
const SITE_PATH = '/chronik'
const API = 'https://chronik-organizer.slavkaklimov.workers.dev'
const ANALYTICS_TOKEN = '7a406e6b23274706bd604cc5b321b173'
const API_PATHS = new Set(['/api/events', '/api/artisans', '/api/submissions'])

export default {
  async fetch(request, env) {
    const url = new URL(request.url)
    try {
      if (API_PATHS.has(url.pathname)) {
        // Only this site's forms can send writes through the mirror.
        if (request.method !== 'GET' && request.headers.get('Origin') !== url.origin) {
          return new Response('Forbidden', { status: 403 })
        }
        if (!['GET', 'POST', 'OPTIONS'].includes(request.method)) {
          return new Response('Method not allowed', { status: 405 })
        }
        const headers = new Headers({ Origin: SITE })
        const clientIp = request.headers.get('CF-Connecting-IP')
        if (clientIp) headers.set('CF-Connecting-IP', clientIp)
        const contentType = request.headers.get('Content-Type')
        if (contentType) headers.set('Content-Type', contentType)
        const upstream = new URL(url.pathname.slice(4) + url.search, API)
        const response = await env.ORGANIZER.fetch(new Request(upstream, {
          method: request.method,
          headers,
          body: request.method === 'POST' ? request.body : undefined,
          redirect: 'manual',
        }))
        const result = new Response(response.body, response)
        result.headers.delete('Access-Control-Allow-Origin')
        result.headers.set('Cache-Control', 'no-store')
        return result
      }

      if (!['GET', 'HEAD'].includes(request.method)) {
        return new Response('Method not allowed', { status: 405 })
      }
      const upstream = new URL(SITE)
      upstream.pathname = SITE_PATH + url.pathname
      upstream.search = url.search
      const response = await fetch(upstream, {
        method: request.method,
        headers: { Accept: request.headers.get('Accept') || '*/*' },
        redirect: 'manual',
      })
      const headers = new Headers(response.headers)
      headers.set('Cache-Control', 'no-store')
      const location = headers.get('Location')
      if (location) {
        const redirect = new URL(location, upstream)
        if (redirect.origin === SITE && redirect.pathname.startsWith(SITE_PATH + '/')) {
          headers.set('Location', url.origin + redirect.pathname.slice(SITE_PATH.length) + redirect.search + redirect.hash)
        }
      }
      const type = headers.get('Content-Type') || ''
      const rewrite = request.method !== 'HEAD' && response.status === 200 &&
        (type.includes('text/html') || type.includes('javascript'))
      if (!rewrite) return new Response(response.body, { status: response.status, headers })

      let body = await response.text()
      if (type.includes('javascript')) body = body.replaceAll(API, url.origin + '/api')
      if (type.includes('text/html')) {
        // Browser translation replaces React text nodes and breaks tab switching.
        body = body.replace('<html lang="de">', '<html lang="de" translate="no" class="notranslate">')
        body = body.replace('</head>', '<meta name="google" content="notranslate"></head>')
        body = body.replaceAll('23cc9ca093644ba2b6d63685ed1a45ff', ANALYTICS_TOKEN)
      }
      headers.delete('Content-Length')
      headers.delete('Content-Encoding')
      headers.delete('ETag')
      return new Response(body, { status: response.status, headers })
    } catch {
      return new Response('Chronik ist vorübergehend nicht erreichbar. Bitte versuche es erneut.', {
        status: 502,
        headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' },
      })
    }
  },
}
