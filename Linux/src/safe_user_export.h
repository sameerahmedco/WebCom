#pragma once

#include <QByteArray>
#include <QString>
#include <QtGlobal>

namespace webcom::linuxhost {

// User-selected exports are committed via a unique, same-directory QSaveFile
// staging file. A failed write cannot truncate an existing PDF or screenshot.
// Never enable QSaveFile's unsafe direct-write fallback for user exports.
bool SaveUserExportAtomically(const QString& destination,
                              const QByteArray& payload,
                              QString* error = nullptr,
                              qint64 maxBytes = 64LL * 1024 * 1024);

} // namespace webcom::linuxhost
