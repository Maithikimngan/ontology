#!/bin/zsh
# Bật/tắt dịch vụ nền (launchd) để Ontology Studio tự chạy khi đăng nhập máy.
#   scripts/service.sh install   cài và bật
#   scripts/service.sh restart   khởi động lại (sau khi sửa code)
#   scripts/service.sh uninstall gỡ
LABEL=com.ngan.ontology-studio
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DIR="${0:A:h}/.."
DIR="${DIR:A}"
case "$1" in
  install)
    mkdir -p "$HOME/Library/Logs"
    cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$DIR/scripts/run.sh</string></array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/ontology-studio.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/ontology-studio.log</string>
</dict></plist>
PL
    launchctl bootout gui/$(id -u)/$LABEL 2>/dev/null
    launchctl bootstrap gui/$(id -u) "$PLIST" && echo "Đã bật: http://127.0.0.1:8030" ;;
  restart) launchctl kickstart -k gui/$(id -u)/$LABEL ;;
  uninstall) launchctl bootout gui/$(id -u)/$LABEL; rm -f "$PLIST"; echo "Đã gỡ." ;;
  *) echo "Dùng: $0 install|restart|uninstall"; exit 1 ;;
esac
