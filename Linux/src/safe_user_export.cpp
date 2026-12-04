#include "safe_user_export.h"

#include <QFileInfo>
#include <QIODevice>
#include <QSaveFile>

namespace webcom::linuxhost {
namespace {
bool Fail(QString* error, const QString& message) {
    if (error) *error = message;
    return false;
}
}

bool SaveUserExportAtomically(const QString& destination, const QByteArray& payload,
                              QString* error, qint64 maxBytes) {
    if (error) error->clear();
    if (destination.isEmpty() || payload.isEmpty() || maxBytes <= 0 ||
        static_cast<qint64>(payload.size()) > maxBytes) {
        return Fail(error, QStringLiteral("Export is empty, oversized, or has no destination."));
    }
    const QFileInfo target(destination);
    if (!target.isAbsolute() || target.isDir() || target.isSymbolicLink()) {
        return Fail(error, QStringLiteral("Export destination must be an absolute regular file path, not a directory or symlink."));
    }
    const QFileInfo parent(target.absolutePath());
    if (!parent.exists() || !parent.isDir()) {
        return Fail(error, QStringLiteral("Export destination directory does not exist."));
    }
    QSaveFile staged(target.absoluteFilePath());
    staged.setDirectWriteFallback(false);
    if (!staged.open(QIODevice::WriteOnly)) {
        return Fail(error, staged.errorString());
    }
    if (staged.write(payload) != payload.size()) {
        const QString message = staged.errorString();
        staged.cancelWriting();
        return Fail(error, message.isEmpty() ? QStringLiteral("Export write failed.") : message);
    }
    if (!staged.commit()) {
        return Fail(error, staged.errorString());
    }
    return true;
}

} // namespace webcom::linuxhost
