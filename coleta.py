"""Baixa no gov.br os PDFs públicos de resoluções do Contran (texto e anexos)
e extrai o texto (pdftotext) e as imagens (pdfimages), além das páginas que citam "Figura".
ALVOS: "numero:ano numero:ano ..."  Saída: saida/<n>/..."""
import os, re, json, time, subprocess, requests
S = requests.Session()
S.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36', 'Accept': 'application/pdf,*/*;q=0.8'})
BASES = ['https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-contran/resolucoes/',
         'https://www.gov.br/infraestrutura/pt-br/assuntos/transito/conteudo-contran/resolucoes/']
os.makedirs('saida', exist_ok=True)
LOG = open('saida/log.txt', 'w')
def log(*a): print(*a, flush=True); print(*a, file=LOG); LOG.flush()
def baixa(u):
    for t in range(3):
        try:
            r = S.get(u, timeout=60)
            if r.status_code == 200 and r.content[:5] == b'%PDF-': return r.content
            return None
        except Exception as e:
            log('ERRO', u, str(e)[:80]); time.sleep(6 * (t + 1))
    return None
ACHOU = {}
def acha(nomes, anos, bases=None, sufs=('/@@download/file', '')):
    for y in anos:
        for b in (bases or BASES):
            for nm in nomes(y):
                for suf in sufs:
                    u = b + nm + suf; pdf = baixa(u); time.sleep(0.3)
                    if pdf: log('OK', u); ACHOU.update(b=b, suf=suf, y=y); return pdf
    return None
def extrai(pdf, pasta, nome):
    f = f'{pasta}/{nome}.pdf'; open(f, 'wb').write(pdf)
    subprocess.run(['pdftotext', '-layout', f, f'{pasta}/{nome}.txt'])
    os.makedirs(f'{pasta}/img', exist_ok=True)
    subprocess.run(['pdfimages', '-png', '-p', f, f'{pasta}/img/{nome}'])
    # páginas que citam "Figura": também a página inteira, para recortar depois
    n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', f], capture_output=True, text=True).stdout).group(1))
    for p in range(1, n + 1):
        t = subprocess.run(['pdftotext', '-f', str(p), '-l', str(p), '-layout', f, '-'], capture_output=True, text=True).stdout
        if re.search(r'\bFigura\s+\d', t): subprocess.run(['pdftoppm', '-f', str(p), '-l', str(p), '-r', '110', '-png', f, f'{pasta}/img/{nome}-pag'])
res = {}
for item in os.environ['ALVOS'].split():
    n, y = item.split(':'); y = int(y); pasta = f'saida/{n}'; os.makedirs(pasta, exist_ok=True)
    anos = [y, y + 1, y - 1]
    pre = lambda yy: [f'Resolucao{n}{yy}.pdf', f'resolucao{n}{yy}.pdf']
    ACHOU.clear(); pdf = acha(pre, anos); r = {'texto': bool(pdf), 'anexos': []}
    if pdf: extrai(pdf, pasta, 'res')
    if ACHOU:
        b, suf, yy = ACHOU['b'], ACHOU['suf'], ACHOU['y']
        for nm in ['ANEXO', 'Anexo', 'ANEXOS', 'Anexos', 'ANEXOI', 'AnexoI', 'anexo']:
            a = acha(lambda _: [f'Resolucao{n}{yy}{nm}.pdf', f'resolucao{n}{yy}{nm}.pdf'], [yy], [b], (suf,))
            if a: extrai(a, pasta, nm); r['anexos'].append(nm); break
    res[n] = r; log(n, r)
json.dump(res, open('saida/resumo.json', 'w'), indent=1)
