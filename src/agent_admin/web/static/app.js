/* Mes démarches – interface (J17-J19) : écrans « Choisir », « Comprendre » et « Agir » (checklist, partage, PDF),
   flux SSE, voix, historique local et hors-ligne.
   Aucun framework. Tout texte venant de l'API est inséré avec textContent (jamais innerHTML). */
"use strict";

(function () {
  const TIMEOUT_MS = 45000;
  const WAKE_MS = 8000;  // J25 : sans réponse du serveur après 8 s, « Le service démarre »
  const MESSAGES = {
    waking: "Le service démarre, quelques secondes…",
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

  // --- Écran 3 : checklist, partage, itinéraire (J18) -------------------------------------------

  const SHARE_MAX = 1000;
  const IA_LINE = "Réponse d'une IA, à vérifier sur la fiche officielle.";

  /** Vrai si la réponse a de quoi faire une checklist (au moins une étape ou une pièce). */
  function hasChecklist(answer) {
    return Boolean(answer) && answer.kind === "reponse" &&
      ((answer.steps || []).length > 0 || (answer.documents || []).length > 0);
  }

  /** État des cases : { steps: [false…], documents: [false…] } (en mémoire seulement). */
  function emptyChecks(answer) {
    const none = function () { return false; };
    return { steps: (answer.steps || []).map(none), documents: (answer.documents || []).map(none) };
  }

  function mainSource(answer) {
    return (answer.sources || {})[answer.main_source] || null;
  }

  /** Lien « Itinéraire » : geo: (appli de cartes Android) ; position = [longitude, latitude].
      Sans position : recherche OpenStreetMap sur l'adresse. */
  function itineraryHref(guichet) {
    const pos = guichet.position;
    if (Array.isArray(pos) && pos.length === 2 && isFinite(pos[0]) && isFinite(pos[1])) {
      const point = pos[1] + "," + pos[0];
      const label = encodeURIComponent(guichet.nom || "").replace(/\(/g, "%28").replace(/\)/g, "%29");
      return "geo:" + point + "?q=" + point + "(" + label + ")";
    }
    const address = [guichet.nom].concat(guichet.adresse || []).filter(Boolean).join(", ");
    return "https://www.openstreetmap.org/search?query=" + encodeURIComponent(address);
  }

  /** « Où aller » en une ligne : nom, adresse – téléphone (premier guichet). */
  function whereLine(answer) {
    const guichet = answer.ou_aller && (answer.ou_aller.guichets || [])[0];
    if (guichet) {
      const phone = (guichet.telephones || [])[0];
      return "Où aller : " + [guichet.nom].concat(guichet.adresse || []).filter(Boolean).join(", ") +
        (phone ? " – " + phone : "");
    }
    return answer.where && answer.where.text ? "Où s'adresser : " + answer.where.text : null;
  }

  /** Texte brut à partager (SMS, WhatsApp, mail). Jamais la question posée : seulement le titre de la fiche.
      checked : état des cases (facultatif). Au-delà de 1 000 caractères, les pièces sont remplacées par
      « Détails sur la fiche », puis les dernières étapes sont retirées. */
  function checklistText(answer, checked) {
    const state = checked || emptyChecks(answer);
    const box = function (list, index) { return list && list[index] ? "☑ " : "☐ "; };
    const source = mainSource(answer);
    const head = ["Ma démarche : " + (source ? source.title : answer.short_answer || "")];
    let steps = (answer.steps || []).map(function (step, index) {
      return box(state.steps, index) + (index + 1) + ". " + step.text;
    });
    const docs = (answer.documents || []).map(function (doc, index) { return box(state.documents, index) + doc.text; });
    const where = whereLine(answer);
    const tail = [where,
      source ? "Source : " + source.url + (source.date_maj ? " (mise à jour le " + formatDate(source.date_maj) + ")" : "")
        : null,
      IA_LINE].filter(Boolean);
    const assemble = function (withDocs, cut) {
      return head.concat(steps.length ? ["À faire :"].concat(steps) : [],
        withDocs && docs.length ? ["Pièces :"].concat(docs) : [], cut ? ["Détails sur la fiche."] : [], tail).join("\n");
    };
    let text = assemble(true, false);
    if (text.length <= SHARE_MAX) return text;
    text = assemble(false, true);
    while (text.length > SHARE_MAX && steps.length > 1) {
      steps = steps.slice(0, -1);
      text = assemble(false, true);
    }
    return text;
  }

  /** Liens de repli quand le menu de partage n'existe pas (PC, vieux navigateur). */
  function shareLinks(title, text) {
    return { sms: "sms:?body=" + encodeURIComponent(text),
      mail: "mailto:?subject=" + encodeURIComponent(title) + "&body=" + encodeURIComponent(text) };
  }

  function shareTitle(answer) {
    const source = mainSource(answer);
    return "Ma démarche : " + (source ? source.title : "Mes démarches");
  }

  function countLine(checked) {
    const all = checked.steps.concat(checked.documents);
    return all.filter(Boolean).length + " sur " + all.length + " faits";
  }

  function checkList(items, list, prefix, numbered, onChange) {
    return el("ul", { class: "cases" }, items.map(function (item, index) {
      const id = newId(prefix);
      const input = el("input", { type: "checkbox", id: id, checked: list[index] || false, onchange: function () {
        list[index] = input.checked;
        onChange();
      } });
      return el("li", null, [input, el("label", { for: id, text: (numbered ? index + 1 + ". " : "") + item.text })]);
    }));
  }

  function section(title, children, className) {
    const id = newId("section");
    return el("section", { class: className || "bloc-checklist", "aria-labelledby": id },
      [el("h2", { id: id, text: title })].concat(children));
  }

  function renderPlaces(answer) {
    const guichets = (answer.ou_aller && answer.ou_aller.guichets) || [];
    if (!guichets.length) {
      return answer.where && answer.where.text
        ? el("p", { class: "ou-sadresser", text: "Où s'adresser : " + answer.where.text }) : null;
    }
    return section("Où aller", guichets.map(function (guichet) {
      const phone = (guichet.telephones || [])[0];
      const href = itineraryHref(guichet);
      const external = !href.startsWith("geo:");
      return el("div", { class: "guichet" }, [
        el("h3", { text: guichet.nom }),
        el("p", { class: "adresse" }, (guichet.adresse || []).map(function (line) {
          return el("span", { class: "ligne", text: line });
        })),
        guichet.horaires && guichet.horaires.length ? listSection("Horaires", guichet.horaires, "h4") : null,
        phone ? el("p", { class: "imprime-seulement", text: "Téléphone : " + phone }) : null,
        el("div", { class: "boutons-lieu" }, [
          phone ? el("a", { class: "bouton principal", href: phoneHref(phone), "aria-label": "Appeler " + guichet.nom },
            [el("span", { "aria-hidden": "true", text: "📞 " }), "Appeler"]) : null,
          el("a", { class: "bouton secondaire", href: href, target: external ? "_blank" : null,
            rel: external ? "noopener" : null, "aria-label": "Itinéraire vers " + guichet.nom },
          [el("span", { "aria-hidden": "true", text: "🗺️ " }), "Itinéraire"]),
        ]),
      ]);
    }), "bloc-checklist ou-aller");
  }

  /** Contenu de l'écran 3 (le titre h1 et les boutons sont dans index.html).
      checked est modifié à chaque case cochée ; options : question (rappel affiché, jamais imprimé), today (Date),
      onChange(checked) appelé à chaque case (enregistrement dans l'historique). */
  function renderChecklist(answer, checked, options) {
    const opts = options || {};
    const source = mainSource(answer);
    const counter = el("p", { class: "compteur", "aria-live": "polite", text: countLine(checked) });
    const update = function () {
      counter.textContent = countLine(checked);
      if (opts.onChange) opts.onChange(checked);
    };
    const today = opts.today || new Date();
    const pad = function (n) { return String(n).padStart(2, "0"); };
    const facts = [answer.cost ? "Coût : " + answer.cost.text : null,
      answer.delay ? "Délai : " + answer.delay.text : null].filter(Boolean);
    return el("div", { class: "checklist" }, [
      el("p", { class: "imprime-seulement entete-impression", text: "Mes démarches – ma checklist, le " +
        pad(today.getDate()) + "/" + pad(today.getMonth() + 1) + "/" + today.getFullYear() }),
      opts.question ? el("p", { class: "rappel-question" }, [el("span", { class: "visuellement-cache",
        text: "Votre question : " }), opts.question]) : null,
      source ? el("p", { class: "fiche-titre" }, el("strong", { text: source.title })) : null,
      counter,
      (answer.steps || []).length ? section("Les étapes",
        checkList(answer.steps, checked.steps, "etape", true, update)) : null,
      (answer.documents || []).length ? section("Les pièces à préparer",
        checkList(answer.documents, checked.documents, "piece", false, update)) : null,
      facts.length ? section("Bon à savoir", el("ul", null, facts.map(function (fact) {
        return el("li", { text: fact });
      }))) : null,
      renderPlaces(answer),
      renderSources(answer),
    ]);
  }

  // --- Historique local et hors-ligne (J19) -------------------------------------------------------
  // Seul endroit qui touche au stockage du navigateur : une clé, 10 réponses, 30 jours, rien vers le serveur.

  const HISTORY_KEY = "mes-demarches.historique.v1";
  const HISTORY_MAX = 10;
  const HISTORY_DAYS = 30;
  const DAY_MS = 24 * 60 * 60 * 1000;
  const OFFLINE_MESSAGE = "Pas de connexion. Vous pouvez relire vos dernières réponses.";

  /** Stockage du navigateur, ou null s'il est refusé (navigation privée stricte, réglages). */
  function browserStorage() {
    try { return window.localStorage; } catch (error) { return null; }
  }

  /** Réponses gardées : les « reponse » et les orientations qui donnent un contact ou un guichet. */
  function isStorable(answer) {
    if (!answer) return false;
    if (answer.kind === "reponse") return true;
    return answer.kind === "orientation" && ((answer.interlocuteurs || []).length > 0 ||
      ((answer.ou_aller && answer.ou_aller.guichets) || []).length > 0);
  }

  /** Cases cochées remises à la forme de la réponse (données anciennes ou abîmées). */
  function normalizeChecks(answer, checked) {
    const base = emptyChecks(answer);
    const source = checked || {};
    for (const key of ["steps", "documents"]) {
      base[key] = base[key].map(function (value, index) { return Boolean((source[key] || [])[index]); });
    }
    return base;
  }

  function entryTitle(answer) {
    const source = mainSource(answer);
    if (source) return source.title;
    return answer.kind === "orientation" ? "Où trouver de l'aide" : answer.short_answer || "Réponse";
  }

  /** « 2026-12-08T… » → « 08/12 ». */
  function shortDate(iso) { return formatDate(iso).slice(0, 5); }

  function historyNotice(iso) {
    return "Réponse du " + formatDate(iso) + " : les règles peuvent avoir changé, vérifiez la fiche officielle.";
  }

  /** Historique sur le téléphone. storage : stockage du navigateur (ou null) ; clock : () => millisecondes. */
  function createHistory(storage, clock) {
    const now = clock || Date.now;
    function write(entries) {
      if (!storage) return false;
      let kept = entries.slice();
      for (;;) {  // stockage plein : on retire les plus anciennes jusqu'à ce que ça tienne
        try {
          if (kept.length) storage.setItem(HISTORY_KEY, JSON.stringify(kept));
          else storage.removeItem(HISTORY_KEY);
          return true;
        } catch (error) {
          if (kept.length <= 1) return false;
          kept = kept.slice(0, -1);
        }
      }
    }
    function read() {
      if (!storage) return [];
      let entries;
      try { entries = JSON.parse(storage.getItem(HISTORY_KEY) || "[]"); } catch (error) { entries = []; }
      if (!Array.isArray(entries)) entries = [];
      const oldest = now() - HISTORY_DAYS * DAY_MS;
      const fresh = entries.filter(function (entry) {
        return entry && entry.id && entry.answer && Date.parse(entry.date) >= oldest;
      }).slice(0, HISTORY_MAX);
      if (fresh.length !== entries.length) write(fresh);
      return fresh;
    }
    return {
      list: read,
      get: function (id) { return read().find(function (entry) { return entry.id === id; }) || null; },
      /** Enregistre une réponse (sans l'identifiant de session) ; renvoie l'entrée, ou null. */
      add: function (answer, question, aidant, checked) {
        if (!isStorable(answer)) return null;
        const copy = Object.assign({}, answer);
        delete copy.session;
        const time = now();
        const entry = { id: time.toString(36) + "-" + Math.random().toString(36).slice(2, 8),
          date: new Date(time).toISOString(), question: question || "", aidant: Boolean(aidant), answer: copy,
          checked: normalizeChecks(answer, checked) };
        return write([entry].concat(read()).slice(0, HISTORY_MAX)) ? entry : null;
      },
      saveChecks: function (id, checked) {
        const entries = read();
        const entry = entries.find(function (item) { return item.id === id; });
        if (!entry) return false;
        entry.checked = normalizeChecks(entry.answer, checked);
        return write(entries);
      },
      /** Avis « Utile ? » donné pour cette réponse (un seul vote par réponse). */
      saveVote: function (id, value) {
        const entries = read();
        const entry = entries.find(function (item) { return item.id === id; });
        if (!entry) return false;
        entry.vote = Boolean(value);
        return write(entries);
      },
      remove: function (id) { return write(read().filter(function (entry) { return entry.id !== id; })); },
      clear: function () { return write([]); },
    };
  }

  /** Liste « Mes dernières réponses » : un bouton par entrée + « Supprimer ». */
  function renderHistoryList(entries, handlers) {
    const on = handlers || {};
    return entries.map(function (entry) {
      const title = entryTitle(entry.answer);
      const date = shortDate(entry.date);
      const count = hasChecklist(entry.answer) ? countLine(normalizeChecks(entry.answer, entry.checked)) : null;
      return el("li", { class: "entree" }, [
        el("button", { type: "button", class: "bouton secondaire entree-ouvrir",
          onclick: function () { if (on.onOpen) on.onOpen(entry); } }, [
          el("span", { class: "entree-titre", text: title }),
          el("span", { class: "entree-infos", text: date + (count ? " · " + count : "") }),
        ]),
        el("button", { type: "button", class: "bouton-icone", "aria-label": "Supprimer : " + title,
          onclick: function () { if (on.onRemove) on.onRemove(entry); } },
        el("span", { "aria-hidden": "true", text: "🗑" })),
      ]);
    });
  }

  /** Remplit (ou vide) la zone du bandeau hors-ligne. */
  function renderOffline(zone, offline) {
    zone.textContent = "";
    if (offline) zone.append(el("span", { "aria-hidden": "true", text: "📵 " }), OFFLINE_MESSAGE);
    zone.hidden = !offline;
  }

  // --- Retours des usagers : « Utile ? » et « Signaler une erreur » (J20) ------------------------
  // Jamais la question, la réponse ni la session : seulement le type de retour, la fiche et le contexte.

  const COMMENT_MAX = 300;
  const REPORT_CATEGORIES = [
    ["fausse", "Information fausse"], ["pas_ma_demarche", "Ce n'est pas ma démarche"], ["pas_clair", "Pas clair"],
    ["lien_telephone", "Lien ou téléphone qui ne marche pas"], ["autre", "Autre"],
  ];
  const FEEDBACK = {
    question: "Cette réponse vous a-t-elle aidé ?",
    thanks: "Merci pour votre avis.",
    already: "Vous avez déjà donné votre avis sur cette réponse.",
    offline: "Votre avis pourra être envoyé une fois connecté.",
    reportSent: "Merci, votre signalement a été envoyé. Il sera relu par une personne.",
    chooseProblem: "Choisissez le problème, puis appuyez sur Envoyer.",
    privacy: "N'écrivez ni nom, ni adresse, ni numéro de téléphone ou de dossier.",
    failed: "Votre avis n'a pas pu être envoyé. Réessayez plus tard.",
  };

  /** « Utile ? » sous les réponses et les orientations, jamais sous une clarification ou une erreur. */
  function canGiveFeedback(answer) {
    return Boolean(answer) && (answer.kind === "reponse" || answer.kind === "orientation");
  }

  /** Corps de POST /api/retour. fields : { utile } ou { categorie, commentaire } ; context : { aidant, historique }. */
  function feedbackPayload(answer, fields, context) {
    const ctx = context || {};
    const payload = fields.categorie
      ? { type: "signalement", categorie: fields.categorie }
      : { type: "utile", utile: Boolean(fields.utile) };
    const comment = (fields.commentaire || "").trim().slice(0, COMMENT_MAX);
    if (fields.categorie && comment) payload.commentaire = comment;
    if (/^[FN]\d{1,7}$/.test(answer.main_source || "")) payload.fiche = answer.main_source;
    payload.kind = answer.kind;
    payload.aidant = Boolean(ctx.aidant);
    payload.historique = Boolean(ctx.historique);
    return payload;
  }

  /** Envoie un retour ; lève une UserError dont le message est prêt à afficher. */
  async function postFeedback(payload, fetchFn) {
    let response;
    try {
      response = await (fetchFn || fetch)("/api/retour", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    } catch (error) {
      throw new UserError(MESSAGES.network);
    }
    if (response.status === 204 || response.ok) return true;
    let message = FEEDBACK.failed;
    try {
      const data = await response.json();
      if (data && typeof data.erreur === "string") message = data.erreur;
    } catch (error) { /* message par défaut */ }
    throw new UserError(message);
  }

  /** Formulaire « Signaler une erreur », dans la page. onSend(categorie, commentaire) → Promise. */
  function renderReportForm(onSend, onCancel) {
    const id = newId("signalement");
    const error = el("p", { class: "erreur-champ", role: "alert" });
    const counter = el("p", { id: id + "-compteur", class: "compteur-texte", text: "0 / " + COMMENT_MAX + " caractères" });
    const help = el("p", { id: id + "-aide", class: "aide", text: FEEDBACK.privacy });
    const privacy = el("p", { class: "aide lien" }, [el("a", { href: "donnees-personnelles.html", target: "_blank",
      rel: "noopener", text: "Vos données personnelles" })]);
    const textarea = el("textarea", { id: id + "-texte", rows: "3", maxlength: String(COMMENT_MAX),
      "aria-describedby": id + "-aide " + id + "-compteur" });
    textarea.addEventListener("input", function () {
      counter.textContent = textarea.value.length + " / " + COMMENT_MAX + " caractères";
    });
    const choices = REPORT_CATEGORIES.map(function (entry) {
      const radioId = id + "-" + entry[0];
      return el("div", { class: "choix-radio" }, [
        el("input", { type: "radio", name: id + "-categorie", id: radioId, value: entry[0] }),
        el("label", { for: radioId, text: entry[1] }),
      ]);
    });
    const send = el("button", { type: "submit", class: "bouton principal", text: "Envoyer" });
    const cancel = el("button", { type: "button", class: "bouton secondaire", text: "Annuler",
      onclick: function () { if (onCancel) onCancel(); } });
    const form = el("form", { class: "signalement", novalidate: true }, [
      el("fieldset", null, [el("legend", { text: "Quel est le problème ?" })].concat(choices)),
      el("label", { for: id + "-texte", class: "libelle", text: "Précisez si vous voulez (facultatif)" }),
      help, textarea, counter, privacy, error, send, cancel,
    ]);
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      const picked = form.querySelector("input[type=radio]:checked");
      if (!picked) {
        error.textContent = FEEDBACK.chooseProblem;
        form.querySelector("input[type=radio]").focus();
        return;
      }
      error.textContent = "";
      send.disabled = true;
      Promise.resolve(onSend(picked.value, textarea.value)).catch(function (failure) {
        error.textContent = failure instanceof UserError ? failure.message : FEEDBACK.failed;
        send.disabled = false;
      });
    });
    return form;
  }

  /** Bloc « Cette réponse vous a-t-elle aidé ? » + « Signaler une erreur ».
      options : send(payload) → Promise, onVote(bool), vote (déjà donné : true/false), context, offline. */
  function renderFeedback(answer, options) {
    const opts = options || {};
    const send = opts.send || postFeedback;
    const id = newId("avis");
    const status = el("p", { class: "avis-statut", role: "status" });
    const note = el("p", { class: "avis-note" });
    let voted = opts.vote === true || opts.vote === false;
    let online = !opts.offline;
    const buttons = [true, false].map(function (value) {
      return el("button", { type: "button", class: "bouton secondaire avis-bouton", "aria-pressed": "false",
        "data-utile": String(value) }, [el("span", { "aria-hidden": "true", text: value ? "👍 " : "👎 " }),
        value ? "Oui" : "Non"]);
    });
    const zone = el("div", { class: "signalement-zone" });
    const reportButton = el("button", { type: "button", class: "lien-bouton", text: "Signaler une erreur" });
    const box = el("section", { class: "avis", "aria-labelledby": id }, [
      el("p", { id: id, class: "avis-question", text: FEEDBACK.question }),
      el("div", { class: "avis-choix", role: "group", "aria-labelledby": id }, buttons),
      status, note, reportButton, zone,
    ]);

    function refresh() {
      for (const button of buttons) button.disabled = voted || !online;
      note.textContent = !voted && !online ? FEEDBACK.offline : "";
    }
    function openReport() {
      zone.textContent = "";
      reportButton.hidden = true;
      const form = renderReportForm(function (categorie, commentaire) {
        return send(feedbackPayload(answer, { categorie: categorie, commentaire: commentaire }, opts.context))
          .then(function () {
            zone.textContent = "";
            zone.append(el("p", { class: "avis-statut", role: "status", text: FEEDBACK.reportSent }));
          });
      }, function () {
        zone.textContent = "";
        reportButton.hidden = false;
        reportButton.focus();
      });
      zone.append(form);
      form.querySelector("input[type=radio]").focus();
    }
    buttons.forEach(function (button, index) {
      const value = index === 0;
      if (opts.vote === value) button.setAttribute("aria-pressed", "true");
      button.addEventListener("click", function () {
        if (voted) return;
        voted = true;
        refresh();
        button.setAttribute("aria-pressed", "true");
        send(feedbackPayload(answer, { utile: value }, opts.context)).then(function () {
          status.textContent = FEEDBACK.thanks;
          if (opts.onVote) opts.onVote(value);
          if (!value) openReport();  // « Non » : proposer tout de suite de dire ce qui ne va pas
        }, function (failure) {
          voted = false;
          button.setAttribute("aria-pressed", "false");
          refresh();
          status.textContent = failure instanceof UserError ? failure.message : FEEDBACK.failed;
        });
      });
    });
    reportButton.addEventListener("click", openReport);
    if (voted) status.textContent = FEEDBACK.already;
    box.majConnexion = function (isOnline) { online = isOnline; refresh(); };
    refresh();
    return box;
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
  async function postChat(body, onStatus, fetchFn, timeoutMs, wakeMs) {
    const controller = new AbortController();
    const abort = function () { controller.abort(); };
    let timer = setTimeout(abort, timeoutMs || TIMEOUT_MS);
    // J25 : serveur en veille (offre gratuite) : réveil d'environ 30 s, on le dit au lieu d'une erreur.
    const wake = setTimeout(function () { if (onStatus) onStatus(MESSAGES.waking); }, wakeMs || WAKE_MS);
    const fail = function () { return new UserError(controller.signal.aborted ? MESSAGES.slow : MESSAGES.network); };
    try {
      let response;
      try {
        response = await (fetchFn || fetch)("/api/chat", { method: "POST", signal: controller.signal,
          headers: { "Content-Type": "application/json", "Accept": "text/event-stream" }, body: JSON.stringify(body) });
      } catch (error) { throw fail(); }
      clearTimeout(wake);
      clearTimeout(timer);  // le serveur répond : le délai de 45 s repart pour la réponse elle-même
      timer = setTimeout(abort, timeoutMs || TIMEOUT_MS);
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
      clearTimeout(wake);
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
        utterance.onerror = function (event) {  // ex. voix absente hors connexion
          if (self.button !== button || (event && event.error === "interrupted") || (event && event.error === "canceled")) return;
          self.stop();
          if (self.onError) self.onError();
        };
        window.speechSynthesis.speak(utterance);
      });
      this.button = button;
      this.setButton(button, true);
    },
  };

  // --- Application --------------------------------------------------------------------------------

  function start() {
    const $ = function (id) { return document.getElementById(id); };
    const state = { session: null, aidant: false, request: 0, lastBody: null, listening: false, recognition: null,
      answer: null, checked: null, question: "", scroll: 0, printTitle: null, entryId: null, confirming: false };
    const saved = createHistory(browserStorage());  // historique sur ce téléphone seulement
    const screens = { home: $("ecran-accueil"), answer: $("ecran-reponse"), checklist: $("ecran-checklist") };
    const field = $("question");
    const status = $("statut");
    const thread = $("fil");

    function show(name, scroll) {
      for (const key of Object.keys(screens)) screens[key].hidden = key !== name;
      window.scrollTo(0, scroll || 0);
    }

    // Écran 3 : checklist (état des cases en mémoire JavaScript seulement)
    function setAnswerActions(answer) {
      const available = hasChecklist(answer);
      $("ouvrir-checklist").hidden = !available;
      $("partager").hidden = !available;
      clearShareFallback();
    }

    function openChecklist() {
      if (!hasChecklist(state.answer)) return;
      speech.stop();
      state.scroll = window.scrollY;
      const box = $("checklist-contenu");
      box.textContent = "";
      box.append(renderChecklist(state.answer, state.checked, { question: state.question, onChange: function (checked) {
        if (state.entryId) saved.saveChecks(state.entryId, checked);
      } }));
      clearShareFallback();
      history.pushState({ ecran: "checklist" }, "");
      show("checklist");
      $("titre-checklist").focus();
    }

    function closeChecklist() {
      show("answer", state.scroll);
      $("ouvrir-checklist").focus({ preventScroll: true });
    }

    window.addEventListener("popstate", function () {
      if (!screens.checklist.hidden) closeChecklist();
    });

    // « Envoyer à quelqu'un » : menu de partage du téléphone, sinon copier / SMS / e-mail
    function clearShareFallback() {
      for (const zone of document.querySelectorAll(".partage-repli")) { zone.textContent = ""; zone.hidden = true; }
    }

    function showShareFallback(zone, title, text) {
      const links = shareLinks(title, text);
      const message = el("p", { class: "message", "aria-live": "polite" });
      zone.textContent = "";
      zone.append(
        el("p", { text: "Choisissez comment envoyer votre checklist :" }),
        el("button", { type: "button", class: "bouton secondaire", text: "Copier le texte", onclick: function () {
          const done = function () { message.textContent = "Texte copié. Collez-le dans un message."; };
          const fail = function () { message.textContent = "La copie n'a pas marché. Essayez « Par SMS » ou « Par e-mail »."; };
          if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fail);
          else fail();
        } }),
        el("a", { class: "bouton secondaire", href: links.sms, text: "Par SMS" }),
        el("a", { class: "bouton secondaire", href: links.mail, text: "Par e-mail" }),
        message);
      zone.hidden = false;
      zone.querySelector("button").focus();
    }

    async function share(zone) {
      if (!state.answer) return;
      const title = shareTitle(state.answer);
      const text = checklistText(state.answer, state.checked);
      if (navigator.share) {
        try {
          await navigator.share({ title: title, text: text });
          return;
        } catch (error) {
          if (error && error.name === "AbortError") return;  // l'usager a fermé le menu : pas d'erreur
        }
      }
      showShareFallback(zone, title, text);
    }

    // « Télécharger en PDF » : impression du navigateur (feuille @media print), nom de fichier parlant
    function printChecklist() {
      const source = state.answer && mainSource(state.answer);
      state.printTitle = document.title;
      document.title = "Checklist – " + (source ? source.title : "Mes démarches");
      window.print();
    }
    window.addEventListener("afterprint", function () {
      if (state.printTitle !== null) { document.title = state.printTitle; state.printTitle = null; }
    });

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
      if (message === MESSAGES.network && saved.list().length) {  // hors connexion : relire les réponses gardées
        box.append(el("button", { type: "button", class: "bouton secondaire", text: "Voir mes dernières réponses",
          onclick: function () {
            newQuestion();
            $("titre-historique").focus();
          } }));
      }
      thread.append(box);
      box.querySelector("button").focus();
    }

    async function send(body) {
      const request = ++state.request;
      state.lastBody = body;
      setAnswerActions(null);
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
        state.answer = answer;
        state.checked = emptyChecks(answer);
        const entry = saved.add(answer, state.question, state.aidant, state.checked);
        state.entryId = entry ? entry.id : null;
        appendFeedback(answer, { aidant: state.aidant, historique: false }, undefined, state.entryId);
        setAnswerActions(answer);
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
      historyMessage("");
      thread.textContent = "";
      state.question = text;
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
      state.answer = null;
      state.checked = null;
      state.question = "";
      state.entryId = null;
      $("checklist-contenu").textContent = "";
      setAnswerActions(null);
      thread.textContent = "";
      closeTheme();
      refreshHistory();
      show("home");
      $("titre-accueil").setAttribute("tabindex", "-1");
      $("titre-accueil").focus();
    }

    // « Mes dernières réponses » (sur ce téléphone seulement)
    function historyMessage(text) { $("historique-message").textContent = text; }

    function refreshHistory() {
      const entries = saved.list();
      const list = $("historique-liste");
      list.textContent = "";
      list.append(...renderHistoryList(entries, { onOpen: openEntry, onRemove: removeEntry }));
      $("historique").hidden = entries.length === 0;
      cancelClear();
    }

    function openEntry(entry) {
      state.request += 1;
      stopListening();
      speech.stop();
      setStatus("");
      homeMessage("");
      historyMessage("");
      thread.textContent = "";
      state.session = null;  // la session du serveur a expiré : pas de suite de conversation
      state.question = entry.question || "";
      state.answer = entry.answer;
      state.checked = normalizeChecks(entry.answer, entry.checked);
      state.entryId = entry.id;
      show("answer");
      if (state.question) bubble(state.question);
      thread.append(el("p", { class: "notice historique-notice", text: historyNotice(entry.date) }));
      const article = renderAnswer(entry.answer, {
        onChoose: null,
        onListen: speech.supported() ? function (text, button) { speech.toggle(text, button); } : null,
      });
      thread.append(article);
      appendFeedback(entry.answer, { aidant: entry.aidant, historique: true }, entry.vote, entry.id);
      setAnswerActions(entry.answer);
      article.focus();
    }

    // « Utile ? » et « Signaler une erreur » sous la réponse (rien n'est envoyé sans clic)
    function appendFeedback(answer, context, vote, entryId) {
      if (!canGiveFeedback(answer)) return;
      thread.append(renderFeedback(answer, { context: context, vote: vote, offline: navigator.onLine === false,
        onVote: function (value) { if (entryId) saved.saveVote(entryId, value); } }));
    }

    function removeEntry(entry) {
      saved.remove(entry.id);
      refreshHistory();
      historyMessage("Réponse supprimée de ce téléphone.");
      const next = document.querySelector("#historique-liste .entree-ouvrir");
      (next || $("titre-accueil")).focus();
    }

    function askClear() {
      const count = saved.list().length;
      $("historique-question").textContent = count > 1
        ? "Effacer vos " + count + " réponses de ce téléphone ?" : "Effacer votre réponse de ce téléphone ?";
      $("historique-confirmation").hidden = false;
      $("historique-effacer").hidden = true;
      $("historique-oui").focus();
    }

    function cancelClear() {
      $("historique-confirmation").hidden = true;
      $("historique-effacer").hidden = false;
    }

    // Hors connexion : bandeau, micro masqué (la dictée de Chrome a besoin d'internet)
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    function updateOnline() {
      const offline = navigator.onLine === false;
      renderOffline($("hors-ligne"), offline);
      if (offline) stopListening();
      $("micro-zone").hidden = offline || !Recognition;
      document.body.classList.toggle("sans-micro", offline || !Recognition);
      for (const box of document.querySelectorAll(".avis")) if (box.majConnexion) box.majConnexion(!offline);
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

    // Navigateur sans reconnaissance vocale, ou hors connexion : micro masqué, le champ texte passe en avant.
    if (Recognition) $("micro").addEventListener("click", listen);
    updateOnline();
    window.addEventListener("online", updateOnline);
    window.addEventListener("offline", updateOnline);
    speech.onError = function () {
      status.classList.remove("attente");
      status.textContent = "La lecture à voix haute n'est pas disponible pour le moment.";
    };

    refreshHistory();
    $("historique-effacer").addEventListener("click", askClear);
    $("historique-non").addEventListener("click", function () { cancelClear(); $("historique-effacer").focus(); });
    $("historique-oui").addEventListener("click", function () {
      saved.clear();
      refreshHistory();
      historyMessage("Votre historique est effacé de ce téléphone.");
      $("titre-accueil").focus();
    });

    // Appli installable et utilisable hors connexion (service worker) ; rien d'affiché s'il n'existe pas.
    if ("serviceWorker" in navigator) {
      const register = function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); };
      if (document.readyState === "complete") register();
      else window.addEventListener("load", register);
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
    $("ouvrir-checklist").addEventListener("click", openChecklist);
    $("partager").addEventListener("click", function () { share($("partage-repli-reponse")); });
    $("partager-checklist").addEventListener("click", function () { share($("partage-repli-checklist")); });
    $("telecharger-pdf").addEventListener("click", printChecklist);
    $("retour-reponse").addEventListener("click", function () { history.back(); });
  }

  /** Mentions légales (J24) : date des fiches (`fiches_du` de /api/health?complet=1) et nom du fichier source. */
  function showFichesDate(root, health) {
    const day = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec((health && health.fiches_du) || "");
    root.querySelectorAll("[data-fiches-du]").forEach(function (node) {
      node.textContent = day ? day[0] : "date inconnue pour le moment";
    });
    if (day) root.querySelectorAll("[data-fichier]").forEach(function (node) {
      node.textContent = "fiches_particuliers_" + day[3] + day[2] + day[1] + ".zip";
    });
  }

  function startLegal(fetchFn) {
    return (fetchFn || fetch)("/api/health?complet=1").then(function (r) { return r.json(); })
      .catch(function () { return null; }).then(function (health) { showFichesDate(document, health); });
  }

  window.AgentUI = { splitEvents: splitEvents, linkifyPhones: linkifyPhones, linkifyUrls: linkifyUrls,
    formatDate: formatDate, citedSources: citedSources, renderAnswer: renderAnswer, postChat: postChat,
    UserError: UserError, MESSAGES: MESSAGES, THEMES: THEMES, hasChecklist: hasChecklist, emptyChecks: emptyChecks,
    checklistText: checklistText, itineraryHref: itineraryHref, shareLinks: shareLinks,
    renderChecklist: renderChecklist, SHARE_MAX: SHARE_MAX, createHistory: createHistory, isStorable: isStorable,
    renderHistoryList: renderHistoryList, historyNotice: historyNotice, renderOffline: renderOffline,
    HISTORY_KEY: HISTORY_KEY, OFFLINE_MESSAGE: OFFLINE_MESSAGE, canGiveFeedback: canGiveFeedback,
    feedbackPayload: feedbackPayload, postFeedback: postFeedback, renderFeedback: renderFeedback,
    FEEDBACK: FEEDBACK, COMMENT_MAX: COMMENT_MAX, showFichesDate: showFichesDate, startLegal: startLegal };

  if (document.getElementById("app")) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
    else start();
  } else if (document.querySelector("[data-fiches-du]")) {
    document.addEventListener("DOMContentLoaded", function () { startLegal(); });
  }
})();
