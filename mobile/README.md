# Application mobile ParkSmart

## Configurer l’API pour un téléphone physique

Dans PowerShell, depuis le dossier `mobile` :

```powershell
Copy-Item .env.example .env
notepad .env
```

Remplacez l’exemple `192.168.1.10` par l’adresse IPv4 du PC indiquée pour
l’adaptateur Wi-Fi par `ipconfig`, en conservant le port `8000` :

```dotenv
EXPO_PUBLIC_API_URL=http://192.168.1.10:8000
```

`EXPO_PUBLIC_API_URL` est intégrée au bundle mobile; n’y placez aucun secret.
Un téléphone physique ne peut pas utiliser `localhost` pour joindre le PC.
Le téléphone et le PC doivent être sur le même réseau, et le pare-feu Windows
doit autoriser les connexions entrantes au port `8000`. Démarrez d’abord l’API
avec `--host 0.0.0.0` (voir `backend/README.md`).

## Démarrer Expo sous Windows

Depuis le dossier `mobile` :

```powershell
npx expo start --clear
```

Scannez le QR code avec Expo Go. Si le port `8081` est déjà utilisé, Expo
choisira un autre port; le pare-feu Windows doit aussi autoriser ce port.
Sur l’écran ParkSmart, appuyez sur **Tester la connexion** pour appeler
`GET /health`.

Pour vérifier les dépendances et le code :

```powershell
npx expo-doctor
npx tsc --noEmit
npx expo lint
```
