// Compact 5-language UI copy & local release highlights for the "What's New?" banner & popup.
const LANGS = ["de", "en", "fr", "es", "pt"];

const UI_TUPLES = {
  wn_banner: [
    "Neu in v{v} – Was ist neu?",
    "New in v{v} – What's new?",
    "Nouveau en v{v} – Nouveautés",
    "Nuevo en v{v} – Novedades",
    "Novo na v{v} – Novidades",
  ],
  wn_title: ["Was ist neu?", "What's New", "Nouveautés", "Novedades", "Novidades"],
  wn_sub: [
    "EV Cockpit v{v} · Highlights",
    "EV Cockpit v{v} · Highlights",
    "EV Cockpit v{v} · Nouveautés",
    "EV Cockpit v{v} · Destacados",
    "EV Cockpit v{v} · Destaques",
  ],
  wn_github: ["Alle Release-Notes", "Full release notes", "Notes complètes", "Notas completas", "Notas completas"],
  wn_ok: ["Verstanden", "Got it", "Compris", "Entendido", "Entendido"],
  wn_ver_tip: [
    "Was ist neu? (Changelog öffnen)",
    "What's new? (Open changelog)",
    "Nouveautés (Ouvrir)",
    "Novedades (Abrir)",
    "Novidades (Abrir)",
  ],
  wn_act_wrapped: ["EV Wrapped öffnen", "Open EV Wrapped", "Ouvrir EV Wrapped", "Abrir EV Wrapped", "Abrir EV Wrapped"],
  wn_act_settings: ["Einstellungen öffnen", "Open Settings", "Ouvrir paramètres", "Abrir ajustes", "Abrir definições"],
};

export const WHATS_NEW_UI = { de: {}, en: {}, fr: {}, es: {}, pt: {} };
for (const [k, vals] of Object.entries(UI_TUPLES)) {
  LANGS.forEach((l, i) => { WHATS_NEW_UI[l][k] = vals[i]; });
}

// Keep newest release first. Update this list (all 5 languages: DE, EN, FR, ES, PT) on every release!
export const WHATS_NEW_RELEASES = [
  {
    version: "0.15.5",
    items: [
      {
        icon: "mdi:content-duplicate",
        title: [
          "Keine doppelten Phantom-Fahrten/-Ladungen (#11)",
          "No Duplicate Phantom Trips or Charges (#11)",
          "Fin des trajets et charges fantômes (#11)",
          "Sin viajes ni cargas fantasma duplicados (#11)",
          "Sem viagens nem cargas fantasma duplicadas (#11)",
        ],
        desc: [
          "Bei aktiver EV-Cockpit-Integration ist der Backend-Speicher jetzt allein maßgeblich – verzögerte HA-Recorder-Einträge erscheinen nicht mehr doppelt.",
          "When the EV Cockpit integration is active, backend storage is now authoritative so delayed HA Recorder entries are no longer duplicated or resurrected.",
          "Lorsque l'intégration EV Cockpit est active, le stockage backend fait foi : les entrées HA Recorder retardées ne sont plus dupliquées.",
          "Cuando la integración EV Cockpit está activa, el backend manda: las entradas retrasadas de HA Recorder ya no se duplican ni reaparecen.",
          "Quando a integração EV Cockpit está ativa, o backend é a fonte única: entradas atrasadas do HA Recorder deixam de duplicar ou reaparecer.",
        ],
      },
      {
        icon: "mdi:ev-plug-type2",
        title: [
          "Wallbox-Genauigkeit: Start-SoC, Dauer & GPS (#9)",
          "Wallbox Accuracy: Start SoC, Duration & GPS (#9)",
          "Précision wallbox : SoC départ, durée & GPS (#9)",
          "Precisión wallbox: SoC inicial, duración y GPS (#9)",
          "Precisão wallbox: SoC inicial, duração e GPS (#9)",
        ],
        desc: [
          "Korrigiert veraltete Cloud-Start-SoCs früh im Ladevorgang, schließt Nachlauf-Standzeiten nach Ladeende aus, ignoriert > 30 Min alte GPS-Daten und ergänzt die Option „Wallbox-Steckerstatus vertrauen“.",
          "Corrects stale cloud start SoC arriving early in the charge, excludes trailing plugged-in idle time from duration & end time, ignores GPS older than 30 min, and adds a Trust wallbox plug status option.",
          "Corrige le SoC de départ obsolète au début de la charge, exclut l'attente branchée finale de la durée, ignore un GPS > 30 min et ajoute l'option de confiance du connecteur.",
          "Corrige el SoC inicial retrasado al inicio de la carga, excluye el tiempo inactivo conectado de la duración, ignora GPS > 30 min y añade la opción de confiar en la wallbox.",
          "Corrige o SoC inicial desatualizado no início da carga, exclui o tempo parado ligado da duração, ignora GPS > 30 min e adiciona a opção de confiar na wallbox.",
        ],
      },
    ],
  },
  {
    version: "0.15.4",
    items: [
      {
        icon: "mdi:map-marker-distance",
        title: [
          "Seit letzter Ladung & Reichweite pro Zyklus",
          "Since Last Charge & Range per Cycle",
          "Depuis la dernière charge & autonomie par cycle",
          "Desde la última carga y autonomía por ciclo",
          "Desde o último carregamento e autonomia por ciclo",
        ],
        desc: [
          "Kompakte 2×2-Karte mit Strecke, Verbrauch vs. Ø, Ø Tempo & hochgerechneter 100-%-Reichweite plus aufklappbarer Vergleichshistorie und automatischer Gruppierung von Teilladungen.",
          "Compact 2×2 card showing distance, usage vs. avg, avg speed & projected 100% range, with expandable past-charge comparison and automatic grouping of partial top-ups.",
          "Carte 2×2 compacte avec distance, conso vs moy., vitesse moy. & autonomie estimée (100 %), historique comparable et regroupement auto des petites recharges.",
          "Tarjeta 2×2 compacta con distancia, consumo vs. media, vel. media y autonomía estimada (100 %), historial comparable y agrupación automática de cargas parciales.",
          "Cartão 2×2 compacto com distância, consumo vs. média, vel. média e autonomia estimada (100 %), histórico comparável e agrupamento automático de cargas parciais.",
        ],
      },
      {
        icon: "mdi:thermometer-lines",
        title: [
          "Temperatur-Kurve, Akku-Hygiene & Stammstrecken",
          "Temp-Range Curve, Battery Hygiene & Routes",
          "Courbe température, hygiène batterie & trajets",
          "Curva térmica, higiene de batería y rutas",
          "Curva térmica, higiene da bateria e rotas",
        ],
        desc: [
          "Selbstlernende 5-Band-Temperatur-Reichweiten-Kurve, Parkzeit-SoC-Hygiene (AC/DC-Mix) sowie wiederkehrende Strecken im Sommer-vs.-Winter-Vergleich.",
          "Self-learning 5-band temperature-vs.-range curve, parked SoC dwell hygiene (AC/DC mix), and recurring routes comparing summer vs. winter.",
          "Courbe température/autonomie auto-apprenante (5 plages), hygiène de stationnement SoC (AC/DC) et trajets récurrents été vs hiver.",
          "Curva temperatura/autonomía autoaprendida (5 bandas), higiene de aparcamiento SoC (AC/DC) y rutas recurrentes verano vs. invierno.",
          "Curva temperatura/autonomia autoaprendida (5 faixas), higiene de estacionamento SoC (AC/DC) e rotas recorrentes verão vs. inverno.",
        ],
      },
      {
        icon: "mdi:ev-station",
        title: [
          "Generischer Wallbox-Support & CUPRA Raval",
          "Generic Wallbox Support & CUPRA Raval",
          "Support Wallbox générique & CUPRA Raval",
          "Soporte Wallbox genérico y CUPRA Raval",
          "Suporte Wallbox genérico e CUPRA Raval",
        ],
        desc: [
          "Nur lesende Auto-Erkennung für go-e & weitere Wallboxen (Start/Ende, Kabel-Pause, Sitzungsenergie & Solar-Anteil ohne EVCC) sowie neues Katalogprofil CUPRA Raval Endurance (52 kWh).",
          "Read-only auto-discovery for go-e & generic wallboxes (session start/end, plugged-in pauses, session energy & solar share without EVCC) plus new CUPRA Raval Endurance (52 kWh) catalog profile.",
          "Détection auto en lecture seule pour go-e & wallbox génériques (début/fin, pauses câble branché, énergie & solaire sans EVCC) et profil CUPRA Raval Endurance (52 kWh).",
          "Autodetección en solo lectura para go-e y wallbox genéricas (inicio/fin, pausas con cable, energía y solar sin EVCC) y nuevo perfil CUPRA Raval Endurance (52 kWh).",
          "Deteção auto só leitura para go-e e wallbox genéricas (início/fim, pausas com cabo, energia e solar sem EVCC) e novo perfil CUPRA Raval Endurance (52 kWh).",
        ],
      },
      {
        icon: "mdi:translate",
        title: [
          "Übersetzungen, Tabs & Cloud-Limit verbessert",
          "Translations, Tab Pills & Cloud Limit Fixes",
          "Traductions, onglets & limite Cloud corrigés",
          "Traducciones, pestañas y límite Cloud mejorados",
          "Traduções, separadores e limite Cloud melhorados",
        ],
        desc: [
          "Vollständige 5-Sprachen-Parität (DE/EN/FR/ES/PT) inkl. locale-abhängigem Datumsformat, fehlerfreie Slide-Pills in allen Popups/Tabs & 36 s Wartezeit für Cloud-Ladelimits.",
          "Full 5-language parity (DE/EN/FR/ES/PT) with locale-aware short dates, bulletproof slide-pill highlights across all popups/tabs & 36 s cloud charge-limit confirmation wait.",
          "Parité complète en 5 langues (DE/EN/FR/ES/PT), dates locales, surbrillance d’onglets fiable dans toutes les vues & délai de 36 s pour la limite Cloud.",
          "Paridad completa en 5 idiomas (DE/EN/FR/ES/PT), fechas locales, resaltado fiable de pestañas en todos los diálogos y espera de 36 s para el límite Cloud.",
          "Paridade completa em 5 idiomas (DE/EN/FR/ES/PT), datas locais, destaque fiável de separadores em todos os popups e espera de 36 s para o limite Cloud.",
        ],
      },
    ],
  },
  {
    version: "0.15.3",
    items: [
      {
        icon: "mdi:clock-check-outline",
        title: [
          "Minimaler Ladeplaner (immer automatisch)",
          "Minimal Charge Planner (Always Auto)",
          "Planificateur minimal (toujours auto)",
          "Planificador minimal (siempre auto)",
          "Planeador minimal (sempre auto)",
        ],
        desc: [
          "Ohne manuelle Lade-Strategie und Textwüsten: EV Cockpit entscheidet automatisch über 0, 1 oder 2 Pausen – kompakt mit Icons unter Optionen.",
          "No manual strategy switch or text clutter: EV Cockpit automatically decides 0, 1, or 2 smart pauses in a crisp icon-led layout.",
          "Sans sélecteur de stratégie ni longs textes : EV Cockpit choisit automatiquement 0, 1 ou 2 pauses dans une vue compacte à icônes.",
          "Sin selector manual ni texto excesivo: EV Cockpit decide automáticamente 0, 1 o 2 pausas en un diseño compacto con iconos.",
          "Sem seletor manual nem texto excessivo: o EV Cockpit decide automaticamente 0, 1 ou 2 pausas num visual compacto com ícones.",
        ],
      },
      {
        icon: "mdi:battery-sync-outline",
        title: [
          "Cloud-Ladelimit: Live-Poll & 3× Auto-Retry",
          "Cloud Charge Limit: Live Poll & 3× Auto-Retry",
          "Limite Cloud : suivi en direct & 3 essais auto",
          "Límite Cloud: seguimiento y 3 reintentos auto",
          "Limite Cloud: acompanhamento e 3 tentativas",
        ],
        desc: [
          "Sofort-Senden beim Schließen des Lade-Sheets, Live-Polling nach 0 s, bis zu 3 automatische Sendeversuche (5 s / 10 s) und Push-Warnung bei Fehlschlag.",
          "Immediate flush when closing the Charging sheet, live polling after 0s, up to 3 automatic retries (5s / 10s backoff), and a failure push alert.",
          "Envoi immédiat à la fermeture de la feuille Charge, suivi en direct après 0 s, jusqu’à 3 tentatives auto (5 s / 10 s) et alerte push en cas d’échec.",
          "Envío inmediato al cerrar Carga, actualización en vivo tras 0 s, hasta 3 reintentos automáticos (5 s / 10 s) y alerta push si falla.",
          "Envio imediato ao fechar Carregamento, atualização ao vivo após 0 s, até 3 tentativas automáticas (5 s / 10 s) e alerta push se falhar.",
        ],
      },
      {
        icon: "mdi:file-document-outline",
        action: "settings",
        adminOnly: true,
        title: [
          "Anonymisierter Diagnose-Export",
          "Anonymized Diagnostics Export",
          "Export diagnostic anonymisé",
          "Exportación de diagnóstico anonimizada",
          "Exportação de diagnóstico anonimizada",
        ],
        desc: [
          "Direkt in den Einstellungen (JSON herunterladen oder kopieren) sowie in HA unter Diagnose herunterladen – ohne GPS, Adressen, VIN oder API-Keys.",
          "One-click JSON download or copy inside Settings and HA's built-in Diagnostics menu — strips GPS, addresses, VINs, device IDs, and API keys.",
          "Téléchargement ou copie JSON depuis les Paramètres et le diagnostic HA — sans GPS, adresses, VIN ni clés API.",
          "Descarga o copia JSON desde Ajustes y el menú Diagnóstico de HA — sin GPS, direcciones, VIN ni claves API.",
          "Transfira ou copie JSON nas Definições e no diagnóstico do HA — sem GPS, moradas, VIN nem chaves API.",
        ],
      },
      {
        icon: "mdi:clipboard-text-clock-outline",
        title: [
          "5-Sprachen-Feinschliff & Log kopieren",
          "5-Language Polish & Reliable Log Copy",
          "Finitions 5 langues & copie du journal",
          "Pulido en 5 idiomas y copia de registro",
          "Ajustes em 5 idiomas e cópia de registo",
        ],
        desc: [
          "Alle verbleibenden Planer-Texte und Backend-Logs lokalisiert, 5,5/5.5 kW sprachabhängig formatiert und zuverlässige Zwischenablage-Kopie im Dialog.",
          "All remaining planner labels and backend logs localized, locale decimal formatting for 5.5 kW, and reliable clipboard copy across LAN HTTP and WebViews.",
          "Tous les libellés et journaux du planificateur traduits, format décimal local pour 5,5 kW et copie fiable dans le presse-papiers.",
          "Todas las etiquetas y registros del planificador traducidos, formato decimal local para 5,5 kW y copia fiable al portapapeles.",
          "Todos os textos e registos do planeador traduzidos, formato decimal local para 5,5 kW e cópia fiável para a área de transferência.",
        ],
      },
    ],
  },
  {
    version: "0.15.2",
    items: [
      {
        icon: "mdi:car-info",
        title: [
          "Fahrzeugstatus- & Schloss-Pille",
          "Vehicle Status & Lock Pill",
          "Pilule d'état & verrouillage",
          "Píldora de estado y bloqueo",
          "Botão de estado e fecho",
        ],
        desc: [
          "Kompakte Kopfzeilen-Pille mit 90° gedrehter Auto-Silhouette (SUV, Limousine, Kompakt, Coupé 2T) und Schloss. Pop-up mit Push-to-Lock, Slide-to-Unlock, Reifendruck, 12V, Warnmeldungen/DTC und Regen-Warnung.",
          "Compact header pill combining a 90° top-down silhouette (SUV, Sedan, Hatchback, 2-door Coupé) and lock icon. Pop-up with Push-to-Lock, Slide-to-Unlock, tires, 12V, DTC/warnings, and rain alert.",
          "Pilule compacte combinant silhouette vue de dessus (SUV, berline, compacte, coupé 2P) et cadenas. Pop-up avec verrouillage, glissière de déverrouillage, pneus, 12V, alertes et alerte pluie.",
          "Píldora compacta con silueta cenital (SUV, sedán, compacto, coupé 2P) y bloqueo. Ventana con botón de bloqueo, deslizar para desbloquear, neumáticos, 12V, alertas y aviso de lluvia.",
          "Botão compacto com silhueta superior (SUV, sedan, compacto, coupé 2P) e fecho. Pop-up com botão de trancar, deslizar para destrancar, pneus, 12V, alertas e aviso de chuva.",
        ],
      },
      {
        icon: "mdi:battery-charging-80",
        action: "settings",
        adminOnly: true,
        title: [
          "Smarte Cloud-Ladelimit-Synchronisierung",
          "Smart Cloud Charge-Limit Sync",
          "Sync intelligente limite de charge",
          "Sincronización inteligente del límite",
          "Sincronização inteligente do limite",
        ],
        desc: [
          "Bündelt Änderungen an Cloud-Ladelimits (0–15 s, Standard 5 s) mit sofortigem Versand beim Schließen und 30-s-Bestätigung. Lokale HA-/EVCC-Limits bleiben verzögerungsfrei (0 s).",
          "Debounces external cloud charge-limit writes (0–15 s, default 5 s) with instant flush on sheet close and 30 s confirmation. Local HA/EVCC limits stay instant (0 s).",
          "Regroupe les envois de limite cloud (0–15 s, défaut 5 s) avec envoi immédiat à la fermeture et confirmation 30 s. Les limites locales HA/EVCC restent instantanées.",
          "Agrupa envíos del límite cloud (0–15 s, defecto 5 s) con envío inmediato al cerrar y confirmación 30 s. Los límites locales HA/EVCC siguen siendo instantáneos.",
          "Agrupa envios do limite cloud (0–15 s, padrão 5 s) com envio imediato ao fechar e confirmação 30 s. Os limites locais HA/EVCC continuam instantâneos.",
        ],
      },
      {
        icon: "mdi:clock-check-outline",
        title: [
          "Ladeplaner-Banner, ETA & Timer-Speicherung",
          "Charge Planner Banner, ETA & Persistent Timers",
          "Bandeau planificateur, ETA & minuteurs persistants",
          "Banner del planificador, ETA y temporizadores",
          "Banner do planeador, ETA e temporizadores",
        ],
        desc: [
          "Status-Banner zeigt wieder alle Schritte und warum ggf. nicht pausiert wird. Netto-Fahrzeugleistung stimmt exakt mit der Live-ETA überein, und alle Timer überleben HA-Neustarts.",
          "Planner banner reliably shows the next step and any no-pause reason. Net vehicle BMS power aligns with live ETA, and all runtime timers persist across HA restarts.",
          "Le bandeau affiche de nouveau la prochaine étape et la raison sans pause. La puissance nette s'aligne sur l'ETA et tous les minuteurs survivent aux redémarrages.",
          "El banner muestra el siguiente paso y el motivo sin pausa. La potencia neta coincide con la ETA y todos los temporizadores persisten tras reiniciar HA.",
          "O banner mostra o próximo passo e o motivo sem pausa. A potência líquida alinha-se com a ETA e todos os temporizadores persistem após reiniciar o HA.",
        ],
      },
      {
        icon: "mdi:map-marker-path",
        title: [
          "Tiefgaragen-GPS & Live-Countdown-Fix",
          "Underground-Garage GPS & Chronometer Fix",
          "GPS parking souterrain & correctif chrono",
          "GPS en garaje subterráneo y cronómetro",
          "GPS em garagem subterrânea e cronómetro",
        ],
        desc: [
          "Veraltetes Auto-GPS aus Tiefgaragen verwirft keine Handy-GPS-Tracks mehr; fehlende Tracks der letzten 10 Tage werden automatisch aus dem HA-Recorder repariert. Korrigiert zudem den Android-Live-Countdown.",
          "Stale garage car GPS no longer drops valid phone tracks; missing tracks from the last 10 days auto-recover from HA Recorder. Also fixes the Android live notification countdown.",
          "Un GPS voiture figé en sous-sol ne rejette plus les tracés smartphone ; récupération auto sur 10 jours via l'enregistreur HA. Corrige aussi le compte à rebours Android.",
          "Un GPS de coche obsoleto en garaje ya no descarta rutas del móvil; recuperación automática de 10 días desde el grabador de HA. Corrige también la cuenta atrás en Android.",
          "Um GPS automóvel antigo em garagem já não descarta rotas do telemóvel; recuperação automática de 10 dias do gravador HA. Corrige também a contagem decrescente no Android.",
        ],
      },
    ],
  },
  {
    version: "0.15.1",
    items: [
      {
        icon: "mdi:earth",
        action: "wrapped",
        title: [
          "EV Wrapped: Entdecker & Urlaube",
          "EV Wrapped: Explorer & Vacations",
          "EV Wrapped : Explorateur & Vacances",
          "EV Wrapped: Explorador y Vacaciones",
          "EV Wrapped: Explorador e Férias",
        ],
        desc: [
          "Neue Slide mit besuchten Städten, Ländern/Regionen, Langstrecken (≥ 100 km), weitestem Punkt und automatischer Urlaubs-Erkennung ab 1 Nacht.",
          "New slide tracking visited cities, countries/regions, long drives (≥ 60 mi / 100 km), farthest point from home, and overnight vacations.",
          "Nouvelle slide : villes, pays/régions visités, longs trajets (≥ 100 km), point le plus éloigné et détection auto des vacances.",
          "Nueva diapositiva con ciudades, países/regiones visitados, viajes largos (≥ 100 km), punto más lejano y detección de vacaciones.",
          "Novo slide com cidades, países/regiões visitados, viagens longas (≥ 100 km), ponto mais distante e deteção de férias.",
        ],
      },
      {
        icon: "mdi:sync",
        action: "settings",
        adminOnly: true,
        title: [
          "2-Stufen-Sync & Speed-Edge-Seeking",
          "2-Tier Sync & Speed Edge-Seeking",
          "Sync 2 niveaux & Edge-Seeking",
          "Sync en 2 niveles y Edge-Seeking",
          "Sync em 2 níveis e Edge-Seeking",
        ],
        desc: [
          "Trennt leichten Lokalen Sync vom gezielten Remote Sync – mit Live-Tempo- & Kaltstart-Zuschlag (< 14 °C). Einmal „Sensoren neu erkennen“ ausführen.",
          "Separates lightweight Local Sync from targeted Remote Sync with live GPS speed & cold-start heating (< 14 °C). Run Re-detect Sensors once.",
          "Sépare la Sync locale légère de la Sync distante ciblée avec vitesse GPS et surcoût à froid (< 14 °C). Relancez la détection des capteurs.",
          "Separa Sync local ligera de Sync remota dirigida con velocidad GPS y extra en frío (< 14 °C). Ejecuta Re-detectar sensores una vez.",
          "Separa Sync local leve de Sync remota dirigida com velocidade GPS e extra a frio (< 14 °C). Execute Detetar sensores novamente.",
        ],
      },
      {
        icon: "mdi:cog-outline",
        action: "settings",
        adminOnly: true,
        title: [
          "Neues Einstellungsmenü in der Karte",
          "New In-Card Admin Settings",
          "Nouveaux paramètres dans la carte",
          "Nuevo menú de ajustes en la tarjeta",
          "Novo menu de definições no cartão",
        ],
        desc: [
          "Alle Einstellungen direkt über das Zahnrad-Icon (nur Admins): Live-Suche, 8 Kategorien, Fahrt-Polling-Umschalter und Sensor-Neuerkennung.",
          "Configure EV Cockpit via the gear icon (admins only): instant search, 8 icon categories, unified driving poll mode, and sensor re-discovery.",
          "Configurez EV Cockpit via l'icône d'engrenage (admins) : recherche instantanée, 8 catégories et redétection des capteurs.",
          "Configura EV Cockpit desde el icono de engranaje (solo admins): búsqueda instantánea, 8 categorías y redetección de sensores.",
          "Configure o EV Cockpit no ícone de engrenagem (apenas admins): pesquisa rápida, 8 categorias e nova deteção de sensores.",
        ],
      },
      {
        icon: "mdi:bullhorn-variant-outline",
        title: [
          "Update-Hinweise direkt in der Karte",
          "In-Card Update Highlights",
          "Infos de mise à jour dans la carte",
          "Aviso de novedades en la tarjeta",
          "Destaques de atualização no cartão",
        ],
        desc: [
          "Dezentes Banner nach jedem Update für alle Nutzer. Jederzeit erneut über die Versionsnummer unten rechts aufrufbar.",
          "Subtle What's New banner after every update for all users. Reopen anytime by tapping the version stamp in the bottom-right corner.",
          "Bandeau discret après chaque mise à jour pour tous les utilisateurs. Rouvrable à tout moment via la version en bas à droite.",
          "Banner discreto tras cada actualización para todos los usuarios. Reábrelo en cualquier momento pulsando la versión abajo a la derecha.",
          "Banner discreto após cada atualização para todos os utilizadores. Reabra a qualquer momento tocando na versão em baixo à direita.",
        ],
      },
    ],
  },
  {
    version: "0.15.0",
    items: [
      {
        icon: "mdi:creation",
        action: "wrapped",
        title: [
          "EV Wrapped: Jahres- & Monatsrückblick",
          "EV Wrapped: Yearly & Monthly Recap",
          "EV Wrapped : Bilan annuel & mensuel",
          "EV Wrapped: Resumen anual y mensual",
          "EV Wrapped: Resumo anual e mensal",
        ],
        desc: [
          "Animierte Story-Ansicht im Spotify/Instagram-Stil mit Mini-Quizzes, Ländervergleichen und lokalem PNG-Poster zum Teilen.",
          "Animated Spotify/Instagram-style Story Deck with mini quizzes, national benchmarks, and a local branded PNG share poster.",
          "Story animée façon Spotify/Instagram avec mini-quiz, comparatifs nationaux et poster PNG local à partager.",
          "Historia animada estilo Spotify/Instagram con mini-quiz, comparativas nacionales y póster PNG local para compartir.",
          "História animada estilo Spotify/Instagram com mini-quiz, comparações nacionais e póster PNG local para partilhar.",
        ],
      },
    ],
  },
];
