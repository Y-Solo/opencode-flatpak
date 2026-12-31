# OpenCode Flatpak — dépôt personnel, mise à jour automatique

Ce dépôt empaquette **OpenCode Desktop + son CLI** dans un **Flatpak** à partir
du paquet `.deb` officiel (`opencode.ai/files/bin/<version>/opencode-desktop-linux-amd64.deb`),
et le publie comme dépôt Flatpak personnel signé sur GitHub Pages.

Il n'est **pas officiel** et n'est **pas publié sur Flathub**.

## Pourquoi ce dépôt existe

Il existe un Flatpak communautaire sur Flathub (`ai.opencode.opencode`), mais
au moment de la rédaction (OpenCode Desktop 2.6.0) **son manifeste oublie
d'installer `usr/share/opencode/`** (le CLI `opencode-cli`, son fichier de
version et les traductions `i18n/`). L'application démarre alors en boucle sur :

```
opencode-rune: local background service failed: OpenCode CLI executable not found.
```

Ce dépôt reprend le manifeste Flathub (git embarqué, runtime Freedesktop 26.08,
base Electron 2.BaseApp) et **ajoute les fichiers manquants** :

- `usr/share/opencode/opencode-cli` → `/app/share/opencode/opencode-cli`
- `usr/share/opencode/opencode-cli.version`
- `usr/share/opencode/i18n/`
- un lien `/app/bin/opencode-cli` pour
  `flatpak run --command=opencode-cli io.github.ysolo.OpenCode …`

L'app desktop et le CLI partagent alors le même state, isolé dans
`~/.var/app/io.github.ysolo.OpenCode/` : **le home reste propre** (hors
`~/.config/opencode`, `~/.local/share/opencode`, etc. de l'ancienne
installation hôte, qui ne sont plus utilisés).

## Installation

```bash
flatpak remote-add --user --if-not-exists opencode \
  https://y-solo.github.io/opencode-flatpak/opencode.flatpakrepo
flatpak install --user opencode io.github.ysolo.OpenCode
```

> Si le Flatpak Flathub `ai.opencode.opencode` est encore installé, il est
> indépendant (autre ID) ; on peut le désinstaller :
> `flatpak uninstall --user --delete-data ai.opencode.opencode`.

## Utilisation

- **Application graphique** : *OpenCode* dans le menu des applications, ou
  `flatpak run io.github.ysolo.OpenCode`.
- **CLI dans le sandbox** :
  ```bash
  flatpak run --user --command=opencode-cli io.github.ysolo.OpenCode --version
  flatpak run --user --command=opencode-cli io.github.ysolo.OpenCode run --help
  ```
- **Depuis OpenDesign** : le pont `/app/bin/opencode` du Flatpak OpenDesign
  lance `flatpak-spawn --host flatpak run --command=opencode-cli io.github.ysolo.OpenCode …`.
  Le CLI OpenCode tourne donc **dans son propre sandbox Flatpak**, avec son
  propre `XDG_DATA_HOME` (`~/.var/app/io.github.ysolo.OpenCode/data`).
- Données / config / login OpenCode :
  `~/.var/app/io.github.ysolo.OpenCode/` (data, cache, config).
- Mise à jour manuelle : `flatpak update --user io.github.ysolo.OpenCode`.

## Tray GNOME (icône de notification)

Le dépôt fournit un petit indicateur GNOME (`tray/od-tray-indicator.py`,
StatusNotifierItem/AppIndicator) qui affiche l'icône OpenCode dans la barre du
haut tant que le Flatpak tourne — y compris quand la fenêtre est fermée et que
le service d'arrière-plan continue (OpenCode Desktop n'a pas de tray Linux
natif). Il utilise l'extension **AppIndicator**, déjà active sur Bluefin.

- clic gauche sur l'icône : ouvrir OpenCode ;
- clic droit : **Ouvrir OpenCode** / **Arrêter OpenCode** (`flatpak kill`) ;
- l'icône disparaît quand l'application est arrêtée.

Installation (côté hôte, sans sudo) :

```bash
bash tray/install-tray.sh
```

Le script copie l'indicateur dans `~/.local/bin/od-tray-indicator.py`, crée
l'autostart `~/.config/autostart/od-tray-opencode.desktop` et démarre
l'indicateur ; il sera relancé à chaque connexion GNOME. Le même script gère
aussi OpenDesign (`od-tray-indicator.py opendesign`, voir le dépôt
`opendesign-flatpak`).

