#include "linux_desktop_integration.h"

#include <QDir>
#include <QFileInfo>
#include <QProcess>
#include <QStandardPaths>

namespace webcom::linuxhost {
namespace {

QString XdgDataHome() {
    const auto configured = qEnvironmentVariable("XDG_DATA_HOME").trimmed();
    if (!configured.isEmpty()) return configured;
    return QDir::homePath() + QStringLiteral("/.local/share");
}

bool Run(const QString& program, const QStringList& arguments, QString* output, QString* error) {
    QProcess process;
    process.setProcessChannelMode(QProcess::SeparateChannels);
    process.start(program, arguments);
    if (!process.waitForStarted(3000)) {
        if (error) *error = QStringLiteral("Could not start %1.").arg(program);
        return false;
    }
    if (!process.waitForFinished(6000)) {
        process.kill();
        process.waitForFinished(1000);
        if (error) *error = QStringLiteral("%1 did not finish in time.").arg(program);
        return false;
    }
    if (output) *output = QString::fromUtf8(process.readAllStandardOutput()).trimmed();
    if (process.exitStatus() != QProcess::NormalExit || process.exitCode() != 0) {
        auto detail = QString::fromUtf8(process.readAllStandardError()).trimmed();
        if (detail.isEmpty()) detail = QStringLiteral("exit code %1").arg(process.exitCode());
        if (error) *error = QStringLiteral("%1 failed: %2").arg(program, detail);
        return false;
    }
    return true;
}

bool DesktopEntryInstalled() {
    const auto user = UserDesktopEntryPath();
    if (QFileInfo::exists(user)) return true;
    for (const auto& root : {QStringLiteral("/usr/local/share/applications"), QStringLiteral("/usr/share/applications")}) {
        if (QFileInfo::exists(root + QLatin1Char('/') + DesktopEntryId())) return true;
    }
    return false;
}

} // namespace

QString DesktopEntryId() { return QStringLiteral("webcom.desktop"); }
QString UserDesktopEntryPath() { return XdgDataHome() + QStringLiteral("/applications/") + DesktopEntryId(); }

DefaultBrowserStatus QueryDefaultBrowser() {
    DefaultBrowserStatus status;
    const auto xdg = QStandardPaths::findExecutable(QStringLiteral("xdg-settings"));
    status.xdg_settings_available = !xdg.isEmpty();
    status.desktop_entry_installed = DesktopEntryInstalled();
    if (!status.xdg_settings_available) {
        status.detail = QStringLiteral("xdg-settings is not available on this desktop.");
        return status;
    }
    QString output;
    QString error;
    if (!Run(xdg, {QStringLiteral("get"), QStringLiteral("default-web-browser")}, &output, &error)) {
        status.detail = error;
        return status;
    }
    status.current_desktop = output;
    status.is_default = output.compare(DesktopEntryId(), Qt::CaseInsensitive) == 0;
    status.detail = status.is_default
        ? QStringLiteral("WebCom currently handles the desktop's web-browser association.")
        : output.isEmpty() ? QStringLiteral("No default web browser was reported by xdg-settings.")
                           : QStringLiteral("Current default: %1").arg(output);
    return status;
}

bool RequestDefaultBrowser(QString* error) {
    if (error) error->clear();
    const auto xdg = QStandardPaths::findExecutable(QStringLiteral("xdg-settings"));
    if (xdg.isEmpty()) {
        if (error) *error = QStringLiteral("xdg-settings is not available. Use your desktop's Default Applications settings instead.");
        return false;
    }
    if (!DesktopEntryInstalled()) {
        if (error) *error = QStringLiteral("webcom.desktop is not installed. Run Linux/scripts/install-desktop.sh first, then try again.");
        return false;
    }
    QString ignored;
    QString detail;
    if (!Run(xdg, {QStringLiteral("set"), QStringLiteral("default-web-browser"), DesktopEntryId()}, &ignored, &detail)) {
        if (error) *error = detail;
        return false;
    }
    const auto status = QueryDefaultBrowser();
    if (!status.is_default) {
        if (error) *error = status.detail.isEmpty()
            ? QStringLiteral("The desktop did not confirm WebCom as the default browser.") : status.detail;
        return false;
    }
    return true;
}

} // namespace webcom::linuxhost
