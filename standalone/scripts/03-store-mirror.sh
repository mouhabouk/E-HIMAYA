#!/usr/bin/env bash
# 03 · Copy the signed store to a folder: a USB disk for a platform without Internet, or the web root of the store server.
#   ./scripts/03-store-mirror.sh /media/usb/ehimaya-store
# On the platform: EH_STORE=/media/usb/ehimaya-store in /etc/ehimaya/ehimaya.env, then restart the service.
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=${1:?destination folder}
mkdir -p "$DEST/packages"
cp store/catalogue.json store/catalogue.sig "$DEST/"
cp -n store/packages/*.zip "$DEST/packages/"
cp keys/store.pub "$DEST/store.pub"
[ ! -f keys/store-backup.pub ] || cp keys/store-backup.pub "$DEST/store-backup.pub"
( cd "$DEST" && sha256sum catalogue.json catalogue.sig packages/*.zip > SHA256SUMS )
echo "store copied to $DEST ($(ls "$DEST/packages" | wc -l) packages)"