Désinstallation :

```bash
rm -f ~/.local/bin/od-tray-indicator.py ~/.config/autostart/od-tray-opencode.desktop
pkill -f 'od-tray-indicator.py opencode' || true
```

Dépannage : vérifier l'extension AppIndicator et l'enregistrement de l'item :

```bash
gnome-extensions list --enabled | grep appindicator
gdbus call --session --dest org.kde.StatusNotifierWatcher \
  --object-path /StatusNotifierWatcher \
  --method org.freedesktop.DBus.Properties.Get \
  org.kde.StatusNotifierWatcher RegisteredStatusNotifierItems
```

Prérequis : Python 3 + PyGObject (`Gio`/`GLib`), le CLI `flatpak` et l'extension
GNOME AppIndicator (tous présents sur Bluefin).

## Mise à jour automatique

- **Workflow GitHub Actions** quotidien (`17 5 * * *` UTC) :
  `scripts/resolve-release.py` interroge l'API officielle
  `https://opencode.ai/update/api/latest/desktop/opencode`, récupère la
  version du jour et les URL + SHA-256 des `.deb` `linux-x64-deb` et
  `linux-arm64-deb`.
  - si la version est déjà celle de `VERSION` et que le manifeste correspond
    → rien à faire ;
  - sinon le manifeste (`io.github.ysolo.OpenCode.yml`), `VERSION` et la
    version AppStream (`metainfo.xml`) sont mis à jour, le Flatpak est construit
    depuis les `.deb` **officiels épinglés par SHA-256**, signé GPG, publié sur
    GitHub Pages, puis commité seulement si le déploiement a réussi.
- **`uupd`** sur Bluefin exécute `flatpak update --user` périodiquement : le
  Flatpak est donc mis à jour tout seul.

## Permissions

Le sandbox est volontairement réduit au strict nécessaire (contrairement au
manifeste Flathub upstream qui donne tout le home, les disques externes et
`flatpak-spawn --host`) :

```yaml
finish-args:
  # GUI de bureau uniquement
  - --share=ipc
  - --socket=fallback-x11
  - --socket=wayland
  - --socket=pulseaudio
  - --device=dri
  - --share=network
  # Fichiers de travail : uniquement ~/Documents (au lieu de tout le home)
  - --filesystem=xdg-documents
  # Données OpenDesign (projets + dossier temporaire du pont)
  - --filesystem=~/.var/app/app.nexu.OpenDesign/data
  # Commandes avec les outils hôtes (agent de code normal)
  - --talk-name=org.freedesktop.Flatpak
  - --env=XCURSOR_PATH=/run/host/user-share/icons:/run/host/share/icons
```

- **Pas de `--filesystem=home`** : `~/.ssh`, `~/.gnupg`, `~/.config`,
  `~/.local`, les `~/.var/app` des autres applications et le reste du home ne
  sont pas visibles.
