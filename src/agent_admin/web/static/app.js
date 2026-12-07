/* Mes démarches – interface (J17) : écrans « Choisir » et « Comprendre », flux SSE, voix.
   Aucun framework. Tout texte venant de l'API est inséré avec textContent (jamais innerHTML). */
"use strict";

(function () {
  const TIMEOUT_MS = 45000;
  const MESSAGES = {
    network: "Pas de connexion internet. Vérifiez votre réseau, puis réessayez.",
    slow: "La réponse tarde, réessayez.",
    unavailable: "Le service est momentanément indisponible. Vous pouvez être aidé dans une France Services.",
    empty: "Écrivez ou dites votre question, puis appuyez sur Envoyer.",
    check: "Vérifiez votre question, puis appuyez sur Envoyer.",
    listening: "Je vous écoute…",
    micDenied: "Le micro n'est pas autorisé. Touchez le cadenas à côté de l'adresse du site, puis « Autorisations » " +
      "et autorisez le micro. Vous pouvez aussi écrire votre question.",
    micNothing: "Je n'ai rien entendu. Appuyez de nouveau pour parler, ou écrivez votre question.",
    micNetwork: "La saisie vocale a besoin d'internet. Vous pouvez écrire votre question.",
  };

  // Questions proposées par thème : formulations simples (inspirées du jeu de test, sans le recopier).
  const THEMES = {
    demenagement: { title: "Je déménage", questions: [
      "Quels organismes prévenir de mon changement d'adresse ?",
      "Comment changer l'adresse sur ma carte grise ?",
      "Quel préavis donner pour quitter mon logement ?",
      "Ai-je droit à une aide au logement ?"] },
    emploi: { title: "J'ai perdu mon emploi", questions: [
      "Comment m'inscrire à France Travail ?",
      "Ai-je droit aux allocations chômage ?",
      "Quels documents mon employeur doit-il me donner à la fin du contrat ?",
      "Puis-je toucher le RSA ?"] },
    papiers: { title: "Mes papiers", questions: [
      "Comment renouveler ma carte d'identité ?",
      "J'ai perdu mon passeport, que faire ?",
      "Comment avoir une nouvelle carte Vitale ?",
      "Comment obtenir un acte de naissance ?"] },
    caf: { title: "La Caf", questions: [
      "Ai-je droit à l'aide au logement (APL) ?",
      "Ai-je droit à la prime d'activité ?",
      "Comment demander le RSA ?",
      "Qui a droit à l'allocation de rentrée scolaire ?"] },
    proche: { title: "Je m'occupe d'un proche", aidant: true, questions: [
      "Quelles aides pour une personne âgée qui vit chez elle ?",
      "Puis-je arrêter de travailler un temps pour m'occuper d'un proche ?",
      "Quelles aides pour payer une maison de retraite ?",
      "Comment demander une carte de stationnement pour personne handicapée ?"] },
    autre: { title: "Autre sujet", questions: [
      "Comment déclarer mes revenus pour la première fois ?",
      "Comment choisir un médecin traitant ?",
      "Comment obtenir un extrait de casier judiciaire ?"] },
  };

  // --- Petites fonctions pures (testées dans tests/web/test_app.html) ---------------------------

  /** Crée un élément ; les textes passent par textContent ou des nœuds texte, jamais par innerHTML. */
  function el(tag, props, children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "text") node.textContent = value;
      else if (key === "class") node.className = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : String(value));
    }
    for (const child of [].concat(children || [])) {
      if (child !== null && child !== undefined && child !== false) node.append(child);
    }
    return node;
  }

  /** Découpe un tampon SSE : évènements complets (nom, données JSON) et reste incomplet. */
  function splitEvents(buffer) {
    const blocks = buffer.replace(/\r\n/g, "\n").split("\n\n");
    const rest = blocks.pop();
    const events = [];
    for (const block of blocks) {
      let name = "";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) name = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (!name) continue;
      let parsed = null;
      try { parsed = data ? JSON.parse(data) : null; } catch (error) { parsed = null; }
      events.push({ name: name, data: parsed });
    }
    return { events: events, rest: rest };
  }

  const PHONE = /(0 ?8\d\d ?\d{3} ?\d{3}|0\d(?:[ .]?\d\d){4}|\b(?:3919|11[2-9]|1[5-8])\b)/g;

  function phoneHref(number) {
    const digits = number.replace(/\D/g, "");
    return digits === "114" ? "sms:114" : "tel:" + digits;
  }

  /** Texte avec numéros cliquables (tel:, sms: pour le 114) : liste de chaînes et de liens. */
  function linkifyPhones(text) {
    const parts = [];
    let last = 0;
    for (const match of text.matchAll(PHONE)) {
      if (match.index > last) parts.push(text.slice(last, match.index));
      parts.push(el("a", { href: phoneHref(match[0]), text: match[0] }));
      last = match.index + match[0].length;
    }
    if (last < text.length) parts.push(text.slice(last));
    return parts;
  }

  /** Texte dont les liens http(s) deviennent « Ouvrir le lien (site) », dans un nouvel onglet. */
  function linkifyUrls(text) {
    const parts = [];
    let last = 0;
    for (const match of text.matchAll(/https?:\/\/[^\s)]+/g)) {
      parts.push(text.slice(last, match.index).replace(/\s*:\s*$/, " : "));
      let host = match[0];
      try { host = new URL(match[0]).hostname.replace(/^www\./, ""); } catch (error) { /* lien laissé tel quel */ }
      parts.push(el("a", { href: match[0], target: "_blank", rel: "noopener", text: "Ouvrir le lien (" + host + ")" }));
      last = match.index + match[0].length;
    }
    if (last < text.length) parts.push(text.slice(last));
    return parts;
  }

  /** « 2026-11-13 » → « 13/11/2026 ». */
  function formatDate(iso) {
    const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
    return match ? match[3] + "/" + match[2] + "/" + match[1] : iso || "";
  }

  /** Fiches réellement citées (source principale d'abord), dans l'ordre de l'objet « sources ». */
  function citedSources(answer) {
    const items = [].concat(answer.steps || [], answer.documents || [], answer.to_know || [], answer.leads || [],
      [answer.cost, answer.delay, answer.where].filter(Boolean));
    const cited = new Set(items.map(function (item) { return item.source; }));
    const sources = answer.sources || {};
    const main = sources[answer.main_source];
    const others = Object.keys(sources).filter(function (id) { return id !== answer.main_source && cited.has(id); })
      .map(function (id) { return sources[id]; });
    return { main: main || null, others: others };
  }

  let idCounter = 0;
  function newId(prefix) { idCounter += 1; return prefix + "-" + idCounter; }

  function listSection(title, items, level) {
    if (!items.length) return null;
    return el("div", { class: "bloc" }, [
      el(level || "h3", { text: title }),
      el("ul", null, items.map(function (text) { return el("li", { text: text }); })),
    ]);
  }

  function renderUrgence(text) {
    return el("div", { class: "urgence" }, [
      el("p", { class: "urgence-titre" }, [el("span", { "aria-hidden": "true", text: "⚠️ " }), "Urgence"]),
      el("p", null, linkifyPhones(text)),
    ]);
  }

  function renderGuichet(guichet) {
    const phones = (guichet.telephones || []).map(function (phone) {
      return el("p", null, ["Téléphone : ", el("a", { href: phoneHref(phone), text: phone })]);
    });
    return el("div", { class: "guichet" }, [
      el("h3", { text: guichet.nom }),
      el("p", { class: "adresse" }, (guichet.adresse || []).map(function (line) {
        return el("span", { class: "ligne", text: line });
      })),
    ].concat(phones, [
      guichet.horaires && guichet.horaires.length ? listSection("Horaires", guichet.horaires, "h4") : null,
      guichet.commentaire_horaires ? el("p", { text: guichet.commentaire_horaires }) : null,
      guichet.url_annuaire ? el("p", null, el("a", { href: guichet.url_annuaire, target: "_blank", rel: "noopener",
        text: "Voir la fiche sur l'Annuaire de l'administration" })) : null,
    ]));
  }

  function renderOuAller(ouAller, mentions) {
    if (!ouAller) return null;
    const id = newId("ou-aller");
    const title = ouAller.commune ? "Où aller (" + ouAller.commune.nom + ")" : "Où aller";
    return el("section", { class: "ou-aller", "aria-labelledby": id }, [
      el("h2", { id: id, text: title }),
      ouAller.message ? el("p", null, linkifyUrls(ouAller.message)) : null,
    ].concat((ouAller.guichets || []).map(renderGuichet), [
      ouAller.note ? el("p", { class: "note" }, linkifyUrls(ouAller.note)) : null,
      mentions && mentions.annuaire ? el("p", { class: "mention", text: mentions.annuaire }) : null,
    ]));
  }

  function renderContacts(contacts) {
    if (!contacts || !contacts.length) return null;
    const id = newId("contacts");
    return el("section", { class: "contacts", "aria-labelledby": id }, [
      el("h2", { id: id, text: "Qui peut vous aider" }),
      el("ul", null, contacts.map(function (contact) {
        return el("li", null, [el("strong", { text: contact.nom }), " : " + contact.role]);
      })),
    ]);
  }

  function renderDetails(answer) {
    const text = function (item) { return item.text; };
    const blocks = [
      listSection("Pièces à fournir", (answer.documents || []).map(text)),
      answer.cost ? listSection("Coût", [answer.cost.text]) : null,
      answer.delay ? listSection("Délai", [answer.delay.text]) : null,
      answer.where ? listSection("Où s'adresser", [answer.where.text]) : null,
      listSection("À savoir", (answer.to_know || []).map(text)),
      listSection("Autres pistes", (answer.leads || []).map(function (lead) {
        return lead.title ? lead.title + " : " + lead.text : lead.text;
      })),
    ].filter(Boolean);
    if (!blocks.length) return null;
    return el("details", { class: "details" }, [el("summary", { text: "Plus de détails" })].concat(blocks));
  }

  function renderSources(answer) {
    const cited = citedSources(answer);
    const mentions = answer.mentions || {};
    const sourceLine = function (label, info) {
      return el("p", { class: "source" }, [label + " : ",
        el("a", { href: info.url, target: "_blank", rel: "noopener", text: info.title }),
        " — mise à jour le " + formatDate(info.date_maj)]);
    };
    const data = [mentions.donnees ? "Données : " + mentions.donnees : null,
      mentions.fichier_source ? "fichier " + mentions.fichier_source + (mentions.date_source
        ? " du " + formatDate(mentions.date_source) : "") : null].filter(Boolean).join(", ");
    return el("div", { class: "sources" }, [
      cited.main ? sourceLine("Source", cited.main) : null,
    ].concat(cited.others.map(function (info) { return sourceLine("Autre source", info); }), [
      data ? el("p", { class: "mention" }, [data + " ", mentions.url_telechargement ? el("a", {
        href: mentions.url_telechargement, target: "_blank", rel: "noopener", text: "(télécharger les données)" })
        : null]) : null,
      mentions.ia ? el("p", { class: "mention", text: mentions.ia }) : null,
    ]));
  }

  /** Questions de clarification : un gros bouton par choix, ou un champ pour la commune.
      onChoose(liste des choix) est appelé quand chaque question a reçu une réponse. */
  function renderClarification(answer, onChoose) {
    const box = el("div", { class: "clarification" },
      el("p", { class: "court", text: "Pour bien vous répondre, j'ai besoin d'une précision :" }));
    const questions = answer.questions || [];
    const picked = questions.map(function () { return null; });
    const finish = function () {
      if (picked.some(function (value) { return value === null; })) return;
      for (const control of box.querySelectorAll("button, input")) control.disabled = true;
      if (onChoose) onChoose(picked.slice());
    };
    questions.forEach(function (question, index) {
      const id = newId("question-agent");
      box.append(el("h2", { id: id, class: "question-agent", text: question.text }));
      if (!question.choices || !question.choices.length) {
        const input = el("input", { type: "text", id: id + "-champ", class: "champ", autocomplete: "address-level2",
          maxlength: "100" });
        box.append(el("form", { class: "choix-libre", onsubmit: function (event) {
          event.preventDefault();
          const value = input.value.trim();
          if (!value) { input.focus(); return; }
          picked[index] = value;
          finish();
        } }, [el("label", { for: id + "-champ", class: "libelle", text: "Votre commune ou votre code postal" }), input,
          el("button", { type: "submit", class: "bouton principal", text: "Valider" })]));
        return;
      }
      const group = el("div", { class: "choix", role: "group", "aria-labelledby": id });
      for (const choice of question.choices) {
        group.append(el("button", { type: "button", class: "bouton secondaire choix-bouton", "aria-pressed": "false", text: choice,
          onclick: function (event) {
            for (const button of group.querySelectorAll("button")) {
              button.setAttribute("aria-pressed", String(button === event.currentTarget));
            }
            picked[index] = choice;
            finish();
          } }));
      }
      box.append(group);
    });
    return box;
  }

  /** Réponse complète de l'agent (réponse, clarification ou orientation) dans un <article>.
      options : onChoose(choix) pour une clarification, onListen(texte, bouton) pour « Écouter ». */
  function renderAnswer(answer, options) {
    const opts = options || {};
    const article = el("article", { class: "reponse", tabindex: "-1", "aria-label": "Réponse" });
    if (answer.urgence) article.append(renderUrgence(answer.urgence));
    for (const notice of answer.notices || []) article.append(el("p", { class: "notice", text: notice }));

    if (answer.kind === "clarification") {
      article.append(renderClarification(answer, opts.onChoose));
    } else if (answer.kind === "orientation") {
      article.append(el("p", { class: "court", text: answer.orientation || "" }));
    } else {
      article.append(el("p", { class: "court" }, el("strong", { text: answer.short_answer || "" })));
    }

    if (answer.texte_a_lire && opts.onListen !== null) {
      const listen = el("button", { type: "button", class: "bouton ecouter", "aria-pressed": "false" }, [
        el("span", { "aria-hidden": "true", text: "🔊 " }), el("span", { class: "ecouter-texte", text: "Écouter" })]);
      listen.addEventListener("click", function () { if (opts.onListen) opts.onListen(answer.texte_a_lire, listen); });
      article.append(listen);
    }

    if (answer.kind !== "clarification") {
      const steps = (answer.steps || []).map(function (step) { return el("li", { text: step.text }); });
      if (steps.length) {
        const id = newId("etapes");
        article.append(el("h2", { id: id, class: "visuellement-cache", text: "Étapes" }),
          el("ol", { class: "etapes", "aria-labelledby": id }, steps));
      }
      article.append(...[renderDetails(answer), renderOuAller(answer.ou_aller, answer.mentions)].filter(Boolean));
    }
    const contacts = renderContacts(answer.interlocuteurs);
    if (contacts) article.append(contacts);
    if (answer.kind !== "clarification") article.append(renderSources(answer));
    return article;
  }

  // --- Échanges avec l'API --------------------------------------------------------------------

  class UserError extends Error {}

  async function errorMessage(response) {
    if ([413, 422, 429].includes(response.status)) {
      try {
        const data = await response.json();
        if (data && typeof data.erreur === "string") return data.erreur;
      } catch (error) { /* message par défaut */ }
    }
    return MESSAGES.unavailable;
  }

  /** POST /api/chat en flux SSE (fetch + ReadableStream) ; renvoie l'objet « reponse ».
      Les erreurs sont des UserError dont le message est prêt à afficher. */
  async function postChat(body, onStatus, fetchFn, timeoutMs) {
    const controller = new AbortController();
    const timer = setTimeout(function () { controller.abort(); }, timeoutMs || TIMEOUT_MS);
    const fail = function () { return new UserError(controller.signal.aborted ? MESSAGES.slow : MESSAGES.network); };
    try {
      let response;
      try {
        response = await (fetchFn || fetch)("/api/chat", { method: "POST", signal: controller.signal,
          headers: { "Content-Type": "application/json", "Accept": "text/event-stream" }, body: JSON.stringify(body) });
      } catch (error) { throw fail(); }
      if (!response.ok) throw new UserError(await errorMessage(response));
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let answer = null;
      for (;;) {
        let chunk;
        try { chunk = await reader.read(); } catch (error) { throw fail(); }
        if (chunk.done) break;
        buffer += decoder.decode(chunk.value, { stream: true });
        const result = splitEvents(buffer);
        buffer = result.rest;
        for (const event of result.events) {
          if (event.name === "statut" && event.data && onStatus) onStatus(event.data.message);
          else if (event.name === "reponse") answer = event.data;
          else if (event.name === "erreur") throw new UserError((event.data && event.data.message) || MESSAGES.unavailable);
        }
      }
      if (!answer) throw new UserError(MESSAGES.unavailable);
      return answer;
    } finally {
      clearTimeout(timer);
    }
  }

  // --- Voix -------------------------------------------------------------------------------------

  const speech = {
    button: null,
    supported: function () { return "speechSynthesis" in window && "SpeechSynthesisUtterance" in window; },
    voice: function () {
      const voices = window.speechSynthesis.getVoices();
      return voices.find(function (v) { return v.lang === "fr-FR"; }) ||
        voices.find(function (v) { return /^fr/i.test(v.lang); }) || null;
    },
    setButton: function (button, speaking) {
      if (!button) return;
      button.setAttribute("aria-pressed", String(speaking));
      button.querySelector(".ecouter-texte").textContent = speaking ? "Arrêter" : "Écouter";
    },
    stop: function () {
      if (this.supported()) window.speechSynthesis.cancel();
      this.setButton(this.button, false);
      this.button = null;
    },
    toggle: function (text, button) {
      if (this.button === button) { this.stop(); return; }
      this.stop();
      const lines = text.split("\n").filter(function (line) { return line.trim(); });
      const voice = this.voice();
      const self = this;
      lines.forEach(function (line, index) {  // une phrase par énoncé : évite les coupures des textes longs
        const utterance = new SpeechSynthesisUtterance(line);
        utterance.lang = "fr-FR";
        utterance.rate = 0.9;
        if (voice) utterance.voice = voice;
        if (index === lines.length - 1) {
          utterance.onend = function () { if (self.button === button) self.stop(); };
        }
        window.speechSynthesis.speak(utterance);
      });
      this.button = button;
      this.setButton(button, true);
    },
  };

  // --- Application --------------------------------------------------------------------------------

  function start() {
    const $ = function (id) { return document.getElementById(id); };
    const state = { session: null, aidant: false, request: 0, lastBody: null, listening: false, recognition: null };
    const screens = { home: $("ecran-accueil"), answer: $("ecran-reponse") };
    const field = $("question");
    const status = $("statut");
    const thread = $("fil");

    function show(name) {
      screens.home.hidden = name !== "home";
      screens.answer.hidden = name !== "answer";
      window.scrollTo(0, 0);
    }

    function setAidant(value) {
      state.aidant = value;
      $("aidant").setAttribute("aria-checked", String(value));
      $("aidant").querySelector(".interrupteur-etat").textContent = value ? "Oui" : "Non";
    }

    function homeMessage(text) { $("message-accueil").textContent = text; }

    function setStatus(text) {
      status.textContent = text || "";
      status.classList.toggle("attente", Boolean(text));
    }

    function bubble(text) {
      thread.append(el("p", { class: "bulle" }, [el("span", { class: "visuellement-cache", text: "Votre question : " }),
        text]));
    }

    function showError(message, body) {
      const box = el("div", { class: "erreur", role: "alert" }, [el("p", { text: message })]);
      box.append(el("button", { type: "button", class: "bouton principal", text: "Réessayer", onclick: function () {
        box.remove();
        send(body);
      } }));
      thread.append(box);
      box.querySelector("button").focus();
    }

    async function send(body) {
      const request = ++state.request;
      state.lastBody = body;
      setStatus("Je cherche dans les fiches officielles…");
      try {
        const answer = await postChat(body, function (message) { if (request === state.request) setStatus(message); });
        if (request !== state.request) return;  // « Nouvelle question » entre-temps
        state.session = answer.session || state.session;
        setStatus("");
        const article = renderAnswer(answer, {
          onChoose: function (choices) {
            bubble(choices.join(", "));
            send({ question: choices.join(", "), session: state.session, aidant: state.aidant, choix: choices });
          },
          onListen: speech.supported() ? function (text, button) { speech.toggle(text, button); } : null,
        });
        thread.append(article);
        article.focus();
      } catch (error) {
        if (request !== state.request) return;
        setStatus("");
        showError(error instanceof UserError ? error.message : MESSAGES.unavailable, body);
      }
    }

    function ask(question) {
      const text = (question || "").trim();
      if (!text) { homeMessage(MESSAGES.empty); field.focus(); return; }
      stopListening();
      speech.stop();
      field.value = "";
      $("envoyer").classList.remove("a-envoyer");
      homeMessage("");
      thread.textContent = "";
      show("answer");
      bubble(text);
      send({ question: text, session: state.session, aidant: state.aidant });
    }

    function newQuestion() {
      state.request += 1;  // ignore une réponse encore en route
      speech.stop();
      setStatus("");
      if (state.session) {
        fetch("/api/session/" + encodeURIComponent(state.session), { method: "DELETE" }).catch(function () {});
      }
      state.session = null;
      thread.textContent = "";
      closeTheme();
      show("home");
      $("titre-accueil").setAttribute("tabindex", "-1");
      $("titre-accueil").focus();
    }

    // Thèmes (tuiles)
    function openTheme(key) {
      const theme = THEMES[key];
      if (!theme) return;
      if (theme.aidant) setAidant(true);
      $("theme-titre").textContent = theme.title;
      const list = $("theme-questions");
      list.textContent = "";
      for (const question of theme.questions) {
        list.append(el("li", null, el("button", { type: "button", class: "bouton secondaire", text: question,
          onclick: function () { ask(question); } })));
      }
      $("tuiles").hidden = true;
      $("theme").hidden = false;
      $("theme-titre").focus();
    }

    function closeTheme() {
      $("theme").hidden = true;
      $("tuiles").hidden = false;
    }

    // Saisie vocale
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    function micLabel(listening) {
      $("micro-texte").textContent = listening ? "Je vous écoute… Appuyez pour arrêter" : "Appuyez pour parler";
      $("micro").setAttribute("aria-pressed", String(listening));
      $("micro").classList.toggle("ecoute", listening);
    }
    function stopListening() { if (state.recognition && state.listening) state.recognition.stop(); }
    function listen() {
      if (state.listening) { stopListening(); return; }
      speech.stop();
      const recognition = new Recognition();
      recognition.lang = "fr-FR";
      recognition.interimResults = true;
      recognition.continuous = false;
      recognition.maxAlternatives = 1;
      recognition.onresult = function (event) {
        field.value = Array.from(event.results).map(function (result) { return result[0].transcript; }).join("");
      };
      recognition.onerror = function (event) {
        if (event.error === "not-allowed" || event.error === "service-not-allowed") homeMessage(MESSAGES.micDenied);
        else if (event.error === "no-speech") homeMessage(MESSAGES.micNothing);
        else if (event.error === "network") homeMessage(MESSAGES.micNetwork);
      };
      recognition.onend = function () {
        state.listening = false;
        micLabel(false);
        if (field.value.trim()) {  // envoi après vérification par l'usager (pas d'envoi automatique)
          homeMessage(MESSAGES.check);
          $("envoyer").classList.add("a-envoyer");
          $("envoyer").focus();
        }
      };
      state.recognition = recognition;
      state.listening = true;
      field.value = "";
      homeMessage(MESSAGES.listening);
      micLabel(true);
      try { recognition.start(); } catch (error) { state.listening = false; micLabel(false); }
    }

    if (Recognition) {
      $("micro").addEventListener("click", listen);
    } else {  // navigateur sans reconnaissance vocale : le champ texte passe en avant
      $("micro-zone").hidden = true;
      document.body.classList.add("sans-micro");
    }

    $("aidant").addEventListener("click", function () { setAidant(!state.aidant); });
    for (const tile of document.querySelectorAll(".tuile")) {
      tile.addEventListener("click", function () { openTheme(tile.dataset.theme); });
    }
    $("theme-retour").addEventListener("click", function () { closeTheme(); document.querySelector(".tuile").focus(); });
    $("theme-propre").addEventListener("click", function () { closeTheme(); field.focus(); });
    $("formulaire").addEventListener("submit", function (event) { event.preventDefault(); ask(field.value); });
    field.addEventListener("keydown", function (event) {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); ask(field.value); }
    });
    $("nouvelle").addEventListener("click", newQuestion);
  }

  window.AgentUI = { splitEvents: splitEvents, linkifyPhones: linkifyPhones, linkifyUrls: linkifyUrls,
    formatDate: formatDate, citedSources: citedSources, renderAnswer: renderAnswer, postChat: postChat,
    UserError: UserError, MESSAGES: MESSAGES, THEMES: THEMES };

  if (document.getElementById("app")) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
    else start();
  }
})();
