"""Portada de vuelo generada al vuelo: atardecer + avión con «origen → destino» sobre la pista.

No requiere archivos de imagen: cada ruta posible (nacional o internacional) produce su propio SVG.
"""
from xml.sax.saxutils import escape

def portada(origen, destino, detalle="", w=1200, h=675):
    hz = h * .76                      # horizonte
    cx = w / 2
    t = escape
    # tamaño de fuente según el largo del texto
    n = len(origen) + len(destino)
    fs = max(30, min(78, int(w * 0.9 / (n * 0.70 + 6))))
    plane = f'''
<g transform="translate({cx} {h*.30}) scale({w/1200})">
  <g fill="#6b5a5c" stroke="#2b1d24" stroke-width="1.5">
    <path d="M-330 -2 L-60 -34 L-60 26 L-330 18Z"/><path d="M330 -2 L60 -34 L60 26 L330 18Z"/>
    <path d="M-230 24 L-60 20 L-60 36 L-215 34Z"/><path d="M230 24 L60 20 L60 36 L215 34Z"/>
    <path d="M-90 150 L-36 138 L-36 160 L-90 164Z"/><path d="M90 150 L36 138 L36 160 L90 164Z"/>
  </g>
  <ellipse cx="-118" cy="22" rx="24" ry="27" fill="#4a3c3e" stroke="#1d1318" stroke-width="2"/><ellipse cx="-118" cy="22" rx="14" ry="17" fill="#150e12"/>
  <ellipse cx="118" cy="22" rx="24" ry="27" fill="#4a3c3e" stroke="#1d1318" stroke-width="2"/><ellipse cx="118" cy="22" rx="14" ry="17" fill="#150e12"/>
  <path d="M-34 -118 Q0 -140 34 -118 L52 70 Q60 150 0 190 Q-60 150 -52 70Z" fill="url(#fus)" stroke="#2b1d24" stroke-width="1.5"/>
  <path d="M-16 -104 Q0 -116 16 -104 L12 -76 Q0 -70 -12 -76Z" fill="#1c1620"/>
  <g stroke="#2b1d24" stroke-width="3" fill="#2b1d24"><rect x="-86" y="38" width="6" height="26"/><rect x="80" y="38" width="6" height="26"/><circle cx="-83" cy="70" r="6"/><circle cx="83" cy="70" r="6"/><rect x="-3" y="30" width="6" height="30"/></g>
</g>'''
    runway = f'''
<path d="M0 {hz} L{w} {hz} L{w} {h} L0 {h}Z" fill="url(#pista)"/>
<path d="M{cx-14} {hz} L{cx+14} {hz} L{cx+w*.30} {h} L{cx-w*.30} {h}Z" fill="#3a2a2a" opacity=".55"/>
<path d="M{cx-4} {hz} L{cx+4} {hz} L{cx+22} {h} L{cx-22} {h}Z" fill="#f4e6d0" opacity=".85" stroke-dasharray="40 28"/>
<path d="M{cx-w*.56} {h} L{cx-18} {hz} L{cx-14} {hz} L{cx-w*.44} {h}Z" fill="#f4e6d0" opacity=".75"/>
<path d="M{cx+w*.56} {h} L{cx+18} {hz} L{cx+14} {hz} L{cx+w*.44} {h}Z" fill="#f4e6d0" opacity=".75"/>
<rect x="0" y="{h*.80}" width="{w}" height="{h*.20}" fill="#120a10" opacity=".55"/>'''
    texto = f'''
<g font-family="Fira Sans, Montserrat, Arial, sans-serif" font-weight="800" fill="#fff8ec" text-anchor="middle" filter="url(#sombra)">
  <text x="{cx}" y="{h*.925}" font-size="{fs}" letter-spacing="2">{t(origen.upper())}  <tspan fill="#ffc46b">→</tspan>  {t(destino.upper())}</text>
</g>'''
    sub = (f'<text x="{cx}" y="{h*.97}" text-anchor="middle" font-family="Fira Sans, Arial, sans-serif" font-weight="500" '
           f'font-size="{max(14, int(fs*.32))}" fill="#ffe2b8" letter-spacing="4">{t(detalle.upper())}</text>') if detalle else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Vuelo de {t(origen)} a {t(destino)}">
<defs>
<linearGradient id="cielo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2d2338"/><stop offset=".38" stop-color="#7a3d45"/><stop offset=".68" stop-color="#e4743a"/><stop offset=".86" stop-color="#ffc067"/><stop offset="1" stop-color="#ffe3a0"/></linearGradient>
<radialGradient id="sol" cx=".5" cy="1" r=".6"><stop offset="0" stop-color="#fff2b8" stop-opacity=".95"/><stop offset=".5" stop-color="#ffb347" stop-opacity=".5"/><stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient>
<linearGradient id="pista" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5a4638"/><stop offset="1" stop-color="#241a1c"/></linearGradient>
<linearGradient id="fus" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#6f5f61"/><stop offset=".5" stop-color="#c9b8b0"/><stop offset="1" stop-color="#6f5f61"/></linearGradient>
<filter id="nube" x="-30%" y="-60%" width="160%" height="220%"><feGaussianBlur stdDeviation="{w*.012}"/></filter>
<filter id="sombra" x="-10%" y="-30%" width="120%" height="160%"><feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity=".7"/></filter>
</defs>
<rect width="{w}" height="{h}" fill="url(#cielo)"/>
<rect width="{w}" height="{h}" fill="url(#sol)" opacity=".9" transform="translate(0 {h*.12})"/>
<g filter="url(#nube)">
 <ellipse cx="{w*.12}" cy="{h*.25}" rx="{w*.20}" ry="{h*.11}" fill="#2a1d2c" opacity=".85"/>
 <ellipse cx="{w*.92}" cy="{h*.22}" rx="{w*.22}" ry="{h*.12}" fill="#2a1d2c" opacity=".85"/>
 <ellipse cx="{w*.25}" cy="{h*.52}" rx="{w*.24}" ry="{h*.08}" fill="#5b2a3a" opacity=".9"/>
 <ellipse cx="{w*.80}" cy="{h*.50}" rx="{w*.24}" ry="{h*.09}" fill="#5b2a3a" opacity=".9"/>
 <ellipse cx="{w*.45}" cy="{h*.64}" rx="{w*.22}" ry="{h*.05}" fill="#c4553a" opacity=".8"/>
 <ellipse cx="{w*.65}" cy="{h*.66}" rx="{w*.20}" ry="{h*.045}" fill="#ff9a4a" opacity=".75"/>
</g>
{plane}
{runway}
{texto}{sub}
</svg>'''

