#include "profile_backup_model.h"
#include "core.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <charconv>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <optional>
#include <sstream>
#include <system_error>
#include <unordered_set>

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
namespace {

constexpr std::string_view Header = "WEBCOM_PROFILE_BACKUP\t1";
constexpr std::uintmax_t MaxArchiveBytes = 16u * 1024u * 1024u;
constexpr std::uintmax_t MaxEntryBytes = 8u * 1024u * 1024u;
constexpr std::size_t MaxEntries = 16;
static std::atomic<unsigned long long> g_sequence{0};

bool Fail(std::string* error, std::string message) {
    if (error) *error = std::move(message);
    return false;
}

std::string LowerAscii(std::string value) {
    for (char& c : value) if (c >= 'A' && c <= 'Z') c = static_cast<char>(c + ('a' - 'A'));
    return value;
}

std::filesystem::path HistoryPath(const std::filesystem::path& root, std::string_view profile) {
    const auto hash = static_cast<unsigned long long>(std::hash<std::string>{}(std::string(profile)));
    std::ostringstream name; name << "history-" << std::hex << hash << ".tsv";
    return root / name.str();
}

std::filesystem::path DownloadsPath(const std::filesystem::path& root, std::string_view profile) {
    const auto hash = static_cast<unsigned long long>(std::hash<std::string>{}(std::string(profile)));
    std::ostringstream name; name << "downloads-" << std::hex << hash << ".tsv";
    return root / name.str();
}

std::filesystem::path MetadataPath(const std::filesystem::path& root,
                                   std::string_view profile,
                                   std::string_view id) {
    const auto lower = LowerAscii(std::string(profile));
    if (id == "appearance") return root / "Appearance" / (lower + ".v1");
    if (id == "adblock") return root / "AdBlocker" / (lower + ".v1");
    if (id == "bookmarks") return root / "Bookmarks" / (lower + ".v1");
    if (id == "bookmark_folders") return root / "BookmarkFolders" / (lower + ".v1");
    if (id == "home") return root / "Home" / (lower + ".v1");
    if (id == "performance") return root / "Performance" / (lower + ".v1");
    if (id == "search") return root / "Search" / (lower + ".v1");
    if (id == "permissions") return root / "Permissions" / (lower + ".v1");
    if (id == "sessions") return root / "Sessions" / (lower + ".v1");
    if (id == "recently_closed") return root / "Recovery" / (lower + ".recently-closed.v1");
    if (id == "history") return HistoryPath(root, profile);
    if (id == "downloads") return DownloadsPath(root, profile);
    return {};
}

constexpr std::array<std::string_view, 12> MetadataIds{
    "appearance", "adblock", "bookmarks", "bookmark_folders", "home", "performance", "search",
    "permissions", "sessions", "recently_closed", "history", "downloads"
};

bool IncludeEntry(std::string_view id, const ProfileBackupOptions& options) {
    if (options.include_browsing_activity) return true;
    return id != "permissions" && id != "recently_closed" && id != "history" && id != "downloads";
}

bool KnownId(std::string_view id) {
    return id == "state" || std::find(MetadataIds.begin(), MetadataIds.end(), id) != MetadataIds.end();
}

std::uint32_t Crc32(std::string_view bytes) {
    std::uint32_t crc = 0xffffffffu;
    for (unsigned char byte : bytes) {
        crc ^= byte;
        for (int bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

std::string Hex8(std::uint32_t value) {
    std::ostringstream out;
    out << std::hex << std::nouppercase << std::setw(8) << std::setfill('0') << value;
    return out.str();
}

bool ParseU64(std::string_view text, std::uint64_t& value) {
    value = 0;
    const auto* begin = text.data();
    const auto* end = begin + text.size();
    const auto result = std::from_chars(begin, end, value);
    return result.ec == std::errc{} && result.ptr == end;
}

bool ParseHex32(std::string_view text, std::uint32_t& value) {
    if (text.size() != 8) return false;
    value = 0;
    const auto* begin = text.data();
    const auto* end = begin + text.size();
    const auto result = std::from_chars(begin, end, value, 16);
    return result.ec == std::errc{} && result.ptr == end;
}

std::optional<std::string> ReadSmallFile(const std::filesystem::path& path,
                                         std::uintmax_t maximum,
                                         std::string* error) {
    std::error_code ec;
    const auto size = std::filesystem::file_size(path, ec);
    if (ec) return std::nullopt;
    if (size > maximum) {
        Fail(error, "Profile backup source file exceeds the allowed size.");
        return std::nullopt;
    }
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        Fail(error, "Profile backup source file could not be opened.");
        return std::nullopt;
    }
    std::string bytes(static_cast<std::size_t>(size), '\0');
    if (size && !in.read(bytes.data(), static_cast<std::streamsize>(size))) {
        Fail(error, "Profile backup source file could not be read.");
        return std::nullopt;
    }
    return bytes;
}

std::filesystem::path TemporaryDirectory(std::string_view label) {
    std::error_code ec;
    auto base = std::filesystem::temp_directory_path(ec);
    if (ec) base = std::filesystem::current_path(ec);
    const auto now = static_cast<unsigned long long>(std::chrono::steady_clock::now().time_since_epoch().count());
    return base / (std::string("WebCom-") + std::string(label) + "-" + std::to_string(now) + "-" + std::to_string(g_sequence.fetch_add(1)));
}

struct TempDirectory {
    std::filesystem::path path;
    ~TempDirectory() { std::error_code ec; if (!path.empty()) std::filesystem::remove_all(path, ec); }
};

bool WriteBytes(const std::filesystem::path& path, std::string_view bytes, std::string* error) {
    std::error_code ec;
    if (path.has_parent_path()) std::filesystem::create_directories(path.parent_path(), ec);
    if (ec) return Fail(error, "Cannot create profile-backup destination folder: " + ec.message());
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) return Fail(error, "Cannot create profile-backup file.");
    if (!bytes.empty()) out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    out.close();
    if (!out) return Fail(error, "Cannot finish writing profile-backup file.");
    return true;
}

bool AtomicWrite(const std::filesystem::path& destination, std::string_view bytes, std::string* error) {
#ifdef _WIN32
    const auto temp = destination.wstring() + L".tmp-" + std::to_wstring(GetCurrentProcessId()) + L"-" +
                      std::to_wstring(GetTickCount64()) + L"-" + std::to_wstring(g_sequence.fetch_add(1));
    HANDLE file = CreateFileW(temp.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return Fail(error, "Cannot create profile-backup temporary file.");
    std::size_t offset = 0;
    bool ok = true;
    while (offset < bytes.size()) {
        const DWORD chunk = static_cast<DWORD>(std::min<std::size_t>(bytes.size() - offset, 1024u * 1024u));
        DWORD written = 0;
        if (!WriteFile(file, bytes.data() + offset, chunk, &written, nullptr) || written != chunk) { ok = false; break; }
        offset += written;
    }
    if (ok) ok = FlushFileBuffers(file) != FALSE;
    if (!CloseHandle(file)) ok = false;
    if (ok) ok = MoveFileExW(temp.c_str(), destination.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != FALSE;
    if (!ok) { DeleteFileW(temp.c_str()); return Fail(error, "Cannot atomically replace profile-backup file."); }
#else
    const auto temp = destination.string() + ".tmp-" + std::to_string(getpid()) + "-" + std::to_string(g_sequence.fetch_add(1));
    const int file = open(temp.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
    if (file < 0) return Fail(error, "Cannot create profile-backup temporary file.");
    std::size_t offset = 0; bool ok = true;
    while (offset < bytes.size()) {
        const auto count = write(file, bytes.data() + offset, bytes.size() - offset);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { ok = false; break; }
        offset += static_cast<std::size_t>(count);
    }
    if (ok) ok = fsync(file) == 0;
    if (close(file) != 0) ok = false;
    if (ok) ok = rename(temp.c_str(), destination.c_str()) == 0;
    if (!ok) { unlink(temp.c_str()); return Fail(error, "Cannot atomically replace profile-backup file."); }
#endif
    return true;
}

bool CanonicalStateEntry(const SavedProfile& profile, std::string& bytes, std::string* error) {
    TempDirectory temp{TemporaryDirectory("ProfileBackupState")};
    std::error_code ec;
    std::filesystem::create_directories(temp.path, ec);
    if (ec) return Fail(error, "Cannot create profile-backup state staging folder.");
    AppState state;
    state.active_profile = profile.name;
    state.profiles = {profile};
    if (!SaveState(temp.path, state, error)) return false;
    auto content = ReadSmallFile(temp.path / "state.v1", MaxEntryBytes, error);
    if (!content) return false;
    bytes = std::move(*content);
    return true;
}

bool ValidateAndParseState(std::string_view bytes, std::string_view source_profile,
                           SavedProfile& profile, std::string* error) {
    TempDirectory input{TemporaryDirectory("ProfileBackupRead")};
    TempDirectory canonical{TemporaryDirectory("ProfileBackupCanonical")};
    std::error_code ec;
    std::filesystem::create_directories(input.path, ec);
    if (ec || !WriteBytes(input.path / "state.v1", bytes, error))
        return Fail(error, "Profile backup state could not be staged for validation.");
    bool recovered = false;
    auto state = LoadState(input.path, &recovered);
    if (recovered || state.profiles.size() != 1 || state.profiles.front().name != source_profile)
        return Fail(error, "Profile backup state is invalid or does not match its source profile.");
    std::filesystem::create_directories(canonical.path, ec);
    if (ec || !SaveState(canonical.path, state, error))
        return Fail(error, "Profile backup state could not be canonicalized.");
    auto canonical_bytes = ReadSmallFile(canonical.path / "state.v1", MaxEntryBytes, error);
    if (!canonical_bytes || *canonical_bytes != bytes)
        return Fail(error, "Profile backup state is not a canonical WebCom state record.");
    profile = state.profiles.front();
    return true;
}

bool WriteEntryExclusively(const std::filesystem::path& destination,
                           std::string_view bytes,
                           std::string* error) {
    std::error_code ec;
    if (destination.has_parent_path()) std::filesystem::create_directories(destination.parent_path(), ec);
    if (ec) return Fail(error, "Restore target folder could not be created: " + ec.message());
#ifdef _WIN32
    HANDLE file = CreateFileW(destination.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return Fail(error, "Restore target already contains profile metadata; choose a new profile name.");
    std::size_t offset = 0; bool ok = true;
    while (offset < bytes.size()) {
        const DWORD chunk = static_cast<DWORD>(std::min<std::size_t>(bytes.size() - offset, 1024u * 1024u));
        DWORD written = 0;
        if (!WriteFile(file, bytes.data() + offset, chunk, &written, nullptr) || written != chunk) { ok = false; break; }
        offset += written;
    }
    if (ok) ok = FlushFileBuffers(file) != FALSE;
    if (!CloseHandle(file)) ok = false;
    if (!ok) { DeleteFileW(destination.c_str()); return Fail(error, "Restored profile metadata could not be written completely."); }
#else
    const int file = open(destination.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
    if (file < 0) return Fail(error, "Restore target already contains profile metadata; choose a new profile name.");
    std::size_t offset = 0; bool ok = true;
    while (offset < bytes.size()) {
        const auto count = write(file, bytes.data() + offset, bytes.size() - offset);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { ok = false; break; }
        offset += static_cast<std::size_t>(count);
    }
    if (ok) ok = fsync(file) == 0;
    if (close(file) != 0) ok = false;
    if (!ok) { unlink(destination.c_str()); return Fail(error, "Restored profile metadata could not be written completely."); }
#endif
    return true;
}

} // namespace

bool ExportProfileBackup(const std::filesystem::path& root,
                         const SavedProfile& profile,
                         const std::filesystem::path& destination,
                         ProfileBackupOptions options,
                         ProfileBackupSummary* summary,
                         std::string* error) {
    if (error) error->clear();
    if (root.empty() || !root.is_absolute()) return Fail(error, "Profile backup requires an absolute WebCom data root.");
    if (!IsValidProfileName(profile.name)) return Fail(error, "Profile backup source name is invalid.");
    if (destination.empty()) return Fail(error, "Choose a profile-backup destination file.");

    std::vector<ProfileBackupEntry> entries;
    std::string state_bytes;
    if (!CanonicalStateEntry(profile, state_bytes, error)) return false;
    entries.push_back({"state", std::move(state_bytes)});
    std::uintmax_t payload = entries.front().bytes.size();

    for (const auto id : MetadataIds) {
        if (!IncludeEntry(id, options)) continue;
        const auto path = MetadataPath(root, profile.name, id);
        std::error_code ec;
        if (path.empty() || !std::filesystem::exists(path, ec) || ec) continue;
        auto bytes = ReadSmallFile(path, MaxEntryBytes, error);
        if (!bytes) return false;
        payload += bytes->size();
        if (payload > MaxArchiveBytes) return Fail(error, "Profile backup payload exceeds the 16 MiB limit.");
        entries.push_back({std::string(id), std::move(*bytes)});
    }

    const auto created_ms = static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count());
    std::string archive;
    archive.reserve(static_cast<std::size_t>(payload) + entries.size() * 96 + 256);
    archive += std::string(Header) + "\n";
    archive += "profile\t" + EscapeField(profile.name) + "\n";
    archive += "created\t" + std::to_string(created_ms) + "\n";
    for (const auto& entry : entries) {
        archive += "entry\t" + entry.id + "\t" + std::to_string(entry.bytes.size()) + "\t" + Hex8(Crc32(entry.bytes)) + "\n";
        archive.append(entry.bytes);
        archive.push_back('\n');
    }
    archive += "end\n";
    if (archive.size() > MaxArchiveBytes) return Fail(error, "Profile backup archive exceeds the 16 MiB limit.");
    std::error_code ec;
    if (destination.has_parent_path()) std::filesystem::create_directories(destination.parent_path(), ec);
    if (ec) return Fail(error, "Cannot create profile-backup destination folder: " + ec.message());
    if (!AtomicWrite(destination, archive, error)) return false;
    if (summary) *summary = {profile.name, created_ms, entries.size(), payload};
    return true;
}

bool ReadProfileBackup(const std::filesystem::path& source,
                       ProfileBackupPackage& package,
                       ProfileBackupSummary* summary,
                       std::string* error) {
    if (error) error->clear();
    std::error_code ec;
    const auto size = std::filesystem::file_size(source, ec);
    if (ec || size == 0 || size > MaxArchiveBytes)
        return Fail(error, "Profile backup is missing, empty or larger than 16 MiB.");
    std::ifstream in(source, std::ios::binary);
    if (!in) return Fail(error, "Profile backup could not be opened.");
    std::string bytes(static_cast<std::size_t>(size), '\0');
    if (!in.read(bytes.data(), static_cast<std::streamsize>(size)) || in.peek() != std::char_traits<char>::eof())
        return Fail(error, "Profile backup could not be read completely.");

    std::size_t position = 0;
    auto line = [&]() -> std::optional<std::string_view> {
        if (position > bytes.size()) return std::nullopt;
        const auto end = bytes.find('\n', position);
        if (end == std::string::npos) return std::nullopt;
        const auto row = std::string_view(bytes).substr(position, end - position);
        position = end + 1;
        return row;
    };
    const auto header = line();
    if (!header || *header != Header) return Fail(error, "Unsupported WebCom profile-backup format.");
    const auto profile_row = line();
    if (!profile_row || !profile_row->starts_with("profile\t")) return Fail(error, "Profile backup source profile is missing.");
    const auto encoded_profile = profile_row->substr(8);
    const auto source_profile = UnescapeField(encoded_profile);
    if (!IsValidProfileName(source_profile) || EscapeField(source_profile) != encoded_profile)
        return Fail(error, "Profile backup source profile name is invalid.");
    const auto created_row = line();
    if (!created_row || !created_row->starts_with("created\t")) return Fail(error, "Profile backup timestamp is missing.");
    std::uint64_t created_ms = 0;
    if (!ParseU64(created_row->substr(8), created_ms)) return Fail(error, "Profile backup timestamp is invalid.");

    std::vector<ProfileBackupEntry> entries;
    std::unordered_set<std::string> seen;
    std::uintmax_t payload = 0;
    bool ended = false;
    while (position < bytes.size()) {
        const auto row = line();
        if (!row) return Fail(error, "Profile backup entry header is incomplete.");
        if (*row == "end") { ended = true; break; }
        if (!row->starts_with("entry\t")) return Fail(error, "Profile backup contains an unknown record.");
        const auto first = row->find('\t', 6);
        const auto second = first == std::string_view::npos ? std::string_view::npos : row->find('\t', first + 1);
        if (first == std::string_view::npos || second == std::string_view::npos || row->find('\t', second + 1) != std::string_view::npos)
            return Fail(error, "Profile backup entry header is malformed.");
        const auto id = row->substr(6, first - 6);
        if (!KnownId(id) || !seen.insert(std::string(id)).second)
            return Fail(error, "Profile backup contains an unknown or duplicate entry.");
        std::uint64_t entry_size = 0;
        std::uint32_t expected_crc = 0;
        if (!ParseU64(row->substr(first + 1, second - first - 1), entry_size) || entry_size > MaxEntryBytes ||
            !ParseHex32(row->substr(second + 1), expected_crc))
            return Fail(error, "Profile backup entry size or checksum is invalid.");
        if (entry_size > bytes.size() - position) return Fail(error, "Profile backup entry is truncated.");
        std::string content = bytes.substr(position, static_cast<std::size_t>(entry_size));
        position += static_cast<std::size_t>(entry_size);
        if (position >= bytes.size() || bytes[position] != '\n') return Fail(error, "Profile backup entry terminator is missing.");
        ++position;
        if (Crc32(content) != expected_crc) return Fail(error, "Profile backup entry checksum does not match.");
        payload += entry_size;
        if (payload > MaxArchiveBytes || entries.size() >= MaxEntries)
            return Fail(error, "Profile backup contains too much data.");
        entries.push_back({std::string(id), std::move(content)});
    }
    if (!ended || position != bytes.size()) return Fail(error, "Profile backup has trailing or incomplete data.");
    const auto state = std::find_if(entries.begin(), entries.end(), [](const auto& item) { return item.id == "state"; });
    if (state == entries.end()) return Fail(error, "Profile backup is missing its profile state.");

    SavedProfile saved;
    if (!ValidateAndParseState(state->bytes, source_profile, saved, error)) return false;
    package = {source_profile, created_ms, std::move(saved), std::move(entries)};
    if (summary) *summary = {source_profile, created_ms, package.entries.size(), payload};
    return true;
}

bool RestoreProfileBackupFiles(const std::filesystem::path& root,
                               std::string_view target_profile,
                               const ProfileBackupPackage& package,
                               std::string* error) {
    if (error) error->clear();
    if (root.empty() || !root.is_absolute()) return Fail(error, "Profile restore requires an absolute WebCom data root.");
    if (!IsValidProfileName(target_profile)) return Fail(error, "Restore target profile name is invalid.");
    if (package.profile.name != package.source_profile || !IsValidProfileName(package.source_profile))
        return Fail(error, "Profile backup package identity is invalid.");

    std::vector<std::filesystem::path> created;
    for (const auto& entry : package.entries) {
        if (entry.id == "state") continue;
        const auto destination = MetadataPath(root, target_profile, entry.id);
        if (destination.empty()) {
            for (const auto& path : created) { std::error_code cleanup; std::filesystem::remove(path, cleanup); }
            return Fail(error, "Profile backup contains an unsupported metadata entry.");
        }
        if (!WriteEntryExclusively(destination, entry.bytes, error)) {
            for (const auto& path : created) { std::error_code cleanup; std::filesystem::remove(path, cleanup); }
            return false;
        }
        created.push_back(destination);
    }
    return true;
}

void RemoveProfileBackupFiles(const std::filesystem::path& root,
                              std::string_view target_profile) {
    if (root.empty() || !root.is_absolute() || !IsValidProfileName(target_profile)) return;
    for (const auto id : MetadataIds) {
        const auto path = MetadataPath(root, target_profile, id);
        std::error_code ec;
        if (!path.empty()) std::filesystem::remove(path, ec);
    }
}

} // namespace webcom
