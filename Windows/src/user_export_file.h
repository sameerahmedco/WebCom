#pragma once

// Complete-or-no-change writes for user-selected Reader and support exports.
// Unlike private settings, exports may be several MiB and their parent folder
// must already exist (the Save As dialog chooses it). An interrupted write must
// never truncate or delete a document the user elected to replace.
#include <atomic>
#include <filesystem>
#include <string>
#include <string_view>
#include <system_error>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <cerrno>
#include <fcntl.h>
#include <unistd.h>
#endif

namespace webcom {

inline bool SaveUserExportAtomically(const std::filesystem::path& destination,
                                     std::string_view bytes, std::string* error = nullptr) {
    auto fail = [&](const char* reason) {
        if (error) *error = reason;
        return false;
    };
    constexpr std::size_t kMaximumExportBytes = 32u * 1024u * 1024u;
    if (destination.empty() || destination.filename().empty() ||
        destination.parent_path().empty() || bytes.size() > kMaximumExportBytes) {
        return fail("Invalid export path or file size");
    }
    std::error_code ec;
    if (!std::filesystem::is_directory(destination.parent_path(), ec) || ec) {
        return fail("The selected export directory is unavailable");
    }

    static std::atomic<unsigned long long> sequence{0};
#ifdef _WIN32
    const auto temp = destination.wstring() + L".webcom-export-" +
        std::to_wstring(GetCurrentProcessId()) + L"-" +
        std::to_wstring(GetTickCount64()) + L"-" +
        std::to_wstring(sequence.fetch_add(1, std::memory_order_relaxed));
    HANDLE handle = CreateFileW(temp.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                                FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle == INVALID_HANDLE_VALUE) return fail("Could not open a new temporary export file");
    DWORD written = 0;
    bool ok = WriteFile(handle, bytes.data(), static_cast<DWORD>(bytes.size()), &written, nullptr) != FALSE &&
              written == bytes.size();
    if (ok) ok = FlushFileBuffers(handle) != FALSE;
    if (CloseHandle(handle) == 0) ok = false;
    if (ok) ok = MoveFileExW(temp.c_str(), destination.c_str(),
                              MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != FALSE;
    if (!ok) {
        DeleteFileW(temp.c_str());
        return fail("Could not finish the export without changing the original file");
    }
#else
    const auto temp = destination.string() + ".webcom-export-" +
        std::to_string(getpid()) + "-" +
        std::to_string(sequence.fetch_add(1, std::memory_order_relaxed));
    const int handle = open(temp.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (handle < 0) return fail("Could not open a new temporary export file");
    bool ok = true;
    std::size_t offset = 0;
    while (offset < bytes.size()) {
        const auto count = write(handle, bytes.data() + offset, bytes.size() - offset);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { ok = false; break; }
        offset += static_cast<std::size_t>(count);
    }
    if (ok) ok = fsync(handle) == 0;
    if (close(handle) != 0) ok = false;
    if (ok) ok = rename(temp.c_str(), destination.c_str()) == 0;
    if (!ok) {
        unlink(temp.c_str());
        return fail("Could not finish the export without changing the original file");
    }
#endif
    if (error) error->clear();
    return true;
}

} // namespace webcom
