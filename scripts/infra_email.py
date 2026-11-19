#!/usr/bin/env python3
"""Mail INFRA quando nessun actor Apify ha prodotto dati.

Legge i guasti annotati da registra_guasto() in /tmp/apify_guasti.jsonl e
mette la causa nell'oggetto, insieme a cosa fare: un token rifiutato e un
actor vuoto sono guasti diversi con rimedi diversi, e con la vecchia mail
("Apify failure" in ogni caso) per distinguerli serviva un'indagine.

Uso: python3 scripts/infra_email.py <url del run>
"""
import html
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

GUASTI = Path("/tmp/apify_guasti.jsonl")

# In ordine di priorità: se un actor ha il token rifiutato e l'altro è vuoto,
# conta il token, perché è l'unico guasto che richiede un intervento.
CAUSE = {
    "token": (
        "token Apify non valido",
        "Apify rifiuta il token. Apri l'account Apify personale, copia il token "
        "(Settings → API &amp; Integrations) e aggiornalo con "
        "<code>gh secret set APIFY_TOKEN -R adrianolionetti-arch/casa-milano</code>.",
    ),
    "crediti": (
        "crediti Apify esauriti",
        "Il piano gratuito ha 5 $ al mese. Aspetta il rinnovo mensile oppure "
        "passa a un piano a pagamento dalla console Apify.",
    ),
    "actor": (
        "nessun annuncio dagli actor",
        "Gli actor hanno risposto ma senza annunci: di solito è un blocco "
        "temporaneo di immobiliare.it e si risolve da solo. Preoccupati solo "
        "se si ripete per più giorni di fila.",
    ),
    "rete": (
        "Apify irraggiungibile",
        "Errore di rete verso Apify: quasi sempre passeggero. Se si ripete, "
        "controlla lo stato del servizio su status.apify.com.",
    ),
}


def main() -> int:
    run_url = sys.argv[1] if len(sys.argv) > 1 else ""
    guasti = []
    if GUASTI.exists():
        for riga in GUASTI.read_text(encoding="utf-8").splitlines():
            try:
                guasti.append(json.loads(riga))
            except json.JSONDecodeError:
                pass

    cause = {g.get("causa") for g in guasti}
    principale = next((c for c in CAUSE if c in cause), None)
    if principale:
        motivo, cosa_fare = CAUSE[principale]
    else:
        motivo, cosa_fare = "causa sconosciuta", "Nessun dettaglio registrato: guarda il log del run."

    righe = "".join(
        f"<li><b>{html.escape(g.get('actor', '?'))}</b>: {html.escape(g.get('causa', '?'))}"
        f" (HTTP {g.get('http') or '—'}{', ' + html.escape(g['tipo']) if g.get('tipo') else ''})"
        f"{' — ' + html.escape(g['dettaglio']) if g.get('dettaglio') else ''}</li>"
        for g in guasti
    )
    corpo = (
        f"<h2>🏠 [INFRA] Casa Milano — {html.escape(motivo)}</h2>"
        f"<p>Sessione {date.today().isoformat()} saltata.</p>"
        f"<p><b>Cosa fare:</b> {cosa_fare}</p>"
        + (f"<ul>{righe}</ul>" if righe else "")
        + (f'<p><a href="{html.escape(run_url)}">Log del run</a></p>' if run_url else "")
    )
    Path("/tmp/infra_body.html").write_text(corpo, encoding="utf-8")
    oggetto = f"🏠 [INFRA] Casa Milano — {motivo}"
    print(oggetto)
    return subprocess.call([sys.executable, "scripts/send_email.py", oggetto, "/tmp/infra_body.html"])


if __name__ == "__main__":
    sys.exit(main())
