#!/usr/bin/env python3
"""Inyecta enlaces a las guías de audiencia en index.html."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs" / "index.html"

html = INDEX.read_text(encoding='utf-8')

# 1. Tarjetas de guías después del hero (buscar el cierre de info-hero-premium)
GUIDE_CARDS = '''
            <!-- Guías por audiencia -->
            <section class="info-block info-guides-audience" aria-labelledby="guides-audience-title">
              <div class="info-block-heading">
                <div>
                  <h2 id="guides-audience-title">Guías según tu perfil</h2>
                  <p class="info-block-subtitle">Elige la guía diseñada para tu caso de uso: analista, periodista o ciudadano.</p>
                </div>
              </div>
              <div class="guides-cards">
                <article class="guide-card" data-audience="analista">
                  <div class="guide-icon">📊</div>
                  <h3>Analista Financiero</h3>
                  <p>ROE bancario, solvencia, carteras de seguros, consultas SQL avanzadas, exportación a Parquet/CSV.</p>
                  <a href="guias/analista.html" class="guide-link">Leer guía →</a>
                </article>
                <article class="guide-card" data-audience="periodista">
                  <div class="guide-icon">📰</div>
                  <h3>Periodista / Comunicador</h3>
                  <p>Datos listos para gráficos (UF, TPM, IPC), fact-checking rápido, top 5 bancos, carteras AFP.</p>
                  <a href="guias/periodista.html" class="guide-link">Leer guía →</a>
                </article>
                <article class="guide-card" data-audience="ciudadano">
                  <div class="guide-icon">🏠</div>
                  <h3>Ciudadano / Usuario</h3>
                  <p>Decisiones personales: UF hoy, elegir fondo AFP, solvencia de tu banco, simuladores de crédito.</p>
                  <a href="guias/ciudadano.html" class="guide-link">Leer guía →</a>
                </article>
              </div>
              <style>
                .guides-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; margin-top: 16px; }
                .guide-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 24px; transition: transform 0.2s, box-shadow 0.2s; }
                .guide-card:hover { transform: translateY(-4px); box-shadow: 0 8px 24px rgba(0,0,0,0.08); border-color: var(--accent); }
                .guide-icon { font-size: 2.5rem; margin-bottom: 12px; display: block; }
                .guide-card h3 { margin: 0 0 8px; font-size: 1.25rem; color: var(--fg); }
                .guide-card p { color: var(--fg-muted); font-size: 0.95rem; margin-bottom: 16px; line-height: 1.6; }
                .guide-link { display: inline-block; color: var(--accent); font-weight: 600; text-decoration: none; font-size: 0.9rem; }
                .guide-link:hover { text-decoration: underline; }
                @media (prefers-color-scheme: dark) { .guide-card:hover { box-shadow: 0 8px 24px rgba(0,0,0,0.3); } }
              </style>
            </section>
'''

# Insertar después de </section> del info-hero-premium (el primer cierre de section después del hero)
hero_end = html.find('</section>\n\n            <section class="info-block analisis-destacado"')
if hero_end == -1:
    # Buscar alternativo
    hero_end = html.find('</section>\n\n            <section class="info-block analisis-destacado"')
if hero_end == -1:
    # Buscar el primer </section> después de info-hero-premium
    idx = html.find('class="info-hero-premium"')
    if idx != -1:
        hero_end = html.find('</section>', idx)
        if hero_end != -1:
            hero_end += len('</section>')

if hero_end != -1:
    html = html[:hero_end] + GUIDE_CARDS + html[hero_end:]
    print("✅ Tarjetas de guías inyectadas después del hero")
else:
    print("⚠️ No se encontró ubicación para inyectar tarjetas de guías")

# 2. Agregar enlaces a guías en la pestaña Guía (buscar "Cómo usar los datos")
GUIDE_LINKS_IN_GUIA = '''
            <!-- Enlaces a guías por audiencia -->
            <div class="guia-audience-links" style="margin: 24px 0; padding: 20px; background: var(--card); border: 1px solid var(--border); border-radius: 12px;">
              <h3 style="margin: 0 0 16px; color: var(--fg);">📚 Guías especializadas por audiencia</h3>
              <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px;">
                <a href="guias/analista.html" style="padding: 16px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; text-decoration: none; color: var(--fg); transition: border-color 0.2s;" onmouseover="this.style.borderColor='var(--accent)'" onmouseout="this.style.borderColor='var(--border)'">
                  <strong style="color: var(--accent);">📊 Analista Financiero</strong><br>
                  <span style="color: var(--fg-muted); font-size: 0.9rem;">ROE, solvencia, SQL, exportación</span>
                </a>
                <a href="guias/periodista.html" style="padding: 16px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; text-decoration: none; color: var(--fg); transition: border-color 0.2s;" onmouseover="this.style.borderColor='var(--accent)'" onmouseout="this.style.borderColor='var(--border)'">
                  <strong style="color: var(--accent);">📰 Periodista</strong><br>
                  <span style="color: var(--fg-muted); font-size: 0.9rem;">Gráficos listos, fact-checking, top bancos</span>
                </a>
                <a href="guias/ciudadano.html" style="padding: 16px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; text-decoration: none; color: var(--fg); transition: border-color 0.2s;" onmouseover="this.style.borderColor='var(--accent)'" onmouseout="this.style.borderColor='var(--border)'">
                  <strong style="color: var(--accent);">🏠 Ciudadano</strong><br>
                  <span style="color: var(--fg-muted); font-size: 0.9rem;">UF, AFP, banco, simuladores</span>
                </a>
              </div>
            </div>
'''

# Buscar donde insertar en la pestaña Guía - después de "Cómo usar los datos"
guia_insert = html.find('<section class="info-block info-uso" id="guia-como-usar">')
if guia_insert != -1:
    # Insertar antes de esta sección
    html = html[:guia_insert] + GUIDE_LINKS_IN_GUIA + '\n' + html[guia_insert:]
    print("✅ Enlaces a guías inyectados en pestaña Guía")
else:
    print("⚠️ No se encontró ubicación en pestaña Guía")

INDEX.write_text(html, encoding='utf-8')
print("✅ index.html actualizado")