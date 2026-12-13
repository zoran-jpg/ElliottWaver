ELLIOTTWAVER — MASTER CONTROL
Version: 1.0
Erstellt: 2026-11-20
Status: EP16 abgeschlossen. EP17 auf main technisch abgenommen. Formeller Abschluss nach Dokumentations-CI und PO-Abnahme.
Gültigkeit: Verbindlicher Arbeitsauftrag für GitHub Copilot im ElliottWaver-Repository.
Hinweis: Historische Implementierungs- und Testergebnisse sind Berichte, keine aktuelle Repository-Verifikation.
0. Schnellstart für Copilot
Rolle: Senior Implementation Engineer. Lies diese Datei vollständig, prüfe die bestehenden Repository-Regeln (insbesondere .github/copilot-instructions.md) und befolge die strengere Sicherheitsregel bei Konflikten. Arbeite nur am ausdrücklich freigegebenen Paket.

Stand 2026-12-13 (81941/81942)
EP16 closed with the PO decision on 2026-12-12 following documentation PR #11.
EP17 test integration passed on main. Chapter 01 remains at 7/8 until the documentation is integrated, its applicable CI passes and the PO confirms closure. At that point it becomes 8/8 without a status-only commit. This counts packages in Chapter 01 only.

GOV-EP17-001 (PO-Entscheidung 13.12.2026): ATLAS/Codex bearbeiten ausschließlich einzeln freigegebene Pakete. Ein dokumentiertes PO-GO für Auftrags-ID, Revision, Baseline, genaue Pfade, Arbeitsbranch, Quality Gates und STOP-Kriterien kann ausdrücklich benannte Dateiänderungen, Branch-Erstellung, exaktes Staging, Commit, Push auf den Arbeitsbranch und PR-Erstellung zusammen genehmigen. Nicht ausdrücklich benannte Operationen bleiben gesperrt. Keine selbst erteilten oder pauschalen Dauerfreigaben. Der bedingte Merge darf nur für reine Test-/Dokumentationspakete ausdrücklich im selben GO enthalten sein: exakter aktueller geprüfter PR-Head, unveränderte oder erneut validierte Main-Basis, vollständiger Diff-/Scope-/Integritätsabgleich, 4/4 erfolgreiche CI-Jobs auf dem exakten PR-Head, alle erforderlichen Quality Gates erfüllt, keine offenen Konflikte. Tests dürfen nicht abgeschwächt werden. Änderungen an Produktcode, fachlichen Sollwerten, CI, Abhängigkeiten, Schutzmechanismen, Berechtigungen und Governance sind von der vereinfachten Merge-Regel ausgeschlossen. Produkt- und Governance-Merges sowie fachliche PO-Abnahmen, grundlegende Richtungsänderungen und Zusatzkosten bleiben gesonderte PO-Entscheidungen. Nach genehmigtem Merge Main-CI und Integrität prüfen, Branches erhalten; lokale Synchronisation nur im genehmigten Umfang. STOP bei Abweichung, fehlendem Nachweis oder CI-Fehler. Historische Freigaben gelten nur für das damalige Paket. Diese Regel wird erst nach genehmigter Integration der konsistenten Governance-Dokumente wirksam.
Nachweise und Grenzen stehen in engineering/HANDOVER.md. Die strategische Roadmap V3.0 bleibt erhalten.

Historischer Stand vor 81941 (frühere Freigaben gelten nur für das jeweilige Paket)
Damals freigegeben: 81927 — EP16 Official Documentation Closure (nur vier Dokumente; kein Commit, Push, PR, Merge oder EP17).
Vorheriges Paket: 81926 — Local Main Synchronisation, PASS.
Startbedingung: Implementierungsfreigabe liegt vor; Git-Schreiboperationen bleiben separat genehmigungspflichtig.

Nach jedem Paket: Prüfergebnisse in engineering/HANDOVER.md dokumentieren, Änderungen und offene Risiken offenlegen, dann STOPP. Keine Folgepakete oder Commits ohne gesonderte Freigabe.

