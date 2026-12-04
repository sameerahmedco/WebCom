#include "safe_user_export.h"

#include <QByteArray>
#include <QFile>
#include <QFileInfo>
#include <QTemporaryDir>
#include <QString>
#include <QDir>
#include <iostream>

using webcom::linuxhost::SaveUserExportAtomically;

namespace {
QByteArray ReadFile(const QString& path) {
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) return {};
    return file.readAll();
}
bool WriteFile(const QString& path, const QByteArray& bytes) {
    QFile file(path);
    return file.open(QIODevice::WriteOnly) && file.write(bytes) == bytes.size();
}
}

int main() {
    QTemporaryDir temp;
    if (!temp.isValid()) return 1;
    const QString target = temp.path() + "/export.pdf";
    const QByteArray old("OLD-DOCUMENT-UNCHANGED");
    const QByteArray fresh("%PDF-1.7\nNEW-DOCUMENT");
    if (!WriteFile(target, old)) return 2;
    QString error;
    if (SaveUserExportAtomically(target, {}, &error) || ReadFile(target) != old) return 3;
    if (SaveUserExportAtomically(target, fresh, &error, 4) || ReadFile(target) != old) return 4;
    if (!SaveUserExportAtomically(target, fresh, &error) || ReadFile(target) != fresh) return 5;
    if (!WriteFile(target + ".tmp", QByteArray("OTHER-TEMP-FILE"))) return 6;
    if (!SaveUserExportAtomically(target, old, &error) ||
        ReadFile(target) != old || ReadFile(target + ".tmp") != "OTHER-TEMP-FILE") return 7;
    if (SaveUserExportAtomically(temp.path(), fresh, &error) || ReadFile(target) != old) return 8;
    const QString invalid = target + "/cannot-save.png";
    if (SaveUserExportAtomically(invalid, fresh, &error) || ReadFile(target) != old) return 9;
    const QString missing = temp.path() + "/missing/cannot-save.png";
    if (SaveUserExportAtomically(missing, fresh, &error) || QFileInfo::exists(missing)) return 10;
    const QString symlink = temp.path() + "/alias.pdf";
    if (!QFile::link(target, symlink)) return 11;
    if (SaveUserExportAtomically(symlink, fresh, &error) || ReadFile(target) != old) return 12;
    if (SaveUserExportAtomically(QStringLiteral("relative-export.png"), fresh, &error)) return 13;
    const QString newFile = temp.path() + "/new-screenshot.png";
    const QByteArray png("\x89PNG\r\n\x1a\n", 8);
    if (!SaveUserExportAtomically(newFile, png, &error) || ReadFile(newFile) != png) return 14;
    std::cout << "Qt native atomic user-export tests passed\n";
    return 0;
}
