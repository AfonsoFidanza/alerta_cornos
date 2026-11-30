"""Vigia páginas de preços/campanhas e envia notificações via ntfy quando algo muda."""
import json
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

import requests
import yaml
from bs4 import BeautifulSoup

BASE = Path(__file__).parent
ESTADO = BASE / "estado.json"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC")
NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
# Só guarda linhas que pareçam preços ou campanhas (reduz alarmes falsos)
PADRAO = (r"€|%|promo|campanha|desconto|oferta|gr[aá]tis|pre[cç]o|tarif|kwh|mbps|gb"
          r"|excedente|autoconsumo|pain[eé]is solares")
_PW = {}  # browser partilhado (só arranca se for preciso)


def _browser():
    if "b" not in _PW:
        from playwright.sync_api import sync_playwright
        _PW["p"] = sync_playwright().start()
        _PW["b"] = _PW["p"].chromium.launch()
    return _PW["b"]


def html_browser(url: str) -> str:
    page = _browser().new_page(locale="pt-PT", user_agent=UA)
    try:
        page.goto(url, wait_until="networkidle", timeout=60000)
        return page.content()
    finally:
        page.close()


def html_simples(url: str) -> requests.Response:
    r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "pt-PT,pt;q=0.9"}, timeout=30)
    r.raise_for_status()
    return r


def filtrar(texto: str, padrao: str) -> list[str]:
    out = []
    for linha in texto.splitlines():
        linha = " ".join(linha.split())
        if linha and len(linha) < 300 and re.search(padrao, linha, re.I):
            out.append(linha)
    return list(dict.fromkeys(out))


def ler(f: dict) -> list[str]:
    url, padrao, seletor, js = f["url"], f.get("padrao", PADRAO), f.get("seletor"), f.get("js")
    if url.lower().endswith(".pdf"):
        import io
        from pypdf import PdfReader
        pdf = PdfReader(io.BytesIO(html_simples(url).content))
        return filtrar("\n".join(p.extract_text() or "" for p in pdf.pages), padrao)
    erro = None
    if js is not True:  # 1.º tenta o pedido simples (rápido)
        try:
            linhas = extrair(html_simples(url).text, seletor, padrao)
            if linhas or js is False:
                return linhas
        except Exception as e:
            erro = e
            if js is False:
                raise
    try:  # 2.º abre num browser (páginas feitas em JavaScript)
        return extrair(html_browser(url), seletor, padrao)
    except Exception:
        if erro:
            raise erro
        raise


def extrair(html: str, seletor: str | None, padrao: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "svg", "header", "footer"]):
        t.decompose()
    blocos = soup.select(seletor) if seletor else [soup.body or soup]
    return filtrar("\n".join(b.get_text("\n") for b in blocos), padrao)


def notificar(titulo: str, mensagem: str, url: str | None = None, prioridade: int = 3) -> None:
    print(f"\n[AVISO] {titulo}\n{mensagem}\n")
    if not NTFY_TOPIC:
        return
    dados = {"topic": NTFY_TOPIC, "title": titulo, "message": mensagem[:3500],
             "priority": prioridade, "tags": ["bell"]}
    if url:
        dados["click"] = url
    try:
        requests.post(NTFY_SERVER, json=dados, timeout=15)
    except requests.RequestException as e:
        print(f"Falha a enviar notificação: {e}")


def main() -> None:
    fontes = yaml.safe_load((BASE / "fontes.yaml").read_text("utf-8"))["fontes"]
    estado = json.loads(ESTADO.read_text("utf-8")) if ESTADO.exists() else {}

    ok, falhas, alteracoes = 0, [], []
    for f in fontes:
        nome, url = f["nome"], f["url"]
        info = estado.setdefault(nome, {})
        try:
            linhas = ler(f)
            if not linhas:
                raise ValueError("nenhum preço/campanha encontrado na página")
        except Exception as e:
            info["falhas"] = info.get("falhas", 0) + 1
            print(f"✗ {nome}: {e}")
            falhas.append(nome)
            if info["falhas"] == 3:  # avisa uma vez, ao fim de 3 falhas seguidas
                notificar(f"⚠️ Não consigo ler: {nome}", f"{e}"[:300] + "\nVerifica o URL em fontes.yaml.", url, 2)
            continue

        ok += 1
        anterior = info.get("linhas")
        estado[nome] = {"linhas": linhas, "falhas": 0}
        if anterior is None:
            print(f"• {nome}: primeira leitura guardada ({len(linhas)} linhas)")
            continue

        ant, nov = set(anterior), set(linhas)
        novas = [l for l in linhas if l not in ant]
        saiu = [l for l in anterior if l not in nov]
        if not (novas or saiu):
            print(f"✓ {nome}: sem alterações")
            continue

        partes = [f"➕ {l}" for l in novas[:8]] + [f"➖ {l}" for l in saiu[:5]]
        extra = len(novas) + len(saiu) - len(partes)
        if extra > 0:
            partes.append(f"… e mais {extra} alterações")
        alteracoes.append(nome)
        notificar(f"🔔 {f.get('categoria', '')} · {nome}".strip(" ·"), "\n".join(partes), url, 4)

    # Resumo: todos os dias às 9h (Lisboa) e sempre que corres à mão — prova que está viva
    agora = datetime.now(ZoneInfo("Europe/Lisbon"))
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" or agora.hour == 9:
        msg = f"{ok} de {len(fontes)} páginas lidas com sucesso.\n"
        msg += f"Alterações nesta verificação: {len(alteracoes)}" + (f" ({', '.join(alteracoes)})" if alteracoes else "") + "\n"
        if falhas:
            msg += f"Não consegui ler: {', '.join(falhas)}"
        notificar(f"✅ Vigia de preços a funcionar · {agora:%d/%m %H:%M}", msg, None, 2)

    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), "utf-8")
    if "b" in _PW:
        _PW["b"].close()
        _PW["p"].stop()


if __name__ == "__main__":
    main()