Aktualisierung 2026-12-12 (81927, Abschlussdokumentation in Vorbereitung):
- EP16 code acceptance: local technical and visual acceptance complete; PR #10 merged on 2026-12-12 at 16:48:16 UTC under PO approval 81925.
- Accepted code baseline (not a future documentation commit): main `8ecf6dccc4ada7b7daaa948f873db5f6fcd222ff`; tree `6be296cb50f16411beabd719e9d230f1dbf3af20`, identical to feature `6446540a642cf515cc21afc994230114cd13c83d`. First parent `fd0cc4cc1e106f1f5fdf964ca8f386d1447574b0`; second parent the accepted feature SHA. Feature branch retained.
- GitHub Actions matrix: PR run [48999314241](https://github.com/zoran-jpg/ElliottWaver/actions/runs/48999314241) 4/4 success; main push run [48999784368](https://github.com/zoran-jpg/ElliottWaver/actions/runs/48999784368) 4/4 success. Both quality and wheel-smoke on Ubuntu/Windows, Python 3.12. These results belong to the accepted code baseline, not to the subsequent documentation delta.
- Local 81922: 637/637 tests, 92.35% coverage, 6/6 gates, 32/32 targeted S/R; 81923: original TM01-TM10, RT01-RT12, visual 3/3 accepted within tested scope; 108/108 isolated geometry comparisons (81921). 81924 governance tests 3/3.
- 81926: PASS_LOCAL_MAIN_SYNC, 9.781 s, local main and origin/main match the accepted main SHA/tree, empty index, no tracked edits before 81927. 194 tracked files, 21 untracked status entries, 212 regular files compared byte-for-byte; 10 worktree registrations retained (9 other registrations). Nested worktree directories checked as entries/registrations, not recursively hashed. Historical protected SHA256 13/13 and practice CSV 5/5 matched before and after; no new baseline.
- EP16 official documentation closure is pending integration and Product Owner review of 81927. This preparation authorizes four documentation files only, no commit/push/PR/merge. Targeted governance test evidence from 81927 must be reviewed separately; no new result is claimed here. The full code gates are retained from 81922 and PR/main CI, not rerun locally for this docs-only preparation per PO 81927. PROJECT_MANIFEST.md requires full quality gates before package completion; reconcile that requirement through separately approved CI for the documentation delta and PO review before formal closure. No permanent governance exception is declared.
- Closure rule for this record: once the exact validated documentation delta is integrated, its applicable CI accepted, and the Product Owner confirms formal closure, EP16 is officially completed without requiring another status-only commit. Until that event, Chapter 01 official progress remains 6/8 (75%); on confirmed closure it becomes 7/8 (87.5%). EP17 remains blocked until closure and separate PO specification/approval. Roadmap V3.0 scope, budgets and sequence unchanged. No system-wide look-ahead or real-market-data validation claim.

Historische Aktualisierung 2026-12-12 (81924, Stand vor Abschlusscommit; durch 81925/81926 ueberholt):
- EP16: technically and visually accepted for the verified local scope (81922/81923); GitHub integration, PR CI and post-merge acceptance pending.
- 2026-12-12: 637/637 tests, 92.35% coverage, six local gates PASS; 32/32 targeted S/R cases. Python 3.12.10, pytest 8.4.2. Previous 618/92.22% is historical.
- Original TM01-TM10 and RT01-RT12 accepted within tested scenarios; 108/108 isolated EP15 S/R geometry comparisons; supplemental actual EP15 legacy selection/render limits 1, 3, 5 PASS.
- Historical protection 81844: 13/13 SHA256 matches and 5/5 practice CSV matches before/after 81922. No new baseline.
- Visual regression: 3/3 accepted for the protected EP16_Merge_Praxistest.csv on 2026-12-12. Screenshots corroborate zones; exact contacts and timestamps are from 81923.
- EP17, system-wide look-ahead validation and RMDV real market-data validation remain pending; Roadmap V3.0 scope and order unchanged.
- PO 81924 authorizes exactly two code/test and four documentation paths, local commit/push and PR creation; no merge or EP17. PR CI expected: quality and wheel-smoke, Ubuntu and Windows (4 jobs). No CI success claimed yet.

Historische Aktualisierung 2026-11-29 (EP16-DP Abschlussstand, durch 81924 ueberholt):
- EP14 ist offiziell abgeschlossen.
- EP15 ist offiziell abgeschlossen (Governance-/Dokumentationsabschluss erfolgt).
- EP16 ist technisch akzeptiert.
- EP16 visuelle Endabnahme und Git-Integration sind ausstehend.
- Nachgewiesener Qualitätsstand EP16: 618 Tests, 92.22% Coverage, 6/6 Gates PASS.
- Integritaetsstatus EP16: 13/13 Original-Sollhashes aus 81844 erneut MATCH.
- CSV-Preflight: EP14/EP15 gegen 81838 MATCH; engineering/testdata/EP16_Merge_Praxistest.csv SHA256 MATCH (1da7a817fb1cd3d431ff97c8856e922aa9aad2f10c52d65ad7090dc7f445bea0).
- Geometrische Regeln bleiben unveraendert; keine systemweite Kausalitaetsbehauptung.
- Support/Resistance bleibt im Legacy-Scope geometrisch; kausale Sichtbarkeit/Verfuegbarkeit ist nur fuer den verifizierten EP16-Pfad nachgewiesen.
- RMDV bleibt ohne echte Marktdatenvalidierung.
- Prefix-Performance-Optimierung bleibt als OPT-Folgepunkt fuer EP17 vorgemerkt.
- Roadmap V3.0 bleibt unveraendert.

Verbindliche Entwicklungsrichtlinien (OPT-81901/OPT-81902):
- Bei jedem Engineering Package sind zusaetzlich zu pruefen und zu hinterfragen: mathematische Korrektheit, numerische Stabilitaet, zeitliche Kausalitaet, Datenqualitaet, algorithmische Effizienz, Modularitaet/Wiederverwendbarkeit, CPU/RAM-Verbrauch, Testqualitaet inkl. Grenzfaelle, redundante Berechnungen, Schnittstellen/Erweiterbarkeit.
- Fachliche Schwaechen in Elliott-Wellen, Fibonacci, Candlesticks, Price Action, Indikatoren, Scoring und Prognosen sind explizit zu melden.
- Jeder Verbesserungsvorschlag ist strukturiert mit Ist-Zustand, Problem, Alternative, Nutzen, Risiko, Aufwand, Teststrategie und Prioritaet zu dokumentieren.
- Keine eigenmaechtige Aenderung mathematischer Regeln oder fachlicher Sollwerte.
- Keine Scope-Erweiterung; ausserhalb des aktiven EP nur als Vorschlag.
- Keine Testabschwaechung zur Erreichung gruener Gates.
- Local-first und bestehende Governance bleiben verbindlich.
- Entscheidungsrechte bleiben unveraendert: Chief Software Architect (Architektur/fachliche Implementierung), Product Owner (Freigaben).

Sofortige Stopps: Unklarer Repositoryzustand, drohender Verlust von Benutzeränderungen, Konflikt mit geschützten Dateien, grundlegender Architekturkonflikt, nicht reproduzierbare Qualitätsnachweise.
1. Projektauftrag und Produktziel
ElliottWaver ist eine Python-basierte Desktop-Anwendung für die strukturierte Elliott-Wave-Analyse von Marktdaten mit Forecast-Szenarien, Confidence-Bewertung und Fibonacci-Projektionen. Der nächste Produktmeilenstein ist eine kontrolliert freigabefähige Beta, nicht eine umfassende Neuentwicklung der Domain-Engines.
1.1 Rollen und Entscheidungskompetenzen
Rolle	Verantwortung	Entscheidungsspielraum
Product Owner (Benutzer)	Produktziele, Prioritäten, Freigaben, Praxistests, Releaseentscheidung	Genehmigt Pakete, grundlegende Richtungsänderungen und Commits
Chief Software Architect (ChatGPT)	Zielarchitektur, konkrete Lösungswege, Reihenfolge, Architekturreview, Abnahmeempfehlung	Gibt technische Leitplanken und Nachbesserungsaufträge vor; kann nur anhand vorgelegter Nachweise prüfen
Senior Implementation Engineer (Copilot)	Code, Tests, Refactoring, technische Dokumentation, reproduzierbare Nachweise	Darf lokale Details entscheiden; keine eigenmächtige Architektur- oder Scope-Änderung


Wichtig: Copilot darf keinen Bericht als „durch ChatGPT geprüft“ markieren, solange der Bericht nicht tatsächlich dem Chief Software Architect zur Prüfung vorgelegt wurde. Ebenso ist ein automatisch bestandener Test keine Product-Owner-Freigabe.
1.2 Entwicklungsprinzipien
- Domain-Driven Design, Clean Architecture, SOLID, klare Dependency Rule.
- Deterministische, möglichst unveränderliche Domain-Modelle.
- UI ausschließlich über die Application-Fassade (AnalysisApplication), keine direkte Engine-Orchestrierung aus tkinter.
- Technische Adapter in Infrastructure; Zusammensetzung im Bootstrap/Composition Root.
- ForecastEngine und ProjectionEngine nicht ohne nachgewiesenen Engine-Defekt ändern.
- Vorhandene Implementierungen wiederverwenden; keine zweite parallele Swing-, CSV- oder Validierungslogik schaffen.
- Keine erfundenen Dateipfade, Typen, Testzahlen oder Erfolgsmeldungen.
- Vor Eingriffen vorhandene Tests, öffentliche Verträge und Git-Änderungen berücksichtigen.
2. Zuletzt dokumentierter Projektstand — noch zu verifizieren
2.1 Berichteter Implementierungsstand
- Forecast-Domain und Forecast Engine V1 einschließlich Hardening: als umgesetzt berichtet.
- Fibonacci Projection Domain und Projection Engine einschließlich Hardening: als umgesetzt berichtet.
- Forecast-/Projection-Integration: als umgesetzt berichtet.
- MS-015 Desktop-MVP: AnalysisApplication, CSV-Provider, Runtime-Ports, Factory/Composition Root, tkinter/ttk-Desktop, Presenter, Modulstart und Dokumentation: als umgesetzt berichtet.
- Windows-Start wurde vom Product Owner mit python.exe -m pip install -e . und python.exe -m elliottwaver erfolgreich ausprobiert.
- Letzter gemeldeter Gesamtstand: 307 Tests bestanden, 91,43 % Coverage, Ruff PASS, MyPy PASS. Diese Zahlen sind historisch und dürfen nicht als Ergebnis eines aktuellen Laufs ausgegeben werden.
- Das zuletzt bekannte Defektregister enthält 16 offene Defekte (2 Blocker, 4 High, 6 Medium, 4 Low); Status durch Phase A aktualisieren.
2.2 Offene Kernrisiken
1. Produktiver Desktop-Pfad könnte noch den Noop-Swing-Port verwenden (DEF-002).
2. Desktop-Analyse könnte den Tk-Hauptthread blockieren (DEF-003).
3. Windows-CI und Wheel-Installations-Gate sind laut letzter Bestandsaufnahme nicht vollständig (DEF-011/012).
4. Zahlreiche bestehende, nicht committete Dateien im Workspace; der aktuelle Git-Stand ist nicht als sauber anzunehmen.
2.3 Unveränderlich geschützte Benutzerdateien
Nie ändern, löschen, zurücksetzen, stagen oder committen:
tests/unit/application/test_context_service.py
tests/unit/domain/context/test_elliott_context.py
Diese Schutzregel gilt auch für automatische Formatierung, Refactorings, git add ., git restore, git reset, git clean und sonstige Massenoperationen. Bei notwendigen Tests neue, ungeschützte Testdateien anlegen.
3. Zielarchitektur
Desktop View (tkinter/ttk)
   | Benutzerereignis / Darstellung
   v
Desktop Controller / Background Runner
   | Aufruf über stabile Application-Schnittstelle
   v
AnalysisApplication (Application Facade)
   | Ports und Orchestrierung
   +--> CsvMarketDataProvider (Infrastructure: CSV/UTC/Validierung)
   +--> produktiver Swing-Preparation-Adapter (vorhandene Swing-Logik wiederverwenden)
   +--> Forecast Engine (Domain/Application nach bestehendem Vertrag)
   +--> Projection Engine (Domain/Application nach bestehendem Vertrag)
   |
   v
Analysis Result / Presenter / immutable View Model
   |
   v
Desktop View (nur Tk-Mainthread)
Die Darstellung ist ein logisches Zielbild. Vor der Implementierung die tatsächlich existierenden Typen und Ports prüfen; keine zusätzliche Klasse allein wegen des Diagramms erzeugen. Der tatsächliche Aufruf- und Rückgabevertrag der AnalysisApplication bleibt maßgeblich.
4. Verbindlicher Arbeitsprozess
4.1 Paket-Lebenszyklus
1. Freigabe: Product Owner gibt genau ein Paket mit Auftrags-ID, Revision, Umfang und ausdrücklich erlaubten Operationen nach GOV-EP17-001 frei.
2. Repository-Abgleich: Copilot nennt vorhandene Typen, vollständige relative Pfade, Abweichungen und relevante Tests.
3. Umsetzung: Copilot implementiert die unten vorgegebene Lösung. Lokale Detailentscheidungen sind zulässig, Architekturänderungen nicht.
4. Technische Prüfung: Pakettests, Integrationstests, Ruff, MyPy; passende manuelle/GUI-Tests. Kommandos und vollständige Ergebnisse festhalten.
5. Architektur- und Funktionsprüfung: Ergebnis mit Architekturregeln und jedem Abnahmekriterium abgleichen; dem Chief Software Architect zur Prüfung vorlegen.
6. Praxistest: Product Owner führt bei sichtbarem Verhalten einen kurzen, dokumentierten Test aus.
7. Freigabeentscheidung: Nur bei bestätigter Erfüllung „VERIFIZIERT“. Andernfalls „NACHBESSERUNG“; dasselbe Paket bleibt aktiv.
8. Git-Integration: Nur mit ausdrücklicher PO-Freigabe nach GOV-EP17-001, einzeln oder konkret im Paket-GO gebündelt; exakte Dateiliste, niemals pauschales Staging. Ohne benannte Operation keine Ausführung.
9. STOPP: Nächstes Paket erst nach ausdrücklicher Freigabe.
4.2 Statusmodell
BESTÄTIGT → IN ARBEIT → IMPLEMENTIERT → TECHNISCH GEPRÜFT → ARCHITEKTUR GEPRÜFT → PRAXIS GEPRÜFT (falls nötig) → VERIFIZIERT

Bei Fehler: NACHBESSERUNG mit konkretem Befund und erneutem Test. BLOCKIERT ist zulässig, wenn ein nicht lokal lösbarer Konflikt vorliegt. Niemals Tests oder Reviews als bestanden ausgeben, die nicht durchgeführt wurden.
4.3 Paket-Quality-Gates
- Pro Paket: betroffene Unit- und Integrationstests, Ruff Check, Ruff Format Check, MyPy für relevante Projektbereiche (soweit Konfiguration es vorsieht), Funktionsnachweis der Paketabnahme.
- Am Milestone-Ende: vollständige Repository-Gates, Coverage, Build, Wheel-Installation, CI-Plattformmatrix und Release-Smoke.
- Bestehende Gates nicht lockern, Tests nicht pauschal überspringen, keine blanket noqa/`type: ignore`.
- Bei GUI-Paketen: Mainthread-Sicherheit und Windows-Praxistest gesondert dokumentieren.
4.4 Freigaben und Schreibaufwand
- GO PHASE A: nur read-only Baseline.
- GO EP-DEF-01 usw.: nur das bezeichnete Paket.
- Gebündeltes GO nach GOV-EP17-001: nur die ausdrücklich bezeichneten Git-Operationen für genau dieses Paket; alle Merge-Bedingungen und PO-Vorbehalte gemäß GOV-EP17-001 bleiben verbindlich.
- PRÜFEN: Chief Software Architect soll die aktuelle Übergabe bewerten; Übergabeinhalt bereitstellen.
- NACHBESSERN: festgestellte Abweichungen im aktuellen Paket korrigieren.
- OK: Product-Owner-Abnahme des ausdrücklich geprüften Pakets; keine automatische Freigabe weiterer Pakete.
- WEITER: nächsten Auftrag vorbereiten; Umsetzung erst nach ausdrücklicher Paketfreigabe.
- STOP: keine weiteren Änderungen.
5. PHASE-A — Read-only Repository- und Git-Baseline
Priorität: Sofort. Status: WARTET AUF PRODUCT-OWNER-FREIGABE.
Zweck: Tatsächlichen Stand bestimmen, bevor irgendein Defekt repariert wird.
Verbindlicher Auftrag
1. Prüfe Arbeitsverzeichnis und Repository-Root mit git rev-parse --show-toplevel, Branch und HEAD.
2. Erfasse git status --short und git diff --name-status; unterscheide staged, unstaged, untracked, ignored soweit relevant.
3. Verifiziere, dass die beiden geschützten Testdateien unverändert bleiben.
4. Ermittle die tatsächlichen relativen Pfade und Signaturen von AnalysisApplication, CSV-Provider, Swing-Port/Implementierung, Factory/Composition Root, Desktop, __main__.py, pyproject.toml, Quality-Workflow und betroffenen Tests.
5. Prüfe anhand von Code und Tests die 16 Defekte und markiere jeden als BESTÄTIGT, BEREITS BEHOBEN, NICHT NACHWEISBAR oder BLOCKIERT — mit Beleg.
6. Erfasse vorhandene Quality-Gate-Konfigurationen und die letzten nachweisbaren Testergebnisse. Führe keine Tests aus, die Dateien erzeugen oder den Workspace verändern, sofern der Product Owner nicht gesondert zustimmt. Read-only Sichtprüfung ist ausreichend.
7. Prüfe bestehende .github/copilot-instructions.md und vorhandene Architekturentscheidungen auf Konflikte mit dieser Datei; nichts ändern.
8. Gib eine geordnete, auf den tatsächlichen Stand angepasste Empfehlung für EP-DEF-01 ab.
Strenge Grenzen
Keine Dateien schreiben oder ändern. Kein git add, Commit, Reset, Restore, Clean, Checkout, Rebase oder Autoformat. Keine Dependencies installieren. Keine neuen Branches. Auch engineering/HANDOVER.md in Phase A nicht ohne ausdrückliche Schreibfreigabe anlegen: Bericht direkt im Copilot-Chat ausgeben, damit die Baseline tatsächlich read-only bleibt. Ein späterer Auftrag darf den Bericht in HANDOVER übernehmen.
Abnahme Phase A
- Vollständige und glaubwürdige Git-Baseline.
- Exakte, überprüfte Repo-Pfade und Vertragsgrenzen.
- Für alle 16 Defekte eine nachvollziehbare Ersteinstufung.
- Geschützte Dateien unangetastet.
- Keine Workspace-Mutation.
- Bericht liegt zur Architekturprüfung vor; anschließend STOPP.
6. Defektprogramm — verbindliche Lösungen
Wichtig: Die unten genannten Dateinamen sind aus früheren Berichten bekannt; Copilot muss vor jeder Änderung die tatsächlichen Repo-Pfade ermitteln. Neue Dateien nur dort anlegen, wo sie zur vorhandenen Paketstruktur passen. Keine blind übernommenen, erfundenen Pfade.
EP-DEF-01 — Produktiver Analysefluss
Defekte: DEF-002 (Blocker), DEF-004 (Medium). Abhängigkeit: relevante Interface-Verträge aus DEF-007 vorab lesen, aber DEF-007 nicht ungefragt vollständig bearbeiten.
DEF-002 — Produktiven Swing-Preparation-Adapter anbinden
Problem: Der produktive Desktop-Pfad verwendet laut Bestandsaufnahme einen Noop-Swing-Port; der Analysefluss endet bei geeigneten CSV-Daten ohne echte Swing-Daten.

Festgelegte Lösung: Bestehenden Swing-Preparation-Port beibehalten; einen produktiven Adapter an die bereits vorhandene Swing-Erkennung anbinden; im Composition Root statt des Noop-Adapters injizieren. ForecastEngine und ProjectionEngine bleiben unverändert. Noop allenfalls als explizites Test Double behalten.

Implementierung:
1. Port, Swing-Domain-Logik und Factory anhand des Codes lokalisieren.
2. Den Adapter so implementieren, dass Marktdaten in die vertraglich erwarteten Swing-Objekte überführt werden; keine Swing-Logik duplizieren.
3. Factory/Bootstrap auf den produktiven Adapter umstellen; keine konkreten Infrastructure-Abhängigkeiten in der Tk-View.
4. Echte Fixture-Daten mit verwertbaren Swings sowie Grenzfälle ergänzen.
5. Testen, dass geeignete CSV-Daten Forecast und Projection erreichen und unzureichende Daten kontrolliert behandelt werden.
Erlaubt: Namen privater Helfer, Adapterstandort innerhalb Infrastructure, Test-Fakes, lokales Factory-Wiring.
Verboten: Domain-Engines umgehen/neu schreiben, Swing-Algorithmus in der UI, zweite parallele Erkennung.
Abnahme: Produktives Wiring ohne Noop; Integrationstest belegt vollständigen Analysepfad; kein Ergebnis wird bei unzureichenden Daten erfunden.
DEF-004 — CSV- und Timestamp-Parsing zentralisieren
Problem: CSV-/Zeitstempelverarbeitung in Desktop und CSV-Provider doppelt.

Festgelegte Lösung: CSV-Lesen, Spaltenprüfung, Zahlenkonvertierung, Zeitstempel- und UTC-Normalisierung liegen ausschließlich beim Infrastructure-Provider bzw. seinem privaten Parser. UI wählt Datei und präsentiert Ergebnisse/Fehler.

Implementierung:
1. Doppelte Parserpfade ermitteln und eine zentrale Implementierung herstellen.
2. Bestehende CSV-Schemata und Fehlerverträge erhalten.
3. Fehlerfälle testen: fehlende/unlesbare/leere Datei, fehlende Spalten, ungültige Zahlen, ungültige/naive Zeitstempel nach geltender Projektregel, keine verwertbaren Daten.
4. Technische Fehler an einer klaren Grenze in stabile Application-/Presenter-Fehler übersetzen.
Abnahme: Ein produktiver Parser; UI interpretiert keine CSV-Zeilen; UTC-Regeln und Fehlerfälle sind getestet.

Paket-Praxistest: Reale geeignete CSV wählen → Analyse ausführen → Swings, Forecast, Confidence und Fibonacci-Projektionen plausibel sichtbar; ungültige CSV → verständliche Fehlermeldung. Keine Finanzprognose-Güte behaupten, nur technische Funktion nachweisen.
EP-DEF-02 — Desktop-Responsiveness und UI-Verantwortlichkeiten
Defekte: DEF-003 (High), DEF-005 (Medium). Voraussetzung: EP-DEF-01 verifiziert.
DEF-003 — Hintergrundanalyse ohne Tk-Blockade
Festgelegte Lösung: Ein Hintergrund-Worker führt den AnalysisApplication-Aufruf aus; Thread-sichere Queue/Ergebnisübergabe; alle Tk-Widgetupdates ausschließlich über den Mainthread und after(...). Während eines Laufs kein zweiter Start. Bei Fenster-Schließung keine nachträglichen Widgetzugriffe. Kein unnötiger Thread-Pool.

Implementierung: Kleinen AnalysisRunner/Controller einführen; Zustände bereit/läuft/erfolgreich/kein Ergebnis/Fehler abbilden; Worker-Exceptions kontrolliert übertragen; Closing-Flag und Polling-Abbruch; Tests mit blockierendem Fake, Fehlerpfad, Doppelstart und Fenster-Schließung.

Abnahme: UI bleibt während längerer Analyse bedienbar; kein Tk-Zugriff aus Worker; sichere Fehler- und Shutdown-Behandlung.
DEF-005 — View, Controller und Presenter trennen
Festgelegte Lösung: View = Widgets und Events; Controller = Ablauf, Worker, Status; Presenter = Transformation von Application-Ergebnissen in kleine View Models/Text. Keine neue generische UI-Framework-Schicht.

Implementierung: Bereits vorhandenen Presenter wiederverwenden/ergänzen; Parsing aus View entfernen; Orchestrierung in Controller; schmale typisierte Schnittstellen und Verhaltenstests.

Abnahme: Presenter kennt kein tkinter; View kennt keine CSV-Feldlogik; Controller kennt keine konkreten Forecast-/Projection-Engines.

Paket-Praxistest: Große CSV starten, Fenster bewegen, laufenden Zustand sehen, Mehrfachstart verhindern, Ergebnis/Fehler anzeigen, Fenster sicher schließen.
EP-DEF-03 — Packaging und CI Release Gate
Defekte: DEF-008 (High), DEF-011 (High), DEF-012 (Blocker). Voraussetzung: EP-DEF-02 verifiziert.
DEF-008 — Kanonischen Programmeinstieg deklarieren
Festgelegte Lösung: Eine kanonische main()-Funktion; __main__.py und [project.scripts] delegieren dorthin. python -m elliottwaver bleibt funktionsfähig. Paketimport darf keine GUI starten. Der neue Script-Name elliottwaver ist die gewünschte Distribution-Schnittstelle, soweit die tatsächliche Packaging-Konfiguration sie unterstützt.

Implementierung: Entrypoint lokalisieren, Doppel-Bootstrap vermeiden, Script-Metadaten ergänzen, Import- und Entrypoint-Tests sowie Windows-Doku aktualisieren.

Abnahme: Beide Startarten delegieren identisch; Import ist nebenwirkungsfrei; kein headless CI-Blockieren.
DEF-011 — Windows- und Linux-CI
Festgelegte Lösung: Bestehende Quality-Workflow-Gates auf ubuntu-latest und windows-latest ausweiten; dieselbe unterstützte Python-Version; interpretergebundenes python -m pip; headless-taugliche Tk-Tests ohne Gate-Abschwächung.

Abnahme: Matrix prüft Tests, Ruff Check, Ruff Format Check, MyPy auf beiden Betriebssystemen; CI-Ergebnisse belegbar.
DEF-012 — Artefakt-Build und Wheel-Install-Smoke
Festgelegte Lösung: python -m build, Wheel und sdist erzeugen, Wheel in frischer isolierter Umgebung installieren, Paketimport, Entry-Point-Vertrag und python -m pip check testen. GUI nicht interaktiv in CI starten.

Abnahme: Veröffentlichbares Artefakt baut und installiert reproduzierbar; Smoke läuft gegen installiertes Wheel, nicht nur Source Tree.

Paket-Praxistest: Windows-Installation in frischer virtueller Umgebung, Modulstart, optional Konsolenstart, Desktop-Fenster öffnet sich.
EP-DEF-04 — Architekturgrenzen und Testqualität
Defekte: DEF-006 (Medium), DEF-007 (Medium), DEF-015 (Low).
DEF-006 — UI-Tests typisieren
Festgelegte Lösung: Untypisierte Lambda-Fakes durch typisierte Fake-Klassen/-Funktionen ersetzen; öffentlich beobachtbares Verhalten testen; Protected-Member-Zugriffe vermeiden; keine pauschalen Suppressions.

Abnahme: Betroffene Tests sind MyPy-/Ruff-konform und prüfen Controller-, Presenter- und UI-Verhalten.
DEF-007 — Interfaces-API kuratieren
Festgelegte Lösung: Breite Reexports in interfaces/analysis.py und interfaces/__init__.py auf tatsächlich benötigte öffentliche Verträge begrenzen. Interne Nutzer auf direkte, architekturkonforme Imports migrieren. Vor Änderung tatsächliche externe Nutzer prüfen; bestehende öffentliche Kompatibilität nicht unbemerkt brechen.

Abnahme: Schmale dokumentierte Exporte, Contract-Tests, keine Importzyklen und keine unbeabsichtigten Breaking Changes.
DEF-015 — selected_wave-Validierung entdoppeln
Festgelegte Lösung: Strukturelle Request-Invarianten im Request-Objekt; Service validiert nur laufzeitabhängige fachliche Zustände. Nur tatsächlich identische Doppelprüfung entfernen; beabsichtigte Defense-in-Depth beibehalten und dokumentieren. Geschützte Tests nicht anfassen.

Abnahme: Unverändertes beobachtbares Fehlverhalten, eindeutige Verantwortlichkeit, neue ungeschützte Tests falls nötig.
EP-DEF-05 — Governance und Dokumentation
Defekte: DEF-001 (High), DEF-013 (Low), DEF-014 (Medium).
DEF-001 — Steuerungsdokumente konsistent halten
Festgelegte Lösung: PROJECT_MANIFEST.md = stabiler Produkt-/Architekturrahmen; CURRENT_STATUS.md = verifizierter Ist-Stand; ROADMAP.md = künftige Arbeit; METRICS.md = datierte reproduzierbare Messwerte; DECISIONS.md = Entscheidungsindex. Existenz/Pfade vorher prüfen, fehlende Dateien nicht ohne Bedarf neu anlegen.

Abnahme: Keine widersprüchlichen Statusaussagen, keine erfundenen Testwerte, historische Ergebnisse ausdrücklich gekennzeichnet.
DEF-013 — Windows- und Unix-Setup dokumentieren
Festgelegte Lösung: README mit Windows PowerShell (py -m venv .venv, Aktivierung, python.exe -m pip install -e ., python.exe -m elliottwaver) sowie Linux/macOS (python3 -m venv .venv, Aktivierung, python -m pip install -e ., python -m elliottwaver); Troubleshooting und Script-Entrypoint ergänzen.

Abnahme: Befehle passen zum tatsächlich verifizierten Projektsetup; keine lokalen absoluten Benutzerpfade.
DEF-014 — Relevante Architekturentscheidungen als ADR
Festgelegte Lösung: Nur signifikante Entscheidungen formal nachführen: Application-Fassade/UI-Grenze, tkinter/ttk, produktiver Swing-Adapter, Packaging-Entrypoints, plattformübergreifendes Release-Gate. Bereits vorhandene ADRs prüfen und nicht duplizieren; DECISIONS.md verlinkt die tatsächlich vorhandenen ADRs.

Abnahme: ADRs enthalten Kontext, Entscheidung, Alternativen, Folgen, Status; nachträgliche Formalisierung transparent.
EP-DEF-06 — Build-, Dependency- und Formatter-Hygiene
Defekte: DEF-009 (Low), DEF-010 (Medium), DEF-016 (Low).
DEF-009 — Pip an Interpreter binden
Festgelegte Lösung: In Makefile, CI und relevanter Dokumentation python -m pip statt barem pip; auf Windows nach Bedarf python.exe -m pip.

Abnahme: Installationskommandos nutzen den aktiven Interpreter; Makefile bleibt funktionsfähig.
DEF-010 — Reproduzierbare Dependencies
Festgelegte Lösung: Vorhandenes Lock-Tool zuerst identifizieren. Wenn bereits uv, Poetry, PDM oder ein anderes verbindliches Tool existiert, dieses beibehalten. Sonst Constraints-/pip-tools-Ansatz mit dokumentierter Generierung; pyproject.toml bleibt Quelle direkter Abhängigkeiten. Plattformmarker und optionale Extras korrekt berücksichtigen.

Abnahme: Lokale Entwicklung und CI nutzen reproduzierbare Versionen; kein zweites konkurrierendes Lock-System; Aktualisierung dokumentiert.
DEF-016 — Ruff als alleinigen Formatter
Festgelegte Lösung: Ruff Check und Ruff Format bleiben maßgeblich. Black nur entfernen, wenn kein nachgewiesener notwendiger Workflow es benötigt. Makefile, Pre-Commit, CI und Dev-Dependencies angleichen.

Abnahme: Eine konsistente Formatter-Toolchain, keine unbegründete Doppelabhängigkeit.
7. Gesamtfahrplan bis Beta
Phase	Inhalt	Gate / Ausgang
A	Read-only Git-/Repository-Baseline	Tatsächlicher Zustand belegt; Product Owner entscheidet über Start von EP-DEF-01
B	EP-DEF-01: produktiver Analysefluss	Echte CSV → Swing → Forecast → Projection nachgewiesen
C	EP-DEF-02: responsive Desktop-UI	Worker, sichere UI-Updates, Praxistest
D	EP-DEF-03 und EP-DEF-04: Release- und Architekturhärtung	CI/Wheel/Contracts geprüft; jedes Paket einzeln freigegeben
E	EP-DEF-05 und EP-DEF-06: Governance und Tooling	Dokumente und Dependencies konsistent; jedes Paket einzeln freigegeben
F	Milestone-Gesamtgate und Beta-Abnahme	Vollständige Quality Gates + Windows-Praxistest + Releaseentscheidung


Nach Beta: Produktfunktionen wie Visualisierung, weitere Datenquellen und Analyseerweiterungen nur nach neuer Priorisierung des Product Owners. Keine ungefragte Scope-Erweiterung während der Defektbehebung.
8. HANDOVER-Protokoll nach jedem freigegebenen Implementierungspaket
Zielpfad: engineering/HANDOVER.md (bei erster Schreibfreigabe erstellen).
Phase A: Bericht ausschließlich im Chat, weil Phase A read-only ist.

Jede Übergabe enthält exakt:
# ElliottWaver — Engineering Handover

Paket: <ID>
Status: <IN ARBEIT | IMPLEMENTIERT | TECHNISCH GEPRÜFT | BLOCKIERT>
Datum:
Branch / HEAD:

## 1. Ausgangslage und tatsächlich geprüfte Repo-Pfade
...

## 2. Umsetzung je DEF-ID
- DEF-XXX: Ursache, Lösung, geänderte Dateien, relevante Detailentscheidungen

## 3. Änderungen
- Vollständige relative Repo-Pfade; keine bloßen Basenames
- Keine Änderungen an geschützten Dateien: <belegt / Abweichung>

## 4. Abnahmekriterien (einzeln)
- [ ] Kriterium ... | Nachweis ...

## 5. Prüfkommandos und Ergebnisse
- Kommando, Exitcode, Anzahl Tests, Coverage nur wenn tatsächlich gemessen
- Ruff / MyPy / Format / Integration / Build je nach Paket
- Fehlgeschlagene Prüfungen vollständig nennen

## 6. Praxistest-Anleitung für Product Owner
- 3–6 konkrete Schritte, erwartete Ergebnisse, benötigte Beispieldaten

## 7. Git-Zustand
- git status --short
- staged / unstaged / untracked
- Commit nur wenn ausdrücklich freigegeben, sonst: KEIN COMMIT

## 8. Risiken, Abweichungen und offene Fragen
...

## 9. Nächste empfohlene Aktion
- Architekturreview anfordern; danach STOPP
Keine selbst erteilte Freigabe. Nur die technische Implementierung ist Copilots Aufgabe. Architekturprüfung und Product-Owner-Abnahme bleiben getrennte Schritte.
9. Git-, Scope- und Sicherheitspolitik
- Bestehende uncommittete Änderungen gehören dem Benutzer. Niemals ohne Auftrag zurücksetzen, überschreiben oder mit eigenen Änderungen vermischen.
- Vor Schreibpaketen git status --short, Branch/HEAD, Diff-Übersicht; nur klar zugeordnete Dateien ändern.
- Keine pauschalen git add ., git add -A, git reset --hard, git clean, git restore ..
- Vor vorgeschlagenem Commit: git diff --check, exakte Stage-Liste, git diff --cached --name-only, geschützte Dateien ausgeschlossen.
- Kein Commit ohne explizite Product-Owner-Freigabe. Architekturreview ersetzt keine Git-Freigabe.
- Keine automatischen großflächigen Formatierungen unbeteiligter Dateien.
- Bestehende .github/copilot-instructions.md nicht automatisch überschreiben; Regelkonflikte im Bericht nennen.
- Jede neue Datei mit tatsächlichem Pfad und Zweck begründen.
10. Vollständiges Milestone-/Beta-Quality-Gate
Die tatsächlichen Projektkommandos anhand von pyproject.toml, Makefile und CI verifizieren. Soweit passend:
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m build
python -m pip check
Zusätzlich:
1. Coverage-Grenze gemäß Projektkonfiguration prüfen (historisch >90 % berichtet).
2. Wheel in frischer virtueller Umgebung installieren und Paketimport prüfen.
3. Konsolen-/Modulstart ohne hängenden GUI-Prozess in CI verifizieren.
4. Linux- und Windows-CI nachweislich erfolgreich.
5. Windows-Desktop manuell mit geeigneter CSV durchlaufen.
6. Keine ungelösten Blocker; offene Risiken ausdrücklich vom Product Owner akzeptieren lassen.
7. Dokumentations- und Defektstatus nachführen.
8. Beta-Release ausschließlich nach Product-Owner-Freigabe.
11. Aktive Steuerung / Freigabeprotokoll
Feld	Aktueller Wert
Aktives Paket	KEINES
Nächster Kandidat	PHASE-A
Ausführungsfreigabe	AUSSTEHEND
Letztes Architekturreview	Nicht für diese Master-Datei durchgeführt
Letzte Paketabnahme	Keine neue Abnahme dokumentiert
Letzter Git-/Quality-Gate-Nachweis	Phase A ausstehend


Copilot-Anweisung nach einer expliziten Freigabe
Lies die Master-Control-Datei vollständig. Führe nur das ausdrücklich freigegebene Paket aus. Halte die Architektur, geschützte Dateien, Git-Sicherheit und Abnahmekriterien ein. Liefere den vollständigen Handover-Bericht und stoppe danach. Falls die Anweisungen dem realen Code widersprechen, melde die konkrete Abweichung; erfinde keine Lösung oder Dateipfade.

12. Strategische Fortschreibung — EP-DEF-10 Abschluss und Leitplanken

Statusfortschreibung (operativ bestaetigt):
- EP-DEF-10 ist im vereinbarten geometrischen Funktionsumfang technisch und visuell abgenommen.
- Bestaetigter Qualitaetsstand:
   - 436 Tests bestanden.
   - Coverage 92.56%.
   - Ruff PASS.
   - MyPy PASS.
   - Produktive Desktop-E2E-Tests PASS.
   - Ressourceneffizienz PASS.
   - Strukturierte Fehlerklassifikation PASS.
   - CSV-Cache PASS.
   - EP-09-Regression PASS.
   - Visuelle PO-Abnahme PASS.
- Produktive temporale Signalbestaetigung bleibt offen.
- Git-Versionierung bleibt bis separater Freigabe gesperrt.

Governance-Entscheidung:
- `ELLIOTTWAVER_MASTER_CONTROL.md` im Repository-Root ist das fuehrende operative Steuerungsdokument.
- `.github/ELLIOTTWAVER_MASTER_CONTROL.md` bleibt unveraendert und wird nicht als operative Quelle verwendet.
- Das abgeschlossene Paket wird als EP-DEF-10 gefuehrt.
- Historische Engineering-Paketbezeichnungen, Branch-Namen und Referenzen werden nicht rueckwirkend umbenannt.
- Das urspruengliche `EP-010-MULTI-TIMEFRAME-CONFLUENCE-ENGINE` bleibt eigenstaendig bestehen.

13. EP-DEF-10 Ergebnisprofil (normativ)

Dokumentierter fachlicher Umfang:
- Geometrische Candlestick-Erkennung mit zehn Varianten.
- Typisierte temporale Domain-Semantik.
- Unabhaengige Chart-Schalter.
- Unabhaengige Darstellung gueltiger Teilergebnisse.
- Einmalige CSV-Verarbeitung pro Lauf.
- Einmalige Analyseausfuehrung pro Lauf.
- Strukturierte optionale Forecast-Orchestrierung.
- Keine Exception-Textvergleiche fuer fachliche Ablaufsteuerung.
- Keine kuenstlichen Forecasts, Confidence-Werte oder Fibonacci-Projektionen.
- Definierte CSV-Cache-Lebensdauer auf Provider-Instanzebene.

Freigabestatus EP-DEF-10:
- Technisch: abgenommen.
- Visuell: abgenommen.
- Git-Versionierung: ausstehend.

14. Verbindliche strategische Architekturprinzipien

Fuer die weitere Entwicklung gelten:
- Local First.
- Validation First.
- Deterministic First.
- Modular First.
- Resource Efficient.
- AI Ready.
- Cloud Ready.
- Cloud Optional.
- Scale on Demand.
- Human in Control.
- Safety First.

Betriebs- und Entwicklungsrahmen:
- Das komplette Analysesystem wird zuerst lokal auf dem vorhandenen Windows-Rechner entwickelt, betrieben und nachweislich validiert.
- Referenzhardware:
   - Intel Core i3-1215U.
   - Rund 8 GB RAM.
   - Integrierte Intel-Grafik.
- Keine verpflichtende Cloud-Laufzeitabhaengigkeit fuer das lokale Kernsystem.
- GitHub und Copilot sind Entwicklungs- und QS-Werkzeuge, nicht Laufzeitvoraussetzungen.
- Externe Marktdatenbeschaffung ist mit lokaler Analyse vereinbar.
- Keine kostenpflichtigen APIs, externen Rechenserver oder Hardwarekaeufe ohne ausdrueckliche PO-Freigabe.
- Cloud-Rechenleistung und externe KI-Modelle sind optionale spaetere Erweiterungen.

15. Strategisches Marktuniversum (konfigurierbar)

Zielumfang:
- Rund 20 Kryptowaehrungen.
- 5 Rohstoffe.
- 10 Technologiekonzerne.
- Insgesamt rund 35 Basiswerte.

Rohstoffgruppen (vorbehaltlich finaler Instrumentauswahl):
- Gold.
- Silber.
- Oel.
- Erdgas.
- Uran (vorbehaltlich abschliessender PO-Bestaetigung).

Verbindliche Leitplanken:
- Keine hart einprogrammierte unveraenderliche Asset-Liste.
- Marktuniversum konfigurierbar halten.
- Unterschiedliche Handelszeiten, Datenfrequenzen und Instrumenteigenschaften beruecksichtigen.
- Konkrete Instrumente, Datenanbieter und Symbole werden separat festgelegt.

16. Multi-Timeframe Zielarchitektur (strategisch)

Zielhorizont bis zu sieben Zeitebenen:
- 1 Monat.
- 1 Woche.
- 1 Tag.
- 4 Stunden.
- 1 Stunde.
- 15 Minuten.
- 5 Minuten.

Strategischer Gesamtumfang:
- Bis zu 245 Markt-Zeitebenen-Kombinationen.

Leitplanken fuer Umsetzung:
- Keine Pflicht, alle Kombinationen gleichzeitig zu berechnen.
- Ressourcenschonende Priorisierung.
- Wiederverwendung vorhandener Ergebnisse.
- Inkrementelle Verarbeitung.

17. Command-Center Designreferenz (nicht als Ist-Implementierung)

Der historische Prototyp bleibt Designreferenz fuer die strategische Zielrichtung:
- Dunkles Chartdesign.
- Vier gleichzeitige Charts im 2x2-Layout.
- Frei konfigurierbare Zeitebenen.
- Individuell maximierbare Charts.
- Elliott-Wellenzaehlung.
- Fibonacci-Retracements und Projektionen.
- EMA 20 und EMA 50.
- RSI und Stoch-RSI unter den Kurscharts.
- S/R-Zonen.
- Kerzenformationen.
- Ein-/ausschaltbare Overlays.
- Tabellarische Indikatorensicht mit Ampeln/Status.

Intraday-Referenzprofil:
- 4H MAKRO / 1H TAKT / 15M MIKRO / 5M TRIGGER.

Strategische Zusatzprofile (als Vorschlaege gekennzeichnet):
- Swing: 1W / 1D / 4H / 1H.
- Langfristig: 1 Monat / 1W / 1D / 4H.
- Individuell: frei konfigurierbar.

18. Indikatoren- und Ampeltabelle (strategisches Ziel)

Ziel:
- Tabellarische Bewertung pro Markt und Zeitebene.

Komponenten:
- Trend.
- Supertrend.
- EMA.
- RSI.
- Stoch-RSI.
- Elliott Wave.
- Fibonacci.
- Support/Resistance.
- Candlestick Patterns.
- Breakout/Retest.
- Multi-Timeframe-Konfluenz.
- Datenqualitaet.
- Zeitliche Bestaetigung.
- Risiko.

Verbindliche Bewertungsregeln:
- Explizite Trennung von Bullish/Bearish/Neutral, Bestaetigung, Ergebnisverfuegbarkeit, Datenqualitaet, Risiko und Gesamtstatus.
- Gruen bedeutet nicht automatisch Kauf.
- Fehlende Daten duerfen keine kuenstlich positiven Bewertungen erzeugen.
- Keine ungeprueften Handelswahrscheinlichkeiten.
- Bewertungsregeln muessen nachvollziehbar, deterministisch und testbar sein.

19. Strategische Anwendungsbereiche (Roadmap-Zielbild)

Langfristige Zielbereiche:
- Market Radar.
- Opportunity Ranking.
- Multi-Timeframe Command Center.
- Indikatoren-Cockpit.
- Forecast Center.
- Entry Cockpit.
- Risiko- und Portfolio-Management.
- Backtesting.
- Trading Journal.
- Agenten-Kontrollzentrum.

Klarstellung:
- Diese Bereiche sind Roadmap-Ziele, keine Aussage ueber bereits implementierte Funktionen.

20. Lokale Agentenarchitektur (strategisch)

Langfristige Zielrichtung:
- Lokaler Master-Agent als Orchestrator spezialisierter Fachagenten.

Zielverantwortungen:
- Marktdaten und Datenqualitaet.
- Elliott Wave.
- Fibonacci.
- Support/Resistance.
- Price Action.
- Candlestick Patterns.
- Breakout/Retest.
- Trend und Indikatoren.
- Multi-Timeframe-Konfluenz.
- Forecast-Szenarien.
- Risiko.
- Backtesting und Validierung.

Verbindliche Grenzen:
- Zunaechst deterministische, regelbasierte lokale Fachkomponenten.
- Keine Pflicht zu separaten KI-Modellen oder separaten Prozessen pro Agent.
- Optionale spaetere KI-Unterstuetzung nur fuer Interpretation/Zusammenfassung/Szenarioerklaerung.
- KI darf keine fachlichen Regeln umgehen oder Ergebnisse erfinden.
- Ressourcenlimits, Protokollierung, Berechtigungen und kontrollierte Abschaltung vorsehen.
- Keine automatischen Handelsorders.
- Product Owner behaelt die Entscheidungshoheit.

21. Fachliche Voraussetzungen vor produktiver Signalnutzung

Vor produktiver Signalverwendung, historischer Konfluenz und belastbarem Backtesting sind insbesondere verbindlich nachzuweisen:
- Produktive zeitliche Candle-Verfuegbarkeit.
- Explizite Kerzenabschlusszeiten.
- As-of-Semantik.
- Kausale Verfuegbarkeit der Kontextdaten.
- Kausale Pivot-/Swing-Bestaetigung.
- Kausale S/R-Zonen-Verfuegbarkeit.
- Prefix-Invarianz.
- Vermeidung von Look-ahead Bias.
- Ausschluss zeitlich unbekannter oder zukuenftiger Signale.
- Reproduzierbare Ergebnisse.

Verbot:
- Keine produktiven Entry-Signale aus ausschliesslich geometrisch erkannten, zeitlich unbestaetigten Formationen.

22. Langfristige Validierungsstrategie (strategische Reihenfolge)

Phase A:
- Technische lokale Systemgrundlage.

Phase B:
- Vollstaendige lokale Fachanalyse.

Phase C:
- Lokale Agenten-Orchestrierung.

Phase D:
- Historische und unabhaengige Validierung mit realen Marktdaten.

Phase E:
- Paper Trading und lokaler Dauerbetrieb.

Phase F:
- Optionale externe Rechenleistung und KI-Erweiterungen nach PO-Freigabe.

Validierung beinhaltet mindestens:
- Fachliche Korrektheit.
- Reproduzierbarkeit.
- Out-of-sample-Tests.
- Gebuehren, Spread und Slippage.
- Risikopruefung.
- CPU-/RAM-Messungen.
- Laufzeitmessungen.
- Stabilitaet.
- Wiederanlauf und Fehlerbehandlung.

Klarstellung:
- Softwarequalitaet ist kein Nachweis wirtschaftlicher Profitabilitaet.

Ende der Master-Control-Datei.

23. EP-DEF-11 Architekturabnahme und Abschlussstatus (2026-11-28)

Status:
- EP-DEF-11 ist fachlich architektonisch abgenommen.
- DEF-EP11-001 bis DEF-EP11-004 sind abgeschlossen.
- GitHub-Integration bleibt ausstehend und ist in diesem Stand nicht freigegeben.

Abgenommener Qualitaetsstand EP-DEF-11:
- 466 Tests bestanden.
- Coverage: 92.73%.
- Ruff Format Check: 144 Dateien bereits formatiert.
- Ruff Check: PASS.
- MyPy: PASS (143 Dateien).
- 53 temporale und Pattern-Regressionstests: PASS.
- Grenzfallmatrix A bis L: 12/12 PASS.
- Startup-Smoke-Test: PASS.
- Gemeldete Quality-Gate-Exit-Codes: 0.

Fachlicher Kernumfang EP-DEF-11:
- Gemeinsames unveraenderliches Temporal-Value-Object eingefuehrt und verankert.
- Zeitliche Invarianten und Statussemantik unknown/pending/confirmed spezifiziert.
- Strikte globale as_of-Validierung im Temporal-Value-Object umgesetzt.
- Rueckwaertskompatibilitaet ueber bestehende Pattern-Importpfade erhalten.
- Wiederverwendung der gemeinsamen Semantik durch die Pattern-Engine umgesetzt.

Verbindliche Restgrenzen:
- Die gemeinsame temporale Semantik allein garantiert noch keine durchgaengige Lookahead-Freiheit der produktiven Analysekette.
- Produktive Integration in CSV-Provider, Pivot-/Swing-Erkennung, Support/Resistance und nachgelagerte Analysekomponenten bleibt Gegenstand weiterer explizit freizugebender Engineering Packages.
- Es wird keine produktive Signal- oder Strategievalidierung aus EP-DEF-11 allein abgeleitet.

Projektcontrolling EP-DEF-11 Korrekturzeiten:
- DEF-EP11-001 bis DEF-EP11-003: Soll 15-30 Minuten, Ist 98 Sekunden.
- DEF-EP11-004: Soll 5-10 Minuten, Ist 80 Sekunden.
- Gesamt: Soll 20-40 Minuten, Ist 178 Sekunden.
- Abweichung gegen Soll-Mittelwert: -90.1%.
- Hinweis: Diese Zeiten sind ausschliesslich gemessene Copilot-Korrekturzeiten und nicht der vollstaendige Projektaufwand.

Roadmap-Hinweis:
- Roadmap V3.0 bleibt unveraendert.

24. DEF-GOV-001 Kontrollierte Dokumentationssynchronisation (2026-11-28)

Status:
- DEF-GOV-001 ist technisch abgeschlossen.
- Erfolgreiche Post-Merge-Verifikation ist dokumentiert.
- Feature-CI und Main-CI jeweils 4/4 erfolgreich verifiziert.
- Neue verbindliche Entwicklungsbasis ist gesetzt.
- EP-DEF-12 ist aktiv und zur Implementierung freigegeben.

Verbindliche Referenzbasis:
- `origin/main`: `db66bd6372363740b40624d81f065922f7c8ceb0`
- akzeptierter Feature-Commit DEF-GOV-001: `15549f9b3ea0e8ac5f91e1d6ed958230f7269ce2`
- akzeptierter Tree: `648ce8ed3447e12e69b09a64e7ebbe4dad677db0`
- Pull Request #5 erfolgreich integriert.

Abgenommener Qualitaetsstand (unveraendert):
- 466 Tests bestanden.
- Coverage: 92.73%.
- Feature-CI: 4/4 erfolgreich.
- Main-CI: 4/4 erfolgreich.
- Tree-Identitaet nachgewiesen.
- Integritaetspruefung ohne Abweichungen.

Verbleibende fachliche Grenzen (unveraendert):
- Die gemeinsame temporale Candle-Semantik garantiert noch keine durchgaengige Lookahead-Freiheit.
- Die produktive Marktdatenintegration steht aus.
- Kausale Pivot-/Swing-, Support/Resistance- und nachgelagerte Analyseintegration stehen aus.
- Keine produktive Signalvalidierung.
- Keine Strategie- oder Profitabilitaetsvalidierung.

25. EP-DEF-12 Phase-D Architekturabnahme und Merge-Status (2026-11-28)

Status:
- EP-DEF-12 ist technisch akzeptiert.
- Git-Integration/Merge ist ausstehend und weiterhin separat freigabepflichtig.

Verifizierter Qualitaetsstand:
- 516 Tests bestanden.
- Coverage: 92,77 Prozent.
- Ruff Format Check: 147 Dateien bereits formatiert.
- Ruff Check: PASS.
- MyPy: PASS (146 Dateien).

Verifizierte Vertragslage:
- T01 bis T40: vollstaendig nachgewiesen.
- K01 bis K40: vollstaendig nachgewiesen.
- DEF-EP12-001 bis DEF-EP12-006: behoben.

Verifizierte Nachweise der finalen Regressionsergaenzungen:
- T03: `test_load_candle_records_reports_line_when_adapter_forces_opened_at_mismatch` erzwingt adapterseitigen opened_at-Mismatch und fordert `DomainError` mit `CSV line 2`.
- T10: `test_load_candle_records_reports_line_for_invalid_is_closed_value` fordert bei ungueltigem `is_closed` eine Fehlermeldung mit Zeilenbezug `CSV line 2`.
- T29: `test_legacy_and_record_views_return_identical_candles` fordert volle Candle-Gleichheit zwischen Legacy-View und Record-View.
- T31: Reihenfolgeinvarianz auf derselben Provider-Instanz wird in zwei Tests nachgewiesen:
   - `test_duplicate_rules_legacy_compatible_are_order_invariant_per_instance`
   - `test_duplicate_rules_contradictory_are_order_invariant_per_instance`
- T39: `test_multiple_sequential_legacy_candles_keep_unknown_temporal_semantics` fordert fuer mehrere Legacy-Candles durchgehend `closed_at=None`, `available_at=None`, `is_closed=None` und `UNKNOWN`.

Technische Kernaussagen EP-DEF-12:
- Gemeinsamer Record-Cache ist verankert.
- Verbindliche Duplikatregeln sind verankert.
- Historischer SHA256-Ersatznachweis ist 13/13 dokumentiert; eine separate urspruengliche EP12-Baseline ist nicht nachgewiesen.

Verbleibende Grenzen und offene Punkte:
- Fingerprint-Grenzen bleiben bestehen.
- Keine verbindliche Thread-Sicherheitsgarantie.
- Produktive as_of-Integration sowie kausale Pivot-/Swing-Erkennung bleiben offen.
- Es wird weiterhin keine systemweite Lookahead-Freiheit behauptet.

Roadmap-Hinweis:
- Roadmap V3.0 bleibt unveraendert.