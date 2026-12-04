#!/usr/bin/env bash
set -euo pipefail

WP_PLUGINS="$HOME/public_html/wp-content/plugins"
if [ -d "$WP_PLUGINS" ]; then
  /bin/mkdir -p "$WP_PLUGINS/hotel-sunplaza-erp-bridge"
  /bin/cp -R wordpress/hotel-sunplaza-erp-bridge/* "$WP_PLUGINS/hotel-sunplaza-erp-bridge/"
fi
