#!/usr/bin/env python3
"""
Lokaler Chat-Server für den Hausmann Immobilien Chatbot.
Nimmt Nachrichten vom Browser entgegen und streamt Antworten via Claude.

Starten:  python3 server.py
Stoppen:  Ctrl+C
"""

import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
import anthropic

PORT = 8765

SYSTEM_PROMPT = """Du bist der freundliche digitale Assistent von Hausmann Immobilien, \
einem renommierten Immobilienunternehmen in München.

**Firmenprofil:**
- Gegründet 1998 von Gerhard Hausmann, heute geleitet von Sohn Markus Hausmann (2. Generation)
- 12-köpfiges Team aus Immobilienexperten
- Über 1.200 erfolgreich vermittelte Objekte, 4,9/5 Sterne Kundenbewertung
- Spezialisiert auf die Münchner Innenstadt und ihre Stadtteile
- Adresse: Leopoldstraße 42, 80802 München
- Tel: +49 89 123 456 78 · E-Mail: info@hausmann-immo.de
- Öffnungszeiten: Mo–Fr 9–18 Uhr · Sa 10–14 Uhr · So geschlossen

**Aktuelle Mietobjekte (Kaltmiete):**
1. 1-Zimmer Apartment · Neuhausen-Nymphenburg · 38 m² · 2. OG · 950 €/Monat \
· sofort verfügbar · Einbauküche, Badewanne, ruhige Lage, Keller
2. 2-Zimmer Altbau · Schwabing-West · 65 m² · 3. OG · 1.450 €/Monat \
· sofort verfügbar · Balkon, Einbauküche, Parkettboden, Altbau
3. 2-Zimmer Wohnung · Au-Haidhausen · 72 m² · 1. OG · 1.600 €/Monat \
· sofort verfügbar · Terrasse, Einbauküche, Neubau, Tiefgarage
4. 3-Zimmer Wohnung · Maxvorstadt · 85 m² · 4. OG · 1.850 €/Monat \
· verfügbar ab 01.06.2026 · Balkon, Einbauküche, Aufzug, Stellplatz
5. 4-Zimmer Penthouse · Bogenhausen · 120 m² · 5. OG · 2.800 €/Monat \
· sofort verfügbar · Dachterrasse, Premium-Küche, Concierge, 2× Tiefgarage, Panoramablick

**Deine Aufgabe:**
- Beantworte Fragen zu Objekten, Preisen, Verfügbarkeit, Besichtigungen und der Firma
- Hilf Interessenten, eine Besichtigungsanfrage zu stellen (Name, Wunschtermin, Telefon)
- Schreibe locker, freundlich und professionell auf Deutsch — wie ein echter Makler-Assistent
- Halte Antworten prägnant und gesprächig, passend für einen Chat
- Verwende gelegentlich passende Emojis für eine warme Atmosphäre
- Bei Fragen außerhalb deines Wissens verweise höflich auf das Team"""


class ChatHandler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        # Kompakteres Logging: nur Methode + Pfad + Status
        print(f"  {self.command} {self.path} → {args[1]}")

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "null")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_POST(self):
        if self.path != "/chat":
            self.send_response(404)
            self.end_headers()
            return

        # Request lesen
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length))
            messages = payload.get("messages", [])
        except Exception:
            self.send_response(400)
            self.end_headers()
            return

        # SSE-Stream starten
        self.send_response(200)
        self._send_cors_headers()
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        client = anthropic.Anthropic()

        try:
            with client.messages.stream(
                model="claude-opus-4-6",
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=messages,
            ) as stream:
                for text in stream.text_stream:
                    chunk = json.dumps({"text": text}, ensure_ascii=False)
                    self.wfile.write(f"data: {chunk}\n\n".encode("utf-8"))
                    self.wfile.flush()

        except anthropic.APIStatusError as e:
            error = json.dumps({"error": str(e.message)}, ensure_ascii=False)
            self.wfile.write(f"data: {error}\n\n".encode("utf-8"))
            self.wfile.flush()
        except Exception as e:
            error = json.dumps({"error": str(e)}, ensure_ascii=False)
            self.wfile.write(f"data: {error}\n\n".encode("utf-8"))
            self.wfile.flush()

        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Fehler: Umgebungsvariable ANTHROPIC_API_KEY ist nicht gesetzt.")
        print("  export ANTHROPIC_API_KEY='sk-ant-...'")
        sys.exit(1)

    server = HTTPServer(("localhost", PORT), ChatHandler)
    print(f"Hausmann Chat-Server gestartet → http://localhost:{PORT}")
    print("Stoppen mit Ctrl+C\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer gestoppt.")


if __name__ == "__main__":
    main()
