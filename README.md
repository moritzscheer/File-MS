# DTdmsbackend
## Getting started
### .env Datei erstellen
Es ist eine .env.template Datei vorhanden, welche zu .env umbenannt werden muss.
Dann müssen noch API Key und DB Daten eingetragen werden.
Die Applikation wird ohne diese Daten nicht starten.

### Containerimages erstellen
```
docker-compose build
```
### Start der Container
```
docker-compose up
```

### Stoppen der Container
```
docker-compose down
```
## Troubleshooting
### Probleme mit Datenbank Verbindung?
Oft hat ein löschen der Volumes geholfen, was mit folgendem Befehl erreicht werden kann:
```
docker-compose down -v
```
## API Doku
Swagger für die API Doku kann über

```
{host}/api/docs
```
erreicht werden 


