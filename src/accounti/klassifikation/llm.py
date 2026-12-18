"""LLM-Klassifikationsstufe über LiteLLM (Claude default / Ollama)."""

from __future__ import annotations

import json
import re

from litellm import completion

from accounti.einstellungen.leser import geheimnis
from accounti.models import Klassifikationsergebnis, Transaktion

_IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b")
_ZAHLENFOLGE = re.compile(r"\b\d{6,}\b")


def maskiere_pii(text: str) -> str:
    """Entfernt IBANs und lange Zahlenfolgen, bevor Text an ein LLM geht."""
    text = _IBAN.sub("[IBAN]", text)
    text = _ZAHLENFOLGE.sub("[NR]", text)
    return text


_PROMPT = """Du bist Buchhaltungs-Assistent für SKR03 (Deutschland).
Kontiere diese Bankbuchung. Antworte NUR mit JSON:
{{"soll_konto","haben_konto","steuer_schluessel","buchungstext","confidence","begruendung"}}
Betrag: {betrag} EUR
Verwendungszweck: {zweck}
Empfänger: {empfaenger}"""


class LLMEngine:
    """Stufe 2 — LLM-basierte Kontierung für unbekannte Transaktionen."""

    def __init__(
        self,
        model: str = "anthropic/claude-sonnet-4-20250514",
        confidence_schwelle: float = 0.85,
        api_key: str | None = None,
    ) -> None:
        """``model`` und ``api_key`` aus ``llm`` (``klassifikation.einstellungen``);
        ohne Schlüssel liest litellm ihn aus der Umgebung."""
        self.model = model
        self.confidence_schwelle = confidence_schwelle
        # Vorrang (D8): Wert im Modell, sonst das Geheimnis ``llm.api_key``
        self._api_key = api_key or geheimnis("llm.api_key")

    def klassifiziere(self, transaktion: Transaktion) -> Klassifikationsergebnis | None:
        prompt = _PROMPT.format(
            betrag=transaktion.betrag,
            zweck=maskiere_pii(transaktion.verwendungszweck),
            empfaenger=maskiere_pii(transaktion.gegenkonto_name or ""),
        )
        try:
            zusatz = {"api_key": self._api_key} if self._api_key else {}
            antwort = completion(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                **zusatz,
            )
            inhalt = antwort["choices"][0]["message"]["content"]
            daten = json.loads(inhalt)
        except Exception:
            return None

        return Klassifikationsergebnis(
            transaktion_id=transaktion.id,
            soll_konto=str(daten["soll_konto"]),
            haben_konto=str(daten["haben_konto"]),
            steuer_schluessel=daten.get("steuer_schluessel"),
            buchungstext=daten.get("buchungstext", transaktion.verwendungszweck[:60]),
            confidence=float(daten.get("confidence", 0.0)),
            begruendung=str(daten.get("begruendung", "")),
            quelle="llm",
            modell=self.model,
        )
