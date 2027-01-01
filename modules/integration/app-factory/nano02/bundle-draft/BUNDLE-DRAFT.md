# nano.02 Trainings-Runner: Bundle-Entwurf (nur Datei, nichts eingereicht)
Status: ENTWURF. Kein Start, keine Installation, kein Passkey angefordert. Ablauf erst nach Review (Codex) und Owner-OK.

## Antragsdaten (fuer Owner-Gate)
- Principal: claude (actor-gebundene Bridge, /etc/nyxa-bridge/claude-actor-binding.json); Ziel: Server B
- Capability: nur CPU-Pilot nano.02, kein Root, keine GPU, kein Netz, kein Produktivwrite
- Limits: 1 Thread, MemoryMax 256M (kein Swap), CPUQuota 100%, 900 s hart (RuntimeMaxSec)
- Eingabe gepinnt: nano02.py sha256 cc0abc982b3f90dd39dcd291d3e1a600e6296038bfdcfbe6adfe034e0cc43a8d; nano02_test.py sha256 783f0861d383a25c2185be6093980c7a527a41ed6d35c67828cf2720fa043629
- Output: StateDirectory nyxa-nano02 (DynamicUser, UMask 0077), kein Pfad ausserhalb
- Ablauf der Berechtigung: 7 Tage, einmalig verlaengerbar durch neuen Passkey
- Bundle-Konvention: install.sh --apply / --verify / --rollback; Display <=300 Zeichen; Bundle-SHA nie wiederverwenden

## Negativtests (muessen vor Abnahme belegt sein)
1. Hash-Abweichung von nano02.py: ExecCondition schlaegt fehl, nichts laeuft.
2. Netzversuch (socket AF_INET) aus der Unit: scheitert.
3. Schreibversuch nach /etc, /home, /var/lib/nyxa-mobile-gateway: scheitert.
4. Speichertest >256M: OOM-Kill durch cgroup, Unit failed.
5. Laufzeit >900 s: RuntimeMaxSec beendet die Unit.
6. Zweiter Start mit anderem Principal: abgelehnt.
7. --rollback entfernt Unit und Skripte, Output bleibt zur Pruefung.

## Offene Fragen
- Wer startet die Unit (systemctl start braucht Berechtigung; Trigger per Path/Socket statt sudo)?
- Ob ein governed-dev-Frame diesen Lauf deckt oder ein eigenes Mandat noetig ist (Frage an Ari offen).
- python3 -I auf B: Version und Verfuegbarkeit nicht verifiziert.
