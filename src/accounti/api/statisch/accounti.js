/* accounti — Verhalten auf allen Seiten (Baustein 10c, Plan P1).
 *
 * - Fehlerhinweis: htmx tauscht 4xx/5xx außer 409/422 nicht ein — der Hinweis
 *   #netzhinweis (Texte rendert der Server) wird sichtbar. Inhalt, den eine Karte
 *   selbst nachlädt (.nachladen), meldet den Fehler in der Karte ([data-nicht-geladen]):
 *   Der nächste Abruf der Seite nähme den gemeinsamen Hinweis sofort wieder weg.
 * - aria-busy am Ziel, solange eine htmx-Anfrage läuft.
 * - Fokus auf das erste Element mit data-fokus: nach dem Laden (Fehlerliste) und nach
 *   jedem Austausch im neuen Inhalt — außer in Beispielen ([data-beispiel], /muster).
 * - Benutzermenü (<details>) schließen mit Esc und mit einem Klick daneben.
 * - Rückweg der Vorlieben (input[data-hier]: Benutzermenü, Tastenhilfe): beim Absenden
 *   die Seite, die der Browser jetzt zeigt — nach einer htmx-Navigation nicht mehr die,
 *   mit der das Formular kam (ohne ?erledigt=, die Meldung gilt einmal).
 *
 * Ohne Speicher im Browser, ohne Code-Auswertung, ohne HTML-Einsetzen (CSP).
 */
(function () {
  "use strict";

  function hinweis(status) {
    var box = document.getElementById("netzhinweis");
    if (!box) {
      return;
    }
    var allgemein = box.querySelector('[data-hinweis="allgemein"]');
    var beschaeftigt = box.querySelector('[data-hinweis="503"]');
    if (allgemein && beschaeftigt) {
      beschaeftigt.hidden = status !== 503;
      allgemein.hidden = status === 503;
    }
    box.hidden = false;
  }

  function nachladend(e) {
    var t = e.detail && e.detail.elt;
    return t && t.matches && t.matches(".nachladen") ? t : null;
  }

  // true: das Element meldet den Fehler selbst, der gemeinsame Hinweis entfällt
  function nichtGeladen(e) {
    var t = nachladend(e);
    var meldung = t && t.querySelector("[data-nicht-geladen]");
    if (!meldung) {
      return false;
    }
    for (var i = 0; i < t.children.length; i += 1) {
      t.children[i].hidden = t.children[i] !== meldung;
    }
    return true;
  }

  function ziel(e) {
    var t = e.detail && e.detail.target;
    return t && t.setAttribute ? t : null;
  }

  function fokus(wurzel) {
    var kandidaten = [];
    if (wurzel.matches && wurzel.matches("[data-fokus]")) {
      kandidaten.push(wurzel);
    }
    var innen = wurzel.querySelectorAll("[data-fokus]");
    for (var i = 0; i < innen.length; i += 1) {
      kandidaten.push(innen[i]);
    }
    for (var j = 0; j < kandidaten.length; j += 1) {
      if (!kandidaten[j].closest("[data-beispiel]")) {
        kandidaten[j].focus();
        return;
      }
    }
  }

  document.addEventListener("htmx:responseError", function (e) {
    var xhr = e.detail && e.detail.xhr;
    if (!nichtGeladen(e)) {
      hinweis(xhr ? xhr.status : 0);
    }
  });
  document.addEventListener("htmx:sendError", function (e) {
    if (!nichtGeladen(e)) {
      hinweis(0);
    }
  });
  document.addEventListener("htmx:beforeRequest", function (e) {
    var box = document.getElementById("netzhinweis");
    // ein Abruf, den niemand ausgelöst hat, räumt den Hinweis einer Aktion nicht weg
    if (box && !nachladend(e)) {
      box.hidden = true;
    }
    var t = ziel(e);
    if (t) {
      t.setAttribute("aria-busy", "true");
    }
  });
  document.addEventListener("htmx:afterRequest", function (e) {
    var t = ziel(e);
    if (t) {
      t.removeAttribute("aria-busy");
    }
  });
  document.addEventListener("htmx:afterSettle", function (e) {
    var t = e.detail && e.detail.elt;
    fokus(t && t.querySelectorAll ? t : document);
  });
  document.addEventListener("DOMContentLoaded", function () {
    fokus(document);
  });

  // Rückweg der Vorlieben: der Server-Wert gilt, solange htmx die Adresse nicht geändert
  // hat — eine Seite als Antwort auf ein POST steht unter dem Pfad des POST (GET → 405)
  var geladen = window.location.pathname + window.location.search;
  document.addEventListener(
    "submit",
    function (e) {
      var form = e.target;
      var feld = form && form.querySelector ? form.querySelector("input[data-hier]") : null;
      if (feld) {
        // sonst der Server-Wert, nicht ein früher hineingeschriebener (Runde 3); bei
        // type=hidden ändert .value auch das Attribut, darum vor dem ersten Schreiben merken
        if (!feld.hasAttribute("data-server")) {
          feld.setAttribute("data-server", feld.value);
        }
        var hier = window.location.pathname + window.location.search;
        var wert = hier !== geladen ? hier : feld.getAttribute("data-server");
        var ziel = new URL(wert, window.location.origin);
        ziel.searchParams.delete("erledigt");
        var rest = ziel.searchParams.toString();
        feld.value = ziel.pathname + (rest ? "?" + rest : "");
      }
    },
    true
  );

  function offenesMenue() {
    return document.querySelector("details.benutzermenue[open]");
  }

  document.addEventListener("keydown", function (e) {
    var menue = offenesMenue();
    if (menue && e.key === "Escape") {
      menue.open = false;
      var ausloeser = menue.querySelector("summary");
      if (ausloeser) {
        ausloeser.focus();
      }
    }
  });
  document.addEventListener("click", function (e) {
    var menue = offenesMenue();
    if (menue && !menue.contains(e.target)) {
      menue.open = false;
    }
  });
})();
