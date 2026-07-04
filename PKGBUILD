# Maintainer: Kamikaze Joe <kamikazejoe@gmail.com>
pkgname=dailybrief
pkgver=0.1.0
pkgrel=1
pkgdesc="Plugin-based daily briefing generator (calendars, weather, tasks, and more)"
arch=('any')
url="https://github.com/kamikazejoe/dailybrief"
license=('MIT')
depends=(
    'python'
    'python-requests'
    'python-yaml'
    'python-feedparser'
    'python-icalendar'
    'python-vobject'
    'python-caldav'
    'python-astral'
    'python-msal'
    'python-niquests'
)
source=("$pkgname-$pkgver.tar.gz::https://github.com/kamikazejoe/dailybrief/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('SKIP')  # run `updpkgsums` after the first tagged release

package() {
    cd "$srcdir/$pkgname-$pkgver"

    install -d "$pkgdir/usr/lib/$pkgname"
    cp -r plugins "$pkgdir/usr/lib/$pkgname/"
    install -Dm644 dailybrief.py "$pkgdir/usr/lib/$pkgname/dailybrief.py"

    install -Dm644 config-sample.yaml "$pkgdir/usr/share/doc/$pkgname/config-sample.yaml"
    install -Dm644 secrets.yaml.sample "$pkgdir/usr/share/doc/$pkgname/secrets.yaml.sample"
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"

    install -Dm644 systemd/dailybrief.timer "$pkgdir/usr/lib/systemd/user/dailybrief.timer"
    sed 's|%h/.local/bin/dailybrief|/usr/bin/dailybrief|' \
        systemd/dailybrief.service > "$pkgdir/usr/lib/systemd/user/dailybrief.service"
    chmod 644 "$pkgdir/usr/lib/systemd/user/dailybrief.service"

    install -Dm755 /dev/stdin "$pkgdir/usr/bin/dailybrief" <<'EOF'
#!/usr/bin/env bash
config="${XDG_CONFIG_HOME:-$HOME/.config}/dailybrief/config.yaml"
exec /usr/bin/python3 /usr/lib/dailybrief/dailybrief.py -c "$config" "$@"
EOF
}
