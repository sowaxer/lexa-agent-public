# Lexa packages: how to cut a release

For whoever maintains Lexa. Three steps:

1. Bump the number in `VERSION` (for example `1.4.0` → `1.4.1`) and add it to `CHANGELOG.md`.
2. Export to `lexa-agent-public` (the public repo, `main` branch).
3. Done. CI (`.github/workflows/publicar.yml`) builds `lexa.deb`, `lexa.rpm` and the pacman package, signs them, updates the repositories on GitHub Pages (`apt/`, `rpm/` and the pacman one; old versions are kept) and creates the `v<VERSION>` release.

A few minutes later users get the new version through their system updater. If you don't bump `VERSION`, nobody gets a new version.

## Good to know

- Fixed links: `https://github.com/vurix-research/lexa-agent-public/releases/latest/download/lexa.deb` and `.../lexa.rpm`.
- The workflow needs the secret `LEXA_GPG_PRIVADA` (a private key without a passphrase, the one matching `lexa-firma.asc`, fingerprint `62B776C648B78D4FD892C2A25B6505C18F40D566`) and GitHub Pages publishing the `gh-pages` branch.
- To test without building packages: `packaging/test-armar.sh` (or `packaging/armar.sh --solo-arbol /tmp/x`). Building them for real needs `dpkg-deb` and `rpmbuild`: `packaging/armar.sh`.
- The package's menu entry is called `flow-lexa.desktop`, the same name `install.sh` creates in `~/.local/share/applications`. With Lexa already installed you don't get two "Lexa" icons.
- `lexa-iniciar` installs Lexa the first time it runs, without downloading Lexa from the internet. If the package carries a newer version, the app offers the update (it reads the local package, no internet) and installs it with its button.
- Fedora and openSUSE: the .rpm imports its key when installed (`%posttrans`, deferred with systemd-run). Without that, PackageKit and Discover silently skip new versions.
- Private key backup: keep it outside the repo (offline backup) and as the `LEXA_GPG_PRIVADA` secret on GitHub, never in any repo. If it is lost you have to create a new one, and users would have to reinstall the package.
- To test in a VM: build the packages and repositories inside an Ubuntu, Mint or Fedora VM and serve them over local HTTP.
