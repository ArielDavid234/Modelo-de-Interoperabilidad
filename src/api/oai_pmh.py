"""
Implementación del protocolo OAI-PMH 2.0
Para cosecha por LA Referencia, OpenAIRE, etc.

Verbos implementados:
- Identify
- ListMetadataFormats
- ListSets
- ListIdentifiers
- ListRecords
- GetRecord
"""

from datetime import datetime
from flask import Blueprint, request, Response, current_app
import xml.etree.ElementTree as ET

from src.vivo_client import VivoClient
from src.logger import get_logger

oai_blueprint = Blueprint('oai', __name__)
logger = get_logger()

# Namespace OAI-PMH
OAI_NS = "http://www.openarchives.org/OAI/2.0/"
DC_NS = "http://purl.org/dc/elements/1.1/"
OAI_DC_NS = "http://www.openarchives.org/OAI/2.0/oai_dc/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"


def _estructurar_respuesta(verb, xml_str):
    """Parsea el XML y devuelve HTML estructurado según el verb."""
    try:
        xml_clean = xml_str[xml_str.index('?>') + 2:].strip() if '?>' in xml_str else xml_str
        root_el = ET.fromstring(xml_clean)
        ns = {'o': OAI_NS}

        if verb == 'Identify':
            ident = root_el.find('o:Identify', ns)
            if ident is None:
                return ''
            fields = [
                ('Repositorio',                'repositoryName'),
                ('URL base',                   'baseURL'),
                ('Versi&#243;n',               'protocolVersion'),
                ('Administrador',              'adminEmail'),
                ('Datestamp m&#225;s antiguo', 'earliestDatestamp'),
                ('Registros borrados',         'deletedRecord'),
                ('Granularidad',               'granularity'),
            ]
            rows = ''.join(
                f'<tr><td class="pl">{lbl}</td><td class="pv">{ident.findtext("o:" + tag, "", ns)}</td></tr>'
                for lbl, tag in fields
                if ident.findtext('o:' + tag, '', ns)
            )
            si_el = root_el.find('.//{http://www.openarchives.org/OAI/2.0/oai-identifier}sampleIdentifier')
            if si_el is not None and si_el.text:
                rows += f'<tr><td class="pl">ID de ejemplo</td><td class="pv"><code>{si_el.text}</code></td></tr>'
            return (f'<div class="sc"><h3>&#128196; Informaci&#243;n del repositorio</h3>'
                    f'<table class="ptable">{rows}</table></div>')

        elif verb == 'ListMetadataFormats':
            fmts = root_el.findall('.//o:metadataFormat', ns)
            cards = ''
            for f in fmts:
                prefix    = f.findtext('o:metadataPrefix',    '', ns)
                schema    = f.findtext('o:schema',            '', ns)
                namespace = f.findtext('o:metadataNamespace', '', ns)
                cards += (f'<div class="fmt-card">'
                          f'<span class="fmt-badge">{prefix}</span>'
                          f'<div class="fmt-rows">'
                          f'<div><span class="fk">Schema</span>'
                          f'<a href="{schema}" target="_blank" class="fl">{schema}</a></div>'
                          f'<div><span class="fk">Namespace</span>'
                          f'<span class="fv">{namespace}</span></div>'
                          f'</div></div>')
            return f'<div class="sc"><h3>&#128196; Formatos de metadatos</h3>{cards}</div>'

        elif verb == 'ListSets':
            sets_el = root_el.findall('.//o:set', ns)
            icons = {
                'publications': '&#128218;', 'theses': '&#127891;',
                'articles': '&#128196;',     'books': '&#128214;',
                'conferences': '&#127908;',
            }
            btns = ''
            for s in sets_el:
                spec = s.findtext('o:setSpec', '', ns)
                name = s.findtext('o:setName', '', ns)
                icon = icons.get(spec, '&#128193;')
                url  = f'/oai?verb=ListRecords&metadataPrefix=oai_dc&set={spec}'
                btns += (f'<a href="{url}" class="set-card">'
                         f'<span class="set-icon">{icon}</span>'
                         f'<div class="set-info"><span class="set-name">{name}</span>'
                         f'<span class="set-spec">{spec}</span></div>'
                         f'<span class="set-arr">&#8594; Ver registros</span></a>')
            return (f'<div class="sc"><h3>&#127914; Conjuntos disponibles '
                    f'<span class="hint">&#8212; pulsa para cosechar registros del conjunto</span></h3>'
                    f'<div class="sets-grid">{btns}</div></div>')

        else:
            err = root_el.find('o:error', ns)
            if err is not None:
                code = err.get('code', '')
                msg  = err.text or ''
                return (f'<div class="sc err-card">'
                        f'<h3>&#9888; Sin resultados &mdash; <code>{code}</code></h3>'
                        f'<p>{msg}</p>'
                        f'<p class="err-hint">Conecta el motor a VIVO con publicaciones cargadas '
                        f'para ver registros aqu&#237;.</p></div>')
            for tag in ['ListRecords', 'ListIdentifiers']:
                section = root_el.find(f'o:{tag}', ns)
                if section is not None:
                    token_el   = section.find('o:resumptionToken', ns)
                    token_text = token_el.text if token_el is not None and token_el.text else None
                    records    = [r for r in section
                                  if r.tag != f'{{{OAI_NS}}}resumptionToken']
                    if not records:
                        return (f'<div class="sc err-card">'
                                f'<h3>&#9888; Sin resultados</h3>'
                                f'<p class="err-hint">No hay registros que coincidan con los criterios. '
                                f'Conecta el motor a VIVO con publicaciones cargadas.</p></div>')
                    rows = ''
                    for rec in records:
                        hdr = rec.find('o:header', ns)
                        if hdr is None:
                            continue
                        ident  = hdr.findtext('o:identifier', '', ns)
                        stamp  = hdr.findtext('o:datestamp',  '', ns)
                        setsp  = hdr.findtext('o:setSpec',    '', ns)
                        status = hdr.get('status', '')
                        title  = ''
                        author = ''
                        meta   = rec.find(f'.//{{{OAI_DC_NS}}}dc')
                        if meta is not None:
                            title  = meta.findtext(f'{{{DC_NS}}}title',   '') or ''
                            author = meta.findtext(f'{{{DC_NS}}}creator', '') or ''
                        del_badge = '<span class="rec-del">borrado</span>' if status == 'deleted' else ''
                        rows += (f'<tr>'
                                 f'<td class="rec-id"><code>{ident}</code>{del_badge}</td>'
                                 f'<td class="rec-title">{title or "&mdash;"}</td>'
                                 f'<td class="rec-author">{author or "&mdash;"}</td>'
                                 f'<td class="rec-date">{stamp}</td>'
                                 f'<td class="rec-set">{setsp}</td>'
                                 f'</tr>')
                    pagination = ''
                    if token_text:
                        cursor   = token_el.get('cursor', '')          if token_el is not None else ''
                        complete = token_el.get('completeListSize', '') if token_el is not None else ''
                        next_url = f'/oai?verb={tag}&resumptionToken={token_text}'
                        pi = (f'Mostrando {cursor}&ndash;{int(cursor or 0) + len(records)} de {complete}'
                              if complete else '')
                        pagination = (f'<div class="pag-row">'
                                      f'<span class="pag-info">{pi}</span>'
                                      f'<a href="{next_url}" class="btn btn-primary">'
                                      f'Siguiente p&#225;gina &#8594;</a></div>')
                    complete_all = (token_el.get('completeListSize', '') if token_el is not None else '')
                    total_lbl = (f'{len(records)} de {complete_all} totales'
                                 if complete_all else f'{len(records)} registro(s)')
                    return (f'<div class="sc"><h3>&#128200; {tag} &mdash; {total_lbl}</h3>'
                            f'<div class="rec-table-wrap">'
                            f'<table class="rec-table">'
                            f'<thead><tr><th>Identificador</th><th>T&#237;tulo</th>'
                            f'<th>Autor/Creador</th><th>Fecha</th><th>Set</th></tr></thead>'
                            f'<tbody>{rows}</tbody></table></div>'
                            f'{pagination}</div>')
    except Exception:
        pass
    return ''


