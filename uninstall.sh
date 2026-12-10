#!/bin/bash
set -e

APP_ID="smart-limit-monitor"
INSTALL_DIR="$HOME/.local/share/$APP_ID"
LAUNCHER="$HOME/.local/bin/$APP_ID"
APPS_DIR="$HOME/.local/share/applications"
MENU_ENTRY="$APPS_DIR/$APP_ID.desktop"
DESKTOP_FILE="$APP_ID.desktop"
AUTOSTART_ENTRY="$HOME/.config/autostart/$APP_ID.desktop"
CONFIG_DIR="$HOME/.config/$APP_ID"
CACHE_DIR="$HOME/.cache/$APP_ID"
PURGE="${1:-}"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m'

info()  { echo -e "${GREEN}==>${NC} $*"; }
warn()  { echo -e "${YELLOW}==>${NC} $*"; }
step()  { echo -e "${BOLD}${BLUE}[*]${NC} $*"; }

echo ""
echo -e "${BOLD}${RED}==========================================${NC}"
echo -e "${BOLD}${RED}  Smart Limit Monitor - Uninstaller${NC}"
echo -e "${BOLD}${RED}==========================================${NC}"
echo ""

DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"

echo "Will remove:"
echo "  - Application:      $INSTALL_DIR"
echo "  - Launcher:         $LAUNCHER"
echo "  - Menu entry:       $MENU_ENTRY"
echo "  - Desktop shortcut: $DESKTOP_DIR/$DESKTOP_FILE"
echo "  - Autostart entry:  $AUTOSTART_ENTRY"
echo ""
echo -e "${BOLD}${GREEN}Your API key, settings and history are NOT touched.${NC}"
echo "  $CONFIG_DIR"
echo "  $CACHE_DIR"
echo ""

step "Stopping running instances..."
pkill -f "$INSTALL_DIR/smart_limit_monitor" >/dev/null 2>&1 || true

step "Removing application files..."
if [ -d "$INSTALL_DIR" ]; then
    rm -rf "$INSTALL_DIR"
    info "Removed: $INSTALL_DIR"
else
    warn "Not found: $INSTALL_DIR"
fi

step "Removing launcher..."
if [ -f "$LAUNCHER" ]; then
    rm -f "$LAUNCHER"
    info "Removed: $LAUNCHER"
else
    warn "Not found: $LAUNCHER"
fi

step "Removing menu entry..."
if [ -f "$MENU_ENTRY" ]; then
    rm -f "$MENU_ENTRY"
    info "Removed: $MENU_ENTRY"
else
    warn "Not found: $MENU_ENTRY"
fi

step "Removing Desktop shortcut..."
if [ -f "$DESKTOP_DIR/$DESKTOP_FILE" ]; then
    rm -f "$DESKTOP_DIR/$DESKTOP_FILE"
    info "Removed: $DESKTOP_DIR/$DESKTOP_FILE"
else
    warn "Not found: $DESKTOP_DIR/$DESKTOP_FILE"
fi

step "Removing autostart entry..."
if [ -f "$AUTOSTART_ENTRY" ]; then
    rm -f "$AUTOSTART_ENTRY"
    info "Removed: $AUTOSTART_ENTRY"
else
    warn "Not found: $AUTOSTART_ENTRY"
fi

if [ "$PURGE" = "--purge" ]; then
    step "Removing user data (--purge)..."
    rm -rf "$CONFIG_DIR" "$CACHE_DIR"
    info "Removed: $CONFIG_DIR"
    info "Removed: $CACHE_DIR"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo ""
info "Uninstallation complete."
if [ "$PURGE" != "--purge" ]; then
    echo "  User data remains in: $CONFIG_DIR and $CACHE_DIR"
    echo "  Run with --purge to remove it as well."
fi
echo ""
