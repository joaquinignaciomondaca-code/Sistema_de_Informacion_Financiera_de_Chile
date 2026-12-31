#!/usr/bin/env python3
"""Convierte las guías .md a HTML e inyecta navegación."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDES_DIR = ROOT / "docs" / "guias"
OUTPUT_DIR = ROOT / "docs" / "guias"  # mismo directorio para Pages

NAV_HTML = """
<nav class="guides-nav" aria-label="Navegación de guías">
  <a href="/Sistema_de_Informacion_Financiera_de_Chile/guias/analista.html" class="guides-nav-link">📊 Analista</a>
  <a href="/Sistema_de_Informacion_Financiera_de_Chile/guias/periodista.html" class="guides-nav-link">📰 Periodista</a>
  <a href="/Sistema_de_Informacion_Financiera_de_Chile/guias/ciudadano.html" class="guides-nav-link">🏠 Ciudadano</a>
  <a href="/Sistema_de_Informacion_Financiera_de_Chile/" class="guides-nav-link guides-nav-home">← Inicio</a>
</nav>
"""

def md_to_html(md: str) -> str:
    """Conversión básica Markdown → HTML."""
    html = md
    
    # Headers
    html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
    
    # Bold
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    
    # Italic
    html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)
    
    # Code blocks
    def code_block(m):
        lang = m.group(1) or ''
        code = m.group(2)
        return f'<pre><code class="language-{lang}">{code}</code></pre>'
    html = re.sub(r'```(\w+)?\n(.+?)\n```', code_block, html, flags=re.DOTALL)
    
    # Inline code
    html = re.sub(r'`(.+?)`', r'<code>\1</code>', html)
    
    # Links
    html = re.sub(r'\[(.+?)\]\((.+?)\)', r'<a href="\2">\1</a>', html)
    
    # Tables (basic)
    def table_to_html(m):
        lines = m.group(0).strip().split('\n')
        if len(lines) < 2:
            return m.group(0)
        headers = [h.strip() for h in lines[0].split('|') if h.strip()]
        separator = lines[1]
        rows = []
        for line in lines[2:]:
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if cells:
                rows.append(cells)
        
        th = ''.join(f'<th>{h}</th>' for h in headers)
        trs = ''.join(''.join(f'<td>{c}</td>' for c in row) for row in rows)
        return f'<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'
    
    # Match markdown tables
    html = re.sub(r'(\|.+\|\n\|[-:| ]+\|\n(?:\|.+\|\n?)+)', table_to_html, html)
    
    # Blockquotes
    html = re.sub(r'^> (.+)$', r'<blockquote>\1</blockquote>', html, flags=re.MULTILINE)
    
    # Horizontal rule
    html = re.sub(r'^---$', '<hr>', html, flags=re.MULTILINE)
    
    # Paragraphs (simple)
    lines = html.split('\n')
    out = []
    in_p = False
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('<') and not in_p:
            out.append(f'<p>{stripped}')
            in_p = True
        elif not stripped and in_p:
            out[-1] += '</p>'
            in_p = False
        elif stripped and not stripped.startswith('<'):
            out[-1] += f'<br>{stripped}'
        else:
            if in_p:
                out[-1] += '</p>'
                in_p = False
            out.append(line)
    if in_p:
        out[-1] += '</p>'
    html = '\n'.join(out)
    
    # Cleanup
    html = re.sub(r'<p></p>', '', html)
    html = re.sub(r'<p>\s*<', '<', html)
    html = re.sub(r'>\s*</p>', '>', html)
    
    return html

def wrap_page(title: str, body: str, current: str) -> str:
    """Envuelve el HTML en una página completa con estilos y nav."""
    nav_links = {
        'analista': '📊 Analista',
        'periodista': '📰 Periodista',
        'ciudadano': '🏠 Ciudadano',
    }
    nav = '<nav class="guides-nav" aria-label="Navegación de guías">\n'
    for key, label in nav_links.items():
        cls = 'guides-nav-link' + (' guides-nav-active' if key == current else '')
        nav += f'  <a href="/Sistema_de_Informacion_Financiera_de_Chile/guias/{key}.html" class="{cls}">{label}</a>\n'
    nav += '  <a href="/Sistema_de_Informacion_Financiera_de_Chile/" class="guides-nav-link guides-nav-home">← Inicio SIF</a>\n'
    nav += '</nav>'
    
    return f'''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} · SIF Chile</title>
  <link rel="canonical" href="https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/guias/{current}.html">
  <meta name="description" content="{title} - Guía para usar datos financieros oficiales de Chile">
  <meta property="og:title" content="{title} · SIF Chile">
  <meta property="og:description" content="Guía para usar datos financieros oficiales de Chile">
  <meta property="og:type" content="article">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap"></noscript>
  <style>
    :root {{
      --fg: #1a1a2e;
      --fg-muted: #4a4a6a;
      --bg: #fafafa;
      --card: #ffffff;
      --border: #e0e0e0;
      --accent: #00a6a6;
      --accent-hover: #008a8a;
      --code-bg: #f0f0f0;
      --table-header: #f5f5f5;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --fg: #e8e8f0;
        --fg-muted: #a0a0b0;
        --bg: #12121a;
        --card: #1a1a24;
        --border: #2a2a3a;
        --accent: #00d4d4;
        --accent-hover: #00e8e8;
        --code-bg: #2a2a3a;
        --table-header: #1e1e28;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{ 
      font-family: 'Schibsted Grotesk', system-ui, sans-serif; 
      background: var(--bg); 
      color: var(--fg); 
      line-height: 1.7; 
      margin: 0; 
      padding: 0;
      max-width: 900px;
      margin: 0 auto;
    }}
    .guides-nav {{
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      padding: 24px 16px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 24px;
    }}
    .guides-nav-link {{
      color: var(--fg-muted);
      text-decoration: none;
      padding: 8px 16px;
      border-radius: 8px;
      background: var(--card);
      border: 1px solid var(--border);
      font-size: 14px;
      font-weight: 500;
      transition: all 0.2s;
    }}
    .guides-nav-link:hover {{
      color: var(--accent);
      border-color: var(--accent);
      background: var(--bg);
    }}
    .guides-nav-link.guides-nav-active {{
      color: white;
      background: var(--accent);
      border-color: var(--accent);
    }}
    .guides-nav-home {{
      margin-left: auto;
      font-size: 13px;
    }}
    h1 {{ font-size: 2.2rem; margin-bottom: 0.5rem; color: var(--fg); }}
    h2 {{ font-size: 1.5rem; margin-top: 2.5rem; margin-bottom: 1rem; color: var(--fg); border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; }}
    h3 {{ font-size: 1.2rem; margin-top: 2rem; margin-bottom: 0.75rem; color: var(--fg); }}
    p {{ margin-bottom: 1rem; }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    code {{ 
      font-family: 'JetBrains Mono', monospace; 
      background: var(--code-bg); 
      padding: 0.15em 0.4em; 
      border-radius: 4px; 
      font-size: 0.9em; 
    }}
    pre {{ 
      background: var(--code-bg); 
      padding: 16px; 
      border-radius: 8px; 
      overflow-x: auto; 
      margin: 16px 0;
      border: 1px solid var(--border);
    }}
    pre code {{ 
      background: none; 
      padding: 0; 
      font-size: 0.85rem; 
      line-height: 1.6;
    }}
    table {{ 
      width: 100%; 
      border-collapse: collapse; 
      margin: 16px 0; 
      font-size: 0.9rem;
    }}
    th, td {{ 
      padding: 10px 12px; 
      border: 1px solid var(--border); 
      text-align: left; 
    }}
    th {{ 
      background: var(--table-header); 
      font-weight: 600; 
    }}
    tr:nth-child(even) td {{ 
      background: var(--card); 
    }}
    blockquote {{ 
      border-left: 4px solid var(--accent); 
      padding-left: 16px; 
      margin: 16px 0; 
      color: var(--fg-muted); 
      font-style: italic;
    }}
    hr {{ 
      border: none; 
      border-top: 1px solid var(--border); 
      margin: 32px 0; 
    }}
    strong {{ color: var(--fg); }}
    em {{ color: var(--fg-muted); }}
    ul, ol {{ padding-left: 24px; }}
    li {{ margin-bottom: 6px; }}
    .page-footer {{
      margin-top: 48px;
      padding-top: 24px;
      border-top: 1px solid var(--border);
      color: var(--fg-muted);
      font-size: 0.9rem;
      text-align: center;
    }}
    .page-footer a {{ color: var(--fg-muted); }}
    .page-footer a:hover {{ color: var(--accent); }}
    @media (max-width: 640px) {{
      body {{ padding: 0 12px; }}
      .guides-nav {{ gap: 8px; }}
      .guides-nav-link {{ padding: 6px 12px; font-size: 13px; }}
      h1 {{ font-size: 1.8rem; }}
      h2 {{ font-size: 1.3rem; }}
    }}
  </style>
</head>
<body>
  {nav}
  <main>
    {body}
  </main>
  <footer class="page-footer">
    Datos: CMF · Banco Central · SPensiones | Código: MIT | 
    <a href="https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/issues">Reportar error</a> | 
    <a href="https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/">SIF Chile</a>
  </footer>
</body>
</html>'''

def main():
    guides = {
        'analista': 'Guía para Analistas Financieros',
        'periodista': 'Guía para Periodistas y Comunicadores',
        'ciudadano': 'Guía para Ciudadanos y Usuarios Generales',
    }
    
    for slug, title in guides.items():
        md_path = GUIDES_DIR / f"{slug}.md"
        if not md_path.exists():
            print(f"⚠️  No encontrado: {md_path}")
            continue
        
        md_content = md_path.read_text(encoding='utf-8')
        html_body = md_to_html(md_content)
        full_html = wrap_page(title, html_body, slug)
        
        out_path = OUTPUT_DIR / f"{slug}.html"
        out_path.write_text(full_html, encoding='utf-8')
        print(f"✅ Generado: {out_path.relative_to(ROOT)}")

if __name__ == "__main__":
    main()