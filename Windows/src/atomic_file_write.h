#pragma once

// Fail-closed, same-directory replacement for small private WebCom state files.
// Never delete the destination to make a replacement succeed; a failed write
// must not erase the previous update/consent state.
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
#include <cstdio>
#include <fcntl.h>
#include <unistd.h>
#endif

namespace webcom {

inline bool AtomicWritePrivateTextFile(const std::filesystem::path& destination,
                                       std::string_view content, std::string* error,
                                       std::string_view name) {
    auto fail = [&](std::string_view reason) {
        if (error) *error = "Could not save " + std::string(name) + ": " + std::string(reason);
        return false;
    };
    // These files hold bounded configuration, never downloaded web content.
    if (destination.empty() || destination.filename().empty() || content.size() > 1024 * 1024)
        return fail("invalid path or size");
    std::error_code ec;
    std::filesystem::create_directories(destination.parent_path(), ec);
    if (ec) return fail("data directory unavailable");
    static std::atomic<unsigned long long> sequence{0};
#ifdef _WIN32
    const auto temporary = destination.wstring() + L".tmp-" + std::to_wstring(GetCurrentProcessId()) +
                           L"-" + std::to_wstring(GetTickCount64()) + L"-" +
                           std::to_wstring(sequence.fetch_add(1, std::memory_order_relaxed));
    HANDLE file = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                              FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return fail("cannot create private temporary file");
    DWORD written = 0;
    bool ok = WriteFile(file, content.data(), static_cast<DWORD>(content.size()), &written, nullptr) &&
              written == content.size();
    if (ok) ok = FlushFileBuffers(file) != FALSE;
    if (!CloseHandle(file)) ok = false;
    if (ok) ok = MoveFileExW(temporary.c_str(), destination.c_str(),
                              MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != FALSE;
    if (!ok) { DeleteFileW(temporary.c_str()); return fail("atomic replacement failed"); }
#else
    const auto temporary = destination.string() + ".tmp-" + std::to_string(getpid()) + "-" +
                           std::to_string(sequence.fetch_add(1, std::memory_order_relaxed));
    const int file = open(temporary.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (file < 0) return fail("cannot create private temporary file");
    bool ok = true;
    std::size_t offset = 0;
    while (offset < content.size()) {
        const auto n = write(file, content.data() + offset, content.size() - offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) { ok = false; break; }
        offset += static_cast<std::size_t>(n);
    }
    if (ok) ok = fsync(file) == 0;
    if (close(file) != 0) ok = false;
    // POSIX rename atomically replaces a regular file. In particular, it cannot
    // replace a directory; do not remove that directory to force the operation.
    if (ok) ok = rename(temporary.c_str(), destination.c_str()) == 0;
    if (!ok) { unlink(temporary.c_str()); return fail("atomic replacement failed"); }
#endif
    return true;
}

} // namespace webcom
