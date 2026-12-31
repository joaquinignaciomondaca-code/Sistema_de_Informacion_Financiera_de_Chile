#!/usr/bin/env python3
"""Actualiza index.html: reemplaza 3 guías por 1 guía unificada."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs" / "index.html"

html = INDEX.read_text(encoding='utf-8')

# 1. Reemplazar las tarjetas de 3 guías en el hero por 1 tarjeta a la guía unificada
OLD_GUIDE_CARDS_START = '<!-- Guías por audiencia -->'
OLD_GUIDE_CARDS_END = '</style>\n            </section>'
# Buscar el bloque completo
start = html.find('<!-- Guías por audiencia -->')
if start != -1:
    end = html.find('</section>', start)
    if end != -1:
        end += len('</section>')
        NEW_CARD = '''<!-- Guía única -->
            <section class="info-block info-guida-unica" aria-labelledby="guida-unica-title">
              <div class="info-block-heading">
                <div>
                  <h2 id="guida-unica-title">Guía de uso</h2>
                  <p class="info-block-subtitle">Todo lo que necesitas para empezar: indicadores, bancos, AFP, seguros, SQL, descargas y API.</p>
                </div>
              </div>
              <div class="guides-cards" style="display: grid; grid-template-columns: 1fr; max-width: 480px; margin-top: 16px;">
                <a href="guias/guia.html" class="guide-card" style="background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 24px; text-decoration: none; color: var(--fg); display: block; transition: transform 0.2s, box-shadow 0.2s;">
                  <div style="font-size: 2.5rem; margin-bottom: 12px;">📖</div>
                  <strong style="font-size: 1.25rem; color: var(--fg);">Guía completa de uso</strong>
                  <p style="color: var(--fg-muted); margin: 8px 0 0; line-height: 1.6;">UF, TPM, solvencia bancaria, rentabilidad AFP, carteras de seguros, editor SQL, descargas Parquet, API JSON.</p>
                  <span style="display: inline-block; margin-top: 16px; color: var(--accent); font-weight: 600;">Leer guía →</span>
                </a>
              </div>
              <style>
                @media (prefers-color-scheme: dark) { .guide-card:hover { box-shadow: 0 8px 24px rgba(0,0,0,0.3); } }
                .guide-card:hover { transform: translateY(-4px); box-shadow: 0 8px 24px rgba(0,0,0,0.08); border-color: var(--accent); }
              </style>
            </section>'''
        html = html[:start] + NEW_CARD + html[end:]
        print("✅ Tarjeta de guía unificada inyectada en hero")

# 2. Reemplazar enlaces en pestaña Guía
OLD_GUIA_LINKS_START = '<div class="guia-audience-links"'
if OLD_GUIA_LINKS_START in html:
    start = html.find(OLD_GUIA_LINKS_START)
    end = html.find('</div>\n', start)
    if end != -1:
        end += len('</div>\n')
        NEW_LINKS = '''            <!-- Enlace a guía única -->
            <div class="guia-audience-links" style="margin: 24px 0; padding: 20px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; text-align: center;">
              <h3 style="margin: 0 0 12px; color: var(--fg);">📖 Guía completa de uso</h3>
              <p style="color: var(--fg-muted); margin-bottom: 16px;">Indicadores, bancos, AFP, seguros, SQL, descargas, API — todo en una página.</p>
              <a href="guias/guia.html" style="display: inline-block; padding: 12px 24px; background: var(--accent); color: white; border-radius: 8px; font-weight: 600; text-decoration: none; transition: background 0.2s;">Leer guía →</a>
            </div>'''
        html = html[:start] + NEW_LINKS + html[end:]
        print("✅ Enlace a guía unificada actualizado en pestaña Guía")

# 3. Actualizar el hero actions (botón "Para analizar" que apunta a tutorial Python)
# Buscar: <p class="info-hero-paths"><span class="info-hero-paths-label">Para analizar</span>
hero_paths = html.find('<span class="info-hero-paths-label">Para analizar</span>')
if hero_paths != -1:
    # Encontrar el </p> que cierra ese párrafo
    end_p = html.find('</p>', hero_paths)
    if end_p != -1:
        NEW_HERO_PATHS = '''<p class="info-hero-paths"><span class="info-hero-paths-label">Para analizar</span>
                  <a href="guias/guia.html">Guía completa de uso <span aria-hidden="true">↗</span></a><i aria-hidden="true"></i>
                  <button type="button" class="info-hero-link" data-portada="mapa">Entender relaciones entre tablas</button>
                </p>'''
        html = html[:hero_paths] + NEW_HERO_PATHS + html[end_p+4:]
        print("✅ Hero 'Para analizar' actualizado a guía unificada")

INDEX.write_text(html, encoding='utf-8')
print("✅ index.html actualizado")