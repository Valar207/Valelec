"""Tests automatiques de Valélec (design system « Sobre » + parcours iPhone et ordinateur).

Lancer (local) :
  LD_LIBRARY_PATH=/volume1/Claude/_outils/lib/x/usr/lib/x86_64-linux-gnu /volume1/Claude/_outils/venv/bin/python tests/test_site.py
Sur le site en ligne : ajouter URL=https://formationeeb.pages.dev/
"""
import os, re, sys, pathlib
from playwright.sync_api import sync_playwright

ICI = pathlib.Path(__file__).resolve().parent.parent
HTML = (ICI / 'site' / 'index.html').read_text(encoding='utf-8')
URL = os.environ.get('URL') or (ICI / 'site' / 'index.html').as_uri()
PAGES = ['accueil', 'bases', 'schemas', 'examen', 'qcm', 'depannage', 'bac-a-sable', 'tableaux', 'pv', 'irve']
ok = ko = 0

def test(nom, cond, detail=''):
    global ok, ko
    if cond: ok += 1; print('  ok  ', nom)
    else: ko += 1; print('  ÉCHEC', nom, detail)

def bloc(id_):
    m = re.search(r'<style id="%s">(.*?)</style>' % id_, HTML, re.S); return m.group(1) if m else ''

print('Design system (statique)')
sobre = bloc('ds-sobre')
test('la couche ds-sobre existe et vient après ds-tension', sobre and HTML.index('id="ds-sobre"') > HTML.index('id="ds-tension"'))
test('aucun dégradé dans ds-sobre', 'gradient' not in sobre)
for j in ['--paper', '--ink', '--muted', '--accent', '--volt', '--btn-bg', '--btn-fg', '--ombre', '--r-s', '--r-m', '--r-l']:
    test(f'jeton {j} défini', re.search(re.escape(j) + r'\s*:', sobre) is not None)
test('anciens dégradés neutralisés (--g-cta, --g-arc, --g-text)', all(re.search(r'%s:var\(' % re.escape(g), sobre) for g in ['--g-cta', '--g-arc', '--g-text']))
test('survols de ds-sobre dans @media (hover:hover)', ':hover{border-color:var(--ink)}' not in sobre.split('@media (hover:hover)')[0].replace('box-shadow:var(--ombre)', ''))
test('effets décoratifs coupés (SOBRE = true)', 'const SOBRE = true;' in HTML)
test('le bouton Partager donne un lien vers la vue 3D (/3d)', "lienDe(pg) + '/3d'" in HTML)
test('calibre des disjoncteurs dans les étiquettes 3D', "m.id + ' · ' + m.cal" in HTML and "c.ref + ' · ' + cal" in HTML)
test('calibres de l\'espace n°1 identiques au schéma 2D', all(f"{d}: '{c}'" in HTML and f"'{d}', {{ lab: '{c} ·" in HTML for d, c in [('D1','C20'),('D2','C16'),('D3','C16'),('D4','C20'),('D5','C2'),('D6','C20')]))

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/chromium')
    for nom, opts in [('iPhone', p.devices['iPhone 13']), ('ordinateur', {'viewport': {'width': 1280, 'height': 800}})]:
        for theme in ['light', 'dark']:
            print(f'{nom} · thème {theme}')
            c = b.new_context(**opts, color_scheme=theme); pg = c.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'favicon' not in m.text else None)
            for page in PAGES:
                pg.goto(URL + '#' + page); pg.wait_for_timeout(700)
                vis = pg.locator(f'#page-{page}').is_visible()
                deb = pg.evaluate('document.documentElement.scrollWidth - innerWidth')
                test(f'#{page} s\'affiche sans déborder', vis and deb <= 0, f'visible={vis} débordement={deb}px')
            # bug du 08/12/2026 : l'icône du circuit sélectionné (dessinée en clair) disparaissait sur un fond clair
            pg.goto(URL + '#schemas'); pg.wait_for_timeout(700)
            fonds = pg.evaluate("[...document.querySelectorAll('.side .ic')].slice(0, 3).map((e) => getComputedStyle(e).backgroundColor)")
            test('icônes des circuits toujours sur fond sombre (sélectionnée comprise)', fonds and all(f == 'rgb(17, 26, 36)' for f in fonds), fonds)
            pg.goto(URL + '#accueil'); pg.wait_for_timeout(700)
            test('pas de fond animé, de bandeau ni de vagues', pg.locator('#fx, .ticker, #hero-waves').count() == 0)
            h1 = pg.evaluate("getComputedStyle(document.querySelector('.hero h1')).backgroundImage")
            test('titre sans dégradé', h1 == 'none', h1)
            bg = pg.evaluate("getComputedStyle(document.querySelector('.btn.pri')).backgroundImage")
            test('bouton principal en aplat', bg == 'none', bg)
            # parcours : un toucher/clic sur « Commencer » ouvre Les bases
            btn = pg.locator('#page-accueil .hero .btn.pri').first
            if nom == 'iPhone': btn.tap()
            else: btn.click()
            pg.wait_for_timeout(600)
            test('« Commencer le parcours » ouvre Les bases en un seul toucher', pg.locator('#page-bases').is_visible())
            if nom == 'iPhone':
                for lien in ['#schemas/vav/3d', '#examen/2/3d']:
                    pg.goto(URL + '#accueil'); pg.wait_for_timeout(300); pg.goto(URL + lien); pg.wait_for_timeout(1200)
                    pgn = lien[1:].split('/')[0]
                    sl = pg.evaluate(f"document.querySelector('#page-{pgn} .dual').scrollLeft")
                    r = pg.evaluate(f"(() => {{ const r = document.querySelector('#page-{pgn} .v3d').getBoundingClientRect(); return [r.left, r.top]; }})()")
                    test(f'lien {lien} ouvre directement la vue 3D', sl > 50 and abs(r[0]) < 60 and 0 <= r[1] < 400, f'scrollLeft={sl} position={r}')
                pg.goto(URL + '#accueil'); pg.wait_for_timeout(500)
                pg.locator('#burger').tap(); pg.wait_for_timeout(300)
                test('le bouton menu ouvre le menu', pg.locator('#burger').get_attribute('aria-expanded') == 'true')
                pg.locator('#nav a[data-nav="schemas"]').tap(); pg.wait_for_timeout(700)
                test('menu → Schémas en touchers simples', pg.locator('#page-schemas').is_visible())
            test('aucune erreur console', not errs, errs[:3])
            c.close()
    b.close()

print(f'\n{ok} réussis, {ko} échoués')
sys.exit(1 if ko else 0)
