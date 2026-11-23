#pragma once

#include <QString>

namespace webcom::linuxhost {

struct DefaultBrowserStatus {
    bool xdg_settings_available = false;
    bool desktop_entry_installed = false;
    bool is_default = false;
    QString current_desktop;
    QString detail;
};

QString DesktopEntryId();
QString UserDesktopEntryPath();
DefaultBrowserStatus QueryDefaultBrowser();
bool RequestDefaultBrowser(QString* error = nullptr);

} // namespace webcom::linuxhost
