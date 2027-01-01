# Android adapter v2 – Installation auf Server A (ubuntu-4gb-nbg1-2)

Server A hat keinen Admin-Executor; eine systemd-Unit braucht root. Vom Owner (oder über SentinelX) auszuführen:

```sh
sudo install -o root -g root -m 0644 nyxa-android-adapter.service /etc/systemd/system/nyxa-android-adapter.service
sudo systemd-analyze verify /etc/systemd/system/nyxa-android-adapter.service
sudo systemctl daemon-reload && sudo systemctl enable --now nyxa-android-adapter.service
curl -s http://100.82.152.107:7101/ready     # 200 nur wenn alle Build-Voraussetzungen gemessen erfüllt sind
```

Rollback: `sudo systemctl disable --now nyxa-android-adapter.service && sudo rm /etc/systemd/system/nyxa-android-adapter.service`
und `android_adapter.py.v1` zurückkopieren. Der v1-Web/Capacitor-Pfad (`/jobs`, `/build-sync`) ist unverändert.
