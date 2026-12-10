#!/bin/bash
set -e

REPO_URL="https://github.com/smartlegionlab/smart-limit-monitor-py.git"
APP_NAME="Smart Limit Monitor"
APP_ID="smart-limit-monitor"
INSTALL_DIR="$HOME/.local/share/$APP_ID"
VENV_DIR="$INSTALL_DIR/venv"
BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/$APP_ID"
APPS_DIR="$HOME/.local/share/applications"
MENU_ENTRY="$APPS_DIR/$APP_ID.desktop"
DESKTOP_FILE="$APP_ID.desktop"
CONFIG_DIR="$HOME/.config/$APP_ID"
CACHE_DIR="$HOME/.cache/$APP_ID"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m'

info()  { echo -e "${GREEN}==>${NC} $*"; }
warn()  { echo -e "${YELLOW}==>${NC} $*"; }
error() { echo -e "${RED}==>${NC} $*" >&2; }
step()  { echo -e "${BOLD}${BLUE}[*]${NC} $*"; }

trap 'error "Installation aborted"; exit 1' ERR

banner() {
    echo ""
    echo -e "${BOLD}${GREEN}==========================================${NC}"
    echo -e "${BOLD}${GREEN}  Smart Limit Monitor - Installer${NC}"
    echo -e "${BOLD}${GREEN}==========================================${NC}"
    echo ""
}

banner

echo "This installer will:"
echo "  1. Download the application source code"
echo "  2. Install it to:  $INSTALL_DIR"
echo "  3. Create a Python virtual environment and install dependencies"
echo "  4. Add the launcher $LAUNCHER"
echo "  5. Register the app in your application menu"
echo "  6. Optionally create a shortcut on your Desktop"
echo ""
echo -e "Your data will be stored separately in:"
echo -e "  ${BOLD}$CONFIG_DIR${NC}"
echo -e "  ${BOLD}$CACHE_DIR${NC}"
echo ""

step "Checking Python..."
if ! command -v python3 >/dev/null 2>&1; then
    error "python3 is required but not installed."
    exit 1
fi
PY_VER="$(python3 --version 2>&1)"
info "Found: $PY_VER"
PY_OK="$(python3 -c 'import sys; print(1 if sys.version_info >= (3, 10) else 0)' 2>/dev/null || echo 0)"
if [ "$PY_OK" != "1" ]; then
    error "Python 3.10 or newer is required."
    exit 1
fi

step "Checking git..."
if ! command -v git >/dev/null 2>&1; then
    error "git is required but not installed."
    exit 1
fi
info "git found."

LOCAL_SOURCE=0
SOURCE_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd || true)"
if [ -n "$SOURCE_DIR" ] && [ -f "$SOURCE_DIR/app.py" ] && [ -d "$SOURCE_DIR/smart_limit_monitor" ]; then
    LOCAL_SOURCE=1
    info "Using local source: $SOURCE_DIR"
else
    step "Cloning repository..."
    SOURCE_DIR="$(mktemp -d)"
    info "From: $REPO_URL"
    info "Into: $SOURCE_DIR"
    git clone --depth 1 "$REPO_URL" "$SOURCE_DIR" >/dev/null 2>&1
    info "Repository cloned."
fi

cleanup_source() {
    if [ "$LOCAL_SOURCE" = "0" ] && [ -d "$SOURCE_DIR" ]; then
        rm -rf "$SOURCE_DIR"
    fi
}
trap 'cleanup_source; error "Installation aborted"; exit 1' ERR

step "Preparing install directory..."
if [ -d "$INSTALL_DIR" ]; then
    warn "Existing install found - removing it first."
    rm -rf "$INSTALL_DIR"
fi
mkdir -p "$INSTALL_DIR"
info "Install directory: $INSTALL_DIR"

step "Copying application files..."
cp "$SOURCE_DIR/app.py" "$INSTALL_DIR/"
if [ ! -d "$SOURCE_DIR/smart_limit_monitor" ]; then
    error "Package directory smart_limit_monitor is missing."
    exit 1
fi
cp -r "$SOURCE_DIR/smart_limit_monitor" "$INSTALL_DIR/"
cp "$SOURCE_DIR/requirements.txt" "$INSTALL_DIR/"
for name in README.md LICENSE DISCLAIMER.md; do
    if [ -f "$SOURCE_DIR/$name" ]; then
        cp "$SOURCE_DIR/$name" "$INSTALL_DIR/"
    fi
done
info "Files copied."

step "Creating virtual environment..."
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip >/dev/null 2>&1
"$VENV_DIR/bin/pip" install -r "$INSTALL_DIR/requirements.txt" >/dev/null 2>&1
info "Dependencies installed."

step "Preparing icon..."
ICON_PATH="$INSTALL_DIR/smart_limit_monitor/data/icons/icon.png"
if [ ! -f "$ICON_PATH" ]; then
    ICON_PATH="applications-development"
    warn "Project icon not found, the theme icon $ICON_PATH is used."
fi

step "Creating launcher..."
mkdir -p "$BIN_DIR"
cat > "$LAUNCHER" <<LAUNCHER_ENTRY
#!/bin/sh
cd "$INSTALL_DIR" || exit 1
exec "$VENV_DIR/bin/python" -m smart_limit_monitor "\$@"
LAUNCHER_ENTRY
chmod +x "$LAUNCHER"
info "Launcher created: $LAUNCHER"
case ":$PATH:" in
    *":$BIN_DIR:"*) info "$BIN_DIR is in PATH" ;;
    *) warn "$BIN_DIR is not in PATH, run the app as $LAUNCHER" ;;
esac

step "Registering application menu entry..."
mkdir -p "$APPS_DIR"
cat > "$MENU_ENTRY" <<DESKTOP_ENTRY
[Desktop Entry]
Type=Application
Name=$APP_NAME
Comment=API balance monitor
Exec=$LAUNCHER
Icon=$ICON_PATH
Terminal=false
Categories=Utility;Network;
DESKTOP_ENTRY
chmod +x "$MENU_ENTRY"
info "Menu entry created: $MENU_ENTRY"

DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ "${SMART_LIMIT_MONITOR_CREATE_DESKTOP_SHORTCUT:-0}" = "1" ] && [ -d "$DESKTOP_DIR" ]; then
    step "Creating Desktop shortcut..."
    cp "$MENU_ENTRY" "$DESKTOP_DIR/$DESKTOP_FILE"
    chmod +x "$DESKTOP_DIR/$DESKTOP_FILE"
    info "Desktop shortcut created: $DESKTOP_DIR/$DESKTOP_FILE"
else
    info "Desktop shortcut skipped. Set SMART_LIMIT_MONITOR_CREATE_DESKTOP_SHORTCUT=1 to enable."
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

cleanup_source

echo ""
echo -e "${BOLD}${GREEN}==========================================${NC}"
echo -e "${BOLD}${GREEN}  Installation complete${NC}"
echo -e "${BOLD}${GREEN}==========================================${NC}"
echo ""
echo "  Application:      $INSTALL_DIR"
echo "  Virtual env:      $VENV_DIR"
echo "  Launcher:         $LAUNCHER"
echo "  Menu entry:       $MENU_ENTRY"
echo "  Your config:      $CONFIG_DIR"
echo "  Your cache:       $CACHE_DIR"
echo ""
echo "  Launch: $APP_ID"
echo "  Or:     Application menu -> \"$APP_NAME\""
echo ""
echo "  Uninstall:"
echo "  curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-limit-monitor-py/master/uninstall.sh | bash"
echo ""