- **Pas de `/media`, `/mnt`, `/run/media`** : pas d'accès aux disques externes.
- **`--talk-name=org.freedesktop.Flatpak` conservé** : c'est ce qui permet à
  l'agent de lancer des commandes avec tes outils installés sur l'hôte
  (`flatpak-spawn --host`), nécessaire au fonctionnement normal d'un agent de
  code (node, npm, `gh`, compilation, etc.). Conséquence à connaître : une
  commande hôte s'exécute avec tes droits utilisateur, donc cette permission
  est plus large que les accès fichiers ci-dessus. Pour un sandbox strict (et
  limiter l'agent aux outils embarqués : bash, git, python3, curl, ripgrep…) :
  `flatpak override --user --no-talk-name=org.freedesktop.Flatpak io.github.ysolo.OpenCode`.
- **Seule exception ciblée** : `~/.var/app/app.nexu.OpenDesign/data` en
  lecture/écriture, pour qu'OpenDesign et OpenCode (Flatpak) voient les mêmes
  projets et le même dossier temporaire (`~/.var/app` d'une autre app est
  masqué par Flatpak par défaut).
- OpenDesign garde `--talk-name=org.freedesktop.Flatpak` de son côté : c'est
  lui qui lance `flatpak run … io.github.ysolo.OpenCode` via
  `flatpak-spawn --host`, et il n'a toujours aucun accès direct aux fichiers.

Pour ouvrir un projet situé hors de `~/Documents`, ajoute le dossier au besoin :

```bash
flatpak override --user --filesystem=~/Chemin/Du/Projet io.github.ysolo.OpenCode
flatpak kill io.github.ysolo.OpenCode   # puis relancer OpenCode
```

## Chaîne de confiance

| Élément | Qui le contrôle / ce qui est vérifié |
|---|---|
| Code applicatif | `.deb` officiels OpenCode (`opencode.ai/files/bin/<version>/…`), URL et SHA-256 fournis par l'API de mise à jour officielle et épinglés dans le manifeste. |
| Packaging | Manifeste de ce dépôt, adapté du manifeste public `flathub/ai.opencode.opencode` (MIT), avec les fichiers CLI/i18n manquants. |
| Signature du dépôt | Clé GPG dédiée, clé privée uniquement dans les secrets Actions (`GPG_PRIVATE_KEY`, `GPG_KEY_ID`) ; clé publique dans `opencode.flatpakrepo`. |
| Hébergement | GitHub Pages pour le dépôt Flatpak. |
| Git embarqué | Tarball officiel du noyau `git-2.98.0.tar.gz`, SHA-256 épinglé dans le manifeste. |

Ce que cela **ne garantit pas** :

- OpenCode n'est pas affilié à ce dépôt ;
- le paquet Flathub officiel peut être corrigé un jour : ce dépôt pourra alors
  être abandonné au profit de `ai.opencode.opencode` ;
- une mise à jour upstream peut casser le packaging (le workflow échoue avant
  publication, l'ancienne version reste servie).

## Réparer / revenir en arrière

1. **Relancer le workflow** : *Actions* → *Build and publish OpenCode Flatpak*
   → *Run workflow* avec `force` pour reconstruire même si `VERSION` est à jour.
   Sans `force`, il ne fait rien tant que l'API n'annonce pas une nouvelle
   version.
2. **Revenir à une version précédente** : `git log` pour retrouver un commit
   antérieur du manifeste + `VERSION`, `git checkout <commit> -- io.github.ysolo.OpenCode.yml metainfo.xml VERSION`,
   puis relancer le workflow avec `force` et committer. (Les anciens `.deb`
   restent disponibles sur `opencode.ai/files/bin/<version>/…`.)
3. **Vérifier localement** :
   ```bash
   flatpak run --user --command=opencode-cli io.github.ysolo.OpenCode --version
   flatpak run --user io.github.ysolo.OpenCode
   ```
4. **Reconstruire en local** :
   ```bash
   flatpak install --user --noninteractive -y flathub \
     org.freedesktop.Platform/x86_64/26.08 org.freedesktop.Sdk/x86_64/26.08 \
     org.freedesktop.Sdk.Extension.rust-stable/x86_64/26.08 \
     org.electronjs.Electron2.BaseApp/x86_64/26.08
   flatpak-builder --user --force-clean --disable-rofiles-fuse --install \
     build-dir io.github.ysolo.OpenCode.yml
   ```

## Dépannage

- **L'app desktop dit « OpenCode CLI executable not found »** : vérifier
  `flatpak run --user --command=opencode-cli io.github.ysolo.OpenCode --version`.
  Si KO, réinstaller (`flatpak reinstall --user io.github.ysolo.OpenCode`) ou
  relancer le workflow.
- **OpenCode n'apparaît pas dans OpenDesign** : vérifier que le pont du Flatpak
  OpenDesign pointe sur le bon ID (`io.github.ysolo.OpenCode`) puis
  *IA locale → Réanalyser* dans OpenDesign.
- **Conflit avec l'OpenCode hôte** : après migration, supprimer l'ancienne
  installation (`~/.local/bin/opencode-desktop.AppImage`,
  `~/.local/share/rune-opencode.stable/`, `~/.config/opencode`,
  `~/.local/share/opencode`, `~/.local/state/opencode`, `~/.cache/opencode`).

## Désinstallation

```bash
flatpak uninstall --user --delete-data io.github.ysolo.OpenCode
flatpak remote-delete --user opencode
```

## Notes de version

- Version épinglée actuelle : **2.7.0** (CLI `opencode v2.7.0`, git 2.98.0).