def render_oai_html(verb, xml_str):
    """Renderiza la respuesta OAI-PMH como HTML interactivo y estructurado."""
    structured  = _estructurar_respuesta(verb, xml_str)
    xml_display = xml_str.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    sel = lambda v: ' selected' if v == verb else ''

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OAI-PMH &mdash; {verb}</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; color: #333; }}
        header {{ background: linear-gradient(135deg, #1a3a5c, #2e6da4); color: white; padding: 28px 30px; }}
        .top {{ display: flex; align-items: center; gap: 16px; }}
        header h1 {{ font-size: 1.5rem; }}
        header p {{ font-size: 0.9rem; opacity: 0.8; margin-top: 4px; }}
        .badge {{ display: inline-block; background: rgba(255,255,255,0.2); border-radius: 20px; padding: 3px 12px; font-size: 0.75rem; margin-left: 8px; vertical-align: middle; }}
        .back-btn {{ background: rgba(255,255,255,0.15); color: white; text-decoration: none; padding: 8px 16px; border-radius: 6px; font-size: 0.85rem; border: 1px solid rgba(255,255,255,0.3); transition: background 0.15s; white-space: nowrap; }}
        .back-btn:hover {{ background: rgba(255,255,255,0.25); }}
        main {{ max-width: 1040px; margin: 32px auto; padding: 0 20px; }}
        /* ---- nav verbs ---- */
        .nav-card {{ background: white; border-radius: 10px; padding: 20px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; }}
        .nav-card h2 {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #888; margin-bottom: 14px; }}
        .nav-verbs {{ display: flex; flex-wrap: wrap; gap: 8px; }}
        .btn {{ display: inline-block; padding: 8px 14px; border-radius: 6px; font-size: 0.82rem; text-decoration: none; font-weight: 500; transition: background 0.15s; cursor: pointer; border: none; }}
        .btn-primary {{ background: #2e6da4; color: white; }}
        .btn-primary:hover {{ background: #1a3a5c; }}
        .btn-secondary {{ background: #eef2f7; color: #2e6da4; }}
        .btn-secondary:hover {{ background: #dce6f0; }}
        /* ---- interactive form ---- */
        .form-card {{ background: white; border-radius: 10px; padding: 22px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; border-top: 4px solid #2e6da4; }}
        .form-card h2 {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #888; margin-bottom: 16px; }}
        .form-row {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; }}
        .form-group {{ display: flex; flex-direction: column; gap: 4px; }}
        .form-group label {{ font-size: 0.75rem; color: #666; font-weight: 600; }}
        .form-group select, .form-group input {{ padding: 7px 10px; border: 1px solid #ccd6e0; border-radius: 6px; font-size: 0.85rem; background: #f8fafc; color: #333; min-width: 140px; }}
        .form-group select:focus, .form-group input:focus {{ outline: 2px solid #2e6da4; border-color: #2e6da4; }}
        .exec-btn {{ background: #2e6da4; color: white; padding: 8px 20px; border-radius: 6px; font-size: 0.87rem; font-weight: 600; cursor: pointer; border: none; transition: background 0.15s; }}
        .exec-btn:hover {{ background: #1a3a5c; }}
        /* ---- structured view ---- */
        .sc {{ background: white; border-radius: 10px; padding: 22px 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.07); margin-bottom: 24px; border-top: 4px solid #2e6da4; }}
        .sc h3 {{ font-size: 1rem; color: #1a3a5c; margin-bottom: 16px; }}
        .hint {{ font-size: 0.8rem; color: #888; font-weight: 400; }}
        .ptable {{ width: 100%; border-collapse: collapse; }}
        .ptable tr:nth-child(even) {{ background: #f8fafc; }}
        .ptable td {{ padding: 9px 12px; font-size: 0.87rem; border-bottom: 1px solid #e8eef4; }}
        td.pl {{ color: #666; font-weight: 600; width: 240px; }}
        td.pv {{ color: #1a3a5c; word-break: break-all; }}
        .fmt-card {{ display: flex; align-items: flex-start; gap: 16px; padding: 14px 0; border-bottom: 1px solid #eef2f7; }}
        .fmt-card:last-child {{ border-bottom: none; }}
        .fmt-badge {{ background: #2e6da4; color: white; padding: 4px 12px; border-radius: 20px; font-size: 0.8rem; font-weight: 700; white-space: nowrap; }}
        .fmt-rows {{ display: flex; flex-direction: column; gap: 4px; font-size: 0.84rem; }}
        .fk {{ color: #888; font-size: 0.75rem; font-weight: 600; margin-right: 6px; }}
        .fl {{ color: #2e6da4; text-decoration: none; word-break: break-all; }}
        .fl:hover {{ text-decoration: underline; }}
        .fv {{ color: #555; word-break: break-all; }}
        .sets-grid {{ display: flex; flex-direction: column; gap: 10px; }}
        .set-card {{ display: flex; align-items: center; gap: 14px; background: #f8fafc; border: 1px solid #dce6f0; border-radius: 8px; padding: 14px 18px; text-decoration: none; color: inherit; transition: background 0.15s, border-color 0.15s; }}
        .set-card:hover {{ background: #eef2f7; border-color: #2e6da4; }}
        .set-icon {{ font-size: 1.6rem; }}
        .set-info {{ flex: 1; }}
        .set-name {{ display: block; font-weight: 600; color: #1a3a5c; font-size: 0.9rem; }}
        .set-spec {{ display: block; font-size: 0.78rem; color: #888; margin-top: 2px; }}
        .set-arr {{ color: #2e6da4; font-weight: 700; white-space: nowrap; }}
        .err-card {{ border-top-color: #e05252; }}
        .err-card h3 {{ color: #c0392b; }}
        .err-hint {{ font-size: 0.82rem; color: #888; margin-top: 8px; }}
        .info-msg {{ color: #555; font-size: 0.88rem; }}
        /* ---- split view ---- */
        .split-view {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; align-items: start; }}
        @media (max-width: 860px) {{ .split-view {{ grid-template-columns: 1fr; }} }}
        .split-view .sc {{ margin-bottom: 0; }}
        /* ---- record table ---- */
        .rec-table-wrap {{ overflow-x: auto; }}
        .rec-table {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
        .rec-table thead tr {{ background: #eef2f7; }}
        .rec-table th {{ padding: 9px 10px; text-align: left; color: #555; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.5px; white-space: nowrap; }}
        .rec-table td {{ padding: 9px 10px; border-top: 1px solid #f0f2f5; vertical-align: top; }}
        .rec-id {{ font-size: 0.78rem; }}
        .rec-id code {{ color: #2e6da4; word-break: break-all; }}
        .rec-del {{ background: #ffe0e0; color: #c0392b; font-size: 0.7rem; padding: 2px 6px; border-radius: 3px; margin-left: 6px; vertical-align: middle; }}
        .rec-title {{ color: #1a3a5c; font-weight: 500; }}
        .rec-author {{ color: #555; }}
        .rec-date {{ color: #888; white-space: nowrap; font-size: 0.8rem; }}
        .rec-set {{ color: #888; font-size: 0.78rem; }}
        .pag-row {{ display: flex; justify-content: space-between; align-items: center; margin-top: 16px; padding-top: 14px; border-top: 1px solid #eef2f7; }}
        .pag-info {{ font-size: 0.82rem; color: #888; }}
        /* ---- xml panel ---- */
        .xml-toggle-row {{ margin-bottom: 24px; }}
        .xml-toggle-btn {{ background: #eef2f7; color: #2e6da4; border: 1px solid #ccd6e0; padding: 8px 18px; border-radius: 6px; font-size: 0.84rem; font-weight: 600; cursor: pointer; transition: background 0.15s; }}
        .xml-toggle-btn:hover {{ background: #dce6f0; }}
        .xml-card {{ background: #1e2a3a; border-radius: 10px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.15); overflow-x: auto; display: none; margin-bottom: 24px; }}
        .xml-card.open {{ display: block; }}
        .xml-card .xml-header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }}
        .xml-card h2 {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: 1.5px; color: #7a9cc0; }}
        pre {{ font-family: 'Consolas', 'Cascadia Code', 'Courier New', monospace; font-size: 0.87rem; line-height: 1.65; white-space: pre-wrap; word-break: break-word; color: #cdd9e5; }}
        .xt {{ color: #79b8ff; }}
        .xa {{ color: #ffab70; }}
        .xv {{ color: #9ecbff; }}
        .xd {{ color: #6a9955; }}
        .copy-btn {{ background: rgba(255,255,255,0.08); color: #7a9cc0; border: 1px solid rgba(255,255,255,0.15); padding: 5px 12px; border-radius: 5px; font-size: 0.78rem; cursor: pointer; transition: background 0.15s; }}
        .copy-btn:hover {{ background: rgba(255,255,255,0.18); color: white; }}
        footer {{ text-align: center; color: #aaa; font-size: 0.8rem; padding: 28px 20px; }}
    </style>
</head>
<body>
    <header>
        <div class="top">
            <div style="flex:1">
                <h1>&#128196; OAI-PMH 2.0 <span class="badge">{verb}</span></h1>
                <p>Protocolo de cosecha de metadatos &mdash; Repositorio UCLV</p>
            </div>
            <a href="/" class="back-btn">&#8592; Inicio</a>
        </div>
    </header>
    <main>
        <!-- Nav verbos -->
        <div class="nav-card">
            <h2>Verbos OAI-PMH</h2>
            <div class="nav-verbs">
                <a href="/oai?verb=Identify"                              class="btn {'btn-primary' if verb=='Identify'            else 'btn-secondary'}">Identify</a>
                <a href="/oai?verb=ListMetadataFormats"                   class="btn {'btn-primary' if verb=='ListMetadataFormats'  else 'btn-secondary'}">ListMetadataFormats</a>
                <a href="/oai?verb=ListSets"                              class="btn {'btn-primary' if verb=='ListSets'             else 'btn-secondary'}">ListSets</a>
                <a href="/oai?verb=ListRecords&metadataPrefix=oai_dc"    class="btn {'btn-primary' if verb=='ListRecords'          else 'btn-secondary'}">ListRecords</a>
                <a href="/oai?verb=ListIdentifiers&metadataPrefix=oai_dc" class="btn {'btn-primary' if verb=='ListIdentifiers'      else 'btn-secondary'}">ListIdentifiers</a>
                <a href="/oai?verb=GetRecord&metadataPrefix=oai_dc&identifier=" class="btn {'btn-primary' if verb=='GetRecord'      else 'btn-secondary'}">GetRecord</a>
            </div>
        </div>

        <!-- Formulario interactivo -->
        <div class="form-card">
            <h2>&#128295; Consulta interactiva</h2>
            <div class="form-row">
                <div class="form-group">
                    <label for="f-verb">Verbo</label>
                    <select id="f-verb" onchange="updateFields()">
                        <option value="Identify"{sel('Identify')}>Identify</option>
                        <option value="ListMetadataFormats"{sel('ListMetadataFormats')}>ListMetadataFormats</option>
                        <option value="ListSets"{sel('ListSets')}>ListSets</option>
                        <option value="ListRecords"{sel('ListRecords')}>ListRecords</option>
                        <option value="ListIdentifiers"{sel('ListIdentifiers')}>ListIdentifiers</option>
                        <option value="GetRecord"{sel('GetRecord')}>GetRecord</option>
                    </select>
                </div>
                <div class="form-group" id="fg-prefix" style="display:none">
                    <label for="f-prefix">metadataPrefix</label>
                    <select id="f-prefix">
                        <option value="oai_dc">oai_dc</option>
                    </select>
                </div>
                <div class="form-group" id="fg-set" style="display:none">
                    <label for="f-set">set</label>
                    <select id="f-set">
                        <option value="">-- todos --</option>
                        <option value="publications">publications</option>
                        <option value="theses">theses</option>
                        <option value="articles">articles</option>
                        <option value="books">books</option>
                        <option value="conferences">conferences</option>
                    </select>
                </div>
                <div class="form-group" id="fg-from" style="display:none">
                    <label for="f-from">from</label>
                    <input type="date" id="f-from">
                </div>
                <div class="form-group" id="fg-until" style="display:none">
                    <label for="f-until">until</label>
                    <input type="date" id="f-until">
                </div>
                <div class="form-group" id="fg-id" style="display:none">
                    <label for="f-id">identifier</label>
                    <input type="text" id="f-id" placeholder="oai:uclv.edu.cu:123456789/1" style="min-width:260px">
                </div>
                <button class="exec-btn" onclick="ejecutar()">&#9654; Ejecutar</button>
            </div>
        </div>

        <!-- Vista estructurada -->
        {structured}

        <!-- Panel XML colapsable (abajo, comprimido por defecto) -->
        <div class="xml-toggle-row">
            <button class="xml-toggle-btn" id="xml-toggle" onclick="toggleXML()">&#9660; Ver XML completo</button>
        </div>
        <div class="xml-card" id="xml-panel">
            <div class="xml-header">
                <h2>Respuesta XML &mdash; {verb}</h2>
                <button class="copy-btn" onclick="copyXML()">&#128203; Copiar XML</button>
            </div>
            <pre id="xc">{xml_display}</pre>
        </div>
    </main>
    <footer>Universidad Central &ldquo;Marta Abreu&rdquo; de Las Villas</footer>
    <script>
        /* ----- dynamic form fields ----- */
        var VERB_FIELDS = {{
            'Identify':            [],
            'ListMetadataFormats': [],
            'ListSets':            [],
            'ListRecords':         ['fg-prefix', 'fg-set', 'fg-from', 'fg-until'],
            'ListIdentifiers':     ['fg-prefix', 'fg-set', 'fg-from', 'fg-until'],
            'GetRecord':           ['fg-prefix', 'fg-id'],
        }};
        function updateFields() {{
            var v = document.getElementById('f-verb').value;
            var all = ['fg-prefix','fg-set','fg-from','fg-until','fg-id'];
            all.forEach(function(id) {{
                document.getElementById(id).style.display = 'none';
            }});
            var show = VERB_FIELDS[v] || [];
            show.forEach(function(id) {{
                document.getElementById(id).style.display = '';
            }});
        }}
        function ejecutar() {{
            var v    = document.getElementById('f-verb').value;
            var url  = '/oai?verb=' + encodeURIComponent(v);
            var pfx  = document.getElementById('f-prefix').value;
            var set  = document.getElementById('f-set').value;
            var from = document.getElementById('f-from').value;
            var until= document.getElementById('f-until').value;
            var id   = document.getElementById('f-id').value.trim();
            var need = VERB_FIELDS[v] || [];
            if (need.indexOf('fg-prefix') >= 0 && pfx)  url += '&metadataPrefix=' + encodeURIComponent(pfx);
            if (need.indexOf('fg-set')    >= 0 && set)  url += '&set='            + encodeURIComponent(set);
            if (need.indexOf('fg-from')   >= 0 && from) url += '&from='           + encodeURIComponent(from);
            if (need.indexOf('fg-until')  >= 0 && until)url += '&until='          + encodeURIComponent(until);
            if (need.indexOf('fg-id')     >= 0 && id)   url += '&identifier='     + encodeURIComponent(id);
            window.location.href = url;
        }}
        updateFields();

        /* ----- xml toggle ----- */
        function toggleXML() {{
            var panel = document.getElementById('xml-panel');
            var btn   = document.getElementById('xml-toggle');
            var open  = panel.classList.toggle('open');
            btn.innerHTML = open ? '&#9650; Ocultar XML' : '&#9660; Ver XML completo';
        }}

        /* ----- xml syntax highlight ----- */
        (function() {{
            var pre = document.getElementById('xc');
            var h = pre.textContent;
            h = h.replace(/(&lt;\\?xml[^?]*\\?&gt;)/g, '<span class="xd">$1</span>');
            h = h.replace(/(&lt;\\/?)([\\w:-]+)((?:\\s[\\w:-]+="[^"]*")*)(\\s*\\/?)(&gt;)/g,
                function(_, open, tag, attrs, sc, close) {{
                    var a = attrs.replace(/([\\w:-]+)(="[^"]*")/g,
                        '<span class="xa">$1</span><span class="xv">$2</span>');
                    return '<span class="xt">' + open + tag + '</span>' + a + '<span class="xt">' + sc + close + '</span>';
                }});
            pre.innerHTML = h;
        }})();

        /* ----- copy xml ----- */
        function copyXML() {{
            navigator.clipboard.writeText(document.getElementById('xc').textContent)
                .then(function() {{
                    var b = document.querySelector('.copy-btn');
                    b.textContent = '\\u2713 Copiado';
                    setTimeout(function() {{ b.innerHTML = '&#128203; Copiar XML'; }}, 2000);
                }});
        }}
    </script>
</body>
</html>"""


def crear_respuesta_oai(verb, content_func):
    """Crea una respuesta OAI-PMH con estructura XML correcta."""
    
    # Root element
    root = ET.Element('OAI-PMH')
    root.set('xmlns', OAI_NS)
    root.set('xmlns:xsi', XSI_NS)
    root.set('xsi:schemaLocation', 
             f'{OAI_NS} http://www.openarchives.org/OAI/2.0/OAI-PMH.xsd')
    
    # Response date
    response_date = ET.SubElement(root, 'responseDate')
    response_date.text = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    
    # Request element
    req = ET.SubElement(root, 'request')
    req.set('verb', verb)
    req.text = f"{current_app.config['BASE_URL']}/oai"
    
    # Add content
    content_func(root)
    
    # Generate XML
    xml_str = ET.tostring(root, encoding='unicode', method='xml')
    xml_str = '<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str

    # Si el cliente es un navegador, devolver HTML visual
    accept = request.headers.get('Accept', '')
    if 'text/html' in accept:
        return Response(render_oai_html(verb, xml_str), mimetype='text/html')

    return Response(xml_str, mimetype='application/xml')


def add_identify(root):
    """Agrega contenido del verbo Identify."""
    identify = ET.SubElement(root, 'Identify')
    
    ET.SubElement(identify, 'repositoryName').text = current_app.config['REPOSITORY_NAME']
    ET.SubElement(identify, 'baseURL').text = f"{current_app.config['BASE_URL']}/oai"
    ET.SubElement(identify, 'protocolVersion').text = '2.0'
    ET.SubElement(identify, 'adminEmail').text = current_app.config['ADMIN_EMAIL']
    ET.SubElement(identify, 'earliestDatestamp').text = '2020-01-01T00:00:00Z'
    ET.SubElement(identify, 'deletedRecord').text = 'no'
    ET.SubElement(identify, 'granularity').text = 'YYYY-MM-DDThh:mm:ssZ'
    
    # Description
    desc = ET.SubElement(identify, 'description')
    oai_id = ET.SubElement(desc, 'oai-identifier')
    oai_id.set('xmlns', 'http://www.openarchives.org/OAI/2.0/oai-identifier')
    ET.SubElement(oai_id, 'scheme').text = 'oai'
    ET.SubElement(oai_id, 'repositoryIdentifier').text = 'uclv.edu.cu'
    ET.SubElement(oai_id, 'delimiter').text = ':'
    ET.SubElement(oai_id, 'sampleIdentifier').text = 'oai:uclv.edu.cu:123456789/1'


def add_list_metadata_formats(root):
    """Agrega contenido del verbo ListMetadataFormats."""
    list_formats = ET.SubElement(root, 'ListMetadataFormats')
    
    # Dublin Core (obligatorio)
    format_dc = ET.SubElement(list_formats, 'metadataFormat')
    ET.SubElement(format_dc, 'metadataPrefix').text = 'oai_dc'
    ET.SubElement(format_dc, 'schema').text = 'http://www.openarchives.org/OAI/2.0/oai_dc.xsd'
    ET.SubElement(format_dc, 'metadataNamespace').text = OAI_DC_NS


def add_list_sets(root):
    """Agrega contenido del verbo ListSets."""
    list_sets = ET.SubElement(root, 'ListSets')
    
    # Sets predefinidos
    sets = [
        ('publications', 'Publicaciones'),
        ('theses', 'Tesis'),
        ('articles', 'Artículos'),
        ('books', 'Libros'),
        ('conferences', 'Conferencias'),
    ]
    
    for set_spec, set_name in sets:
        set_elem = ET.SubElement(list_sets, 'set')
        ET.SubElement(set_elem, 'setSpec').text = set_spec
        ET.SubElement(set_elem, 'setName').text = set_name


def obtener_publicaciones_vivo(desde=None, hasta=None, set_spec=None, limit=100):
    """Consulta VIVO para obtener publicaciones."""
    
    vivo_endpoint = current_app.config.get('VIVO_SPARQL_QUERY')
    if not vivo_endpoint:
        return []
    
    # Construir filtros
    filtros = []
    if desde:
        filtros.append(f'FILTER(?fecha >= "{desde}"^^xsd:date)')
    if hasta:
        filtros.append(f'FILTER(?fecha <= "{hasta}"^^xsd:date)')
    
    # Mapeo de sets a tipos VIVO
    tipo_filtro = ""
    if set_spec == 'theses':
        tipo_filtro = "?pub a bibo:Thesis ."
    elif set_spec == 'articles':
        tipo_filtro = "?pub a vivo:AcademicArticle ."
    elif set_spec == 'books':
        tipo_filtro = "?pub a bibo:Book ."
    elif set_spec == 'conferences':
        tipo_filtro = "?pub a vivo:ConferencePaper ."
    
    query = f"""
    PREFIX vivo: <http://vivoweb.org/ontology/core#>
    PREFIX bibo: <http://purl.org/ontology/bibo/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX foaf: <http://xmlns.com/foaf/0.1/>
    PREFIX dcterms: <http://purl.org/dc/terms/>
    PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
    
    SELECT DISTINCT ?pub ?titulo ?autor ?fecha ?resumen ?tipo ?handle
    WHERE {{
        ?pub a ?tipo .
        ?pub rdfs:label ?titulo .
        {tipo_filtro}
        OPTIONAL {{ ?pub bibo:abstract ?resumen }}
        OPTIONAL {{ ?pub bibo:handle ?handle }}
        OPTIONAL {{ 
            ?pub vivo:relatedBy ?auth .
            ?auth a vivo:Authorship .
            ?auth vivo:relates ?persona .
            ?persona a foaf:Person .
            ?persona foaf:name ?autor .
        }}
        OPTIONAL {{ ?pub vivo:dateTimeValue ?fecha }}
        {' '.join(filtros)}
        FILTER(?tipo IN (vivo:AcademicArticle, bibo:Thesis, bibo:Book, vivo:ConferencePaper, bibo:Document))
    }}
    LIMIT {limit}
    """
    
    try:
        import requests
        response = requests.get(
            vivo_endpoint,
            params={'query': query},
            headers={'Accept': 'application/sparql-results+json'},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            return data.get('results', {}).get('bindings', [])
    except Exception as e:
        logger.error(f"Error consultando VIVO: {e}")
    
    return []


def crear_record_dc(pub_data):
    """Crea un registro Dublin Core desde datos de VIVO."""
    record = ET.Element('record')
    
    # Header
    header = ET.SubElement(record, 'header')
    
    # Identificador
    handle = pub_data.get('handle', {}).get('value', '')
    if handle:
        identifier = f"oai:uclv.edu.cu:{handle}"
    else:
        identifier = f"oai:uclv.edu.cu:{hash(pub_data.get('pub', {}).get('value', ''))}"
    
    ET.SubElement(header, 'identifier').text = identifier
    
    # Datestamp
    fecha = pub_data.get('fecha', {}).get('value', datetime.utcnow().strftime('%Y-%m-%d'))
    ET.SubElement(header, 'datestamp').text = fecha
    
    # Set spec
    tipo = pub_data.get('tipo', {}).get('value', '')
    if 'Thesis' in tipo:
        ET.SubElement(header, 'setSpec').text = 'theses'
    elif 'Article' in tipo:
        ET.SubElement(header, 'setSpec').text = 'articles'
    elif 'Book' in tipo:
        ET.SubElement(header, 'setSpec').text = 'books'
    else:
        ET.SubElement(header, 'setSpec').text = 'publications'
    
    # Metadata
    metadata = ET.SubElement(record, 'metadata')
    oai_dc = ET.SubElement(metadata, 'oai_dc:dc')
    oai_dc.set('xmlns:oai_dc', OAI_DC_NS)
    oai_dc.set('xmlns:dc', DC_NS)
    oai_dc.set('xmlns:xsi', XSI_NS)
    oai_dc.set('xsi:schemaLocation', 
               f'{OAI_DC_NS} http://www.openarchives.org/OAI/2.0/oai_dc.xsd')
    
    # DC elements
    titulo = pub_data.get('titulo', {}).get('value', 'Sin título')
    ET.SubElement(oai_dc, 'dc:title').text = titulo
    
    autor = pub_data.get('autor', {}).get('value')
    if autor:
        ET.SubElement(oai_dc, 'dc:creator').text = autor
    
    resumen = pub_data.get('resumen', {}).get('value')
    if resumen:
        ET.SubElement(oai_dc, 'dc:description').text = resumen
    
    if fecha:
        ET.SubElement(oai_dc, 'dc:date').text = fecha
    
    # Tipo
    if 'Thesis' in tipo:
        ET.SubElement(oai_dc, 'dc:type').text = 'thesis'
    elif 'Article' in tipo:
        ET.SubElement(oai_dc, 'dc:type').text = 'article'
    elif 'Book' in tipo:
        ET.SubElement(oai_dc, 'dc:type').text = 'book'
    else:
        ET.SubElement(oai_dc, 'dc:type').text = 'text'
    
    # Identificador
    if handle:
        ET.SubElement(oai_dc, 'dc:identifier').text = f"http://dspace.uclv.edu.cu/handle/{handle}"
    
    # Rights (acceso abierto)
    ET.SubElement(oai_dc, 'dc:rights').text = 'open access'
    
    return record


def add_list_records(root, desde=None, hasta=None, set_spec=None, metadata_prefix='oai_dc'):
    """Agrega contenido del verbo ListRecords."""
    
    publicaciones = obtener_publicaciones_vivo(desde, hasta, set_spec)
    
    if not publicaciones:
        # No records match
        error = ET.SubElement(root, 'error')
        error.set('code', 'noRecordsMatch')
        error.text = 'No hay registros que coincidan con los criterios'
        return
    
    list_records = ET.SubElement(root, 'ListRecords')
    
    for pub in publicaciones:
        record = crear_record_dc(pub)
        list_records.append(record)


def add_list_identifiers(root, desde=None, hasta=None, set_spec=None):
    """Agrega contenido del verbo ListIdentifiers."""
    
    publicaciones = obtener_publicaciones_vivo(desde, hasta, set_spec)
    
    if not publicaciones:
        error = ET.SubElement(root, 'error')
        error.set('code', 'noRecordsMatch')
        error.text = 'No hay registros que coincidan con los criterios'
        return
    
    list_ids = ET.SubElement(root, 'ListIdentifiers')
    
    for pub in publicaciones:
        header = ET.SubElement(list_ids, 'header')
        
        handle = pub.get('handle', {}).get('value', '')
        if handle:
            identifier = f"oai:uclv.edu.cu:{handle}"
        else:
            identifier = f"oai:uclv.edu.cu:{hash(pub.get('pub', {}).get('value', ''))}"
        
        ET.SubElement(header, 'identifier').text = identifier
        
        fecha = pub.get('fecha', {}).get('value', datetime.utcnow().strftime('%Y-%m-%d'))
        ET.SubElement(header, 'datestamp').text = fecha


def add_get_record(root, identifier, metadata_prefix='oai_dc'):
    """Agrega contenido del verbo GetRecord."""
    
    # Extraer handle del identificador
    if identifier.startswith('oai:uclv.edu.cu:'):
        handle = identifier.replace('oai:uclv.edu.cu:', '')
    else:
        handle = identifier
    
    # Buscar en VIVO
    vivo_endpoint = current_app.config.get('VIVO_SPARQL_QUERY')
    
    query = f"""
    PREFIX vivo: <http://vivoweb.org/ontology/core#>
    PREFIX bibo: <http://purl.org/ontology/bibo/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX foaf: <http://xmlns.com/foaf/0.1/>
    
    SELECT ?pub ?titulo ?autor ?fecha ?resumen ?tipo ?handle
    WHERE {{
        ?pub bibo:handle "{handle}" .
        ?pub a ?tipo .
        ?pub rdfs:label ?titulo .
        OPTIONAL {{ ?pub bibo:abstract ?resumen }}
        OPTIONAL {{ ?pub bibo:handle ?handle }}
        OPTIONAL {{ 
            ?pub vivo:relatedBy ?auth .
            ?auth vivo:relates ?persona .
            ?persona foaf:name ?autor .
        }}
        OPTIONAL {{ ?pub vivo:dateTimeValue ?fecha }}
    }}
    LIMIT 1
    """
    
    try:
        import requests
        response = requests.get(
            vivo_endpoint,
            params={'query': query},
            headers={'Accept': 'application/sparql-results+json'},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            bindings = data.get('results', {}).get('bindings', [])
            
            if bindings:
                get_record = ET.SubElement(root, 'GetRecord')
                record = crear_record_dc(bindings[0])
                get_record.append(record)
                return
    except Exception as e:
        logger.error(f"Error en GetRecord: {e}")
    
    # Error: id does not exist
    error = ET.SubElement(root, 'error')
    error.set('code', 'idDoesNotExist')
    error.text = f'El identificador "{identifier}" no existe'


@oai_blueprint.route('', methods=['GET', 'POST'])
def oai_endpoint():
    """Endpoint principal OAI-PMH."""
    
    # Obtener parámetros
    verb = request.args.get('verb') or request.form.get('verb')
    
    if not verb:
        return crear_respuesta_oai('error', lambda root: 
            ET.SubElement(root, 'error').set('code', 'badVerb'))
    
    logger.debug(f"OAI-PMH request: verb={verb}")
    
    # Procesar según el verbo
    if verb == 'Identify':
        return crear_respuesta_oai(verb, add_identify)
    
    elif verb == 'ListMetadataFormats':
        return crear_respuesta_oai(verb, add_list_metadata_formats)
    
    elif verb == 'ListSets':
        return crear_respuesta_oai(verb, add_list_sets)
    
    elif verb == 'ListRecords':
        desde = request.args.get('from')
        hasta = request.args.get('until')
        set_spec = request.args.get('set')
        metadata_prefix = request.args.get('metadataPrefix', 'oai_dc')
        
        return crear_respuesta_oai(verb, lambda root: 
            add_list_records(root, desde, hasta, set_spec, metadata_prefix))
    
    elif verb == 'ListIdentifiers':
        desde = request.args.get('from')
        hasta = request.args.get('until')
        set_spec = request.args.get('set')
        
        return crear_respuesta_oai(verb, lambda root: 
            add_list_identifiers(root, desde, hasta, set_spec))
    
    elif verb == 'GetRecord':
        identifier = request.args.get('identifier')
        metadata_prefix = request.args.get('metadataPrefix', 'oai_dc')
        
        if not identifier:
            return crear_respuesta_oai(verb, lambda root:
                ET.SubElement(root, 'error').set('code', 'badArgument'))
        
        return crear_respuesta_oai(verb, lambda root: 
            add_get_record(root, identifier, metadata_prefix))
    
    else:
        # Verbo no reconocido
        def add_error(root):
            error = ET.SubElement(root, 'error')
            error.set('code', 'badVerb')
            error.text = f'Verbo ilegal: {verb}'
        
        return crear_respuesta_oai('error', add_error)
