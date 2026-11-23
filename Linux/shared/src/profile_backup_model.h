#pragma once

#include "storage.h"

#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

namespace webcom {

struct ProfileBackupEntry {
    std::string id;
    std::string bytes;
};

struct ProfileBackupPackage {
    std::string source_profile;
    std::uint64_t created_ms = 0;
    SavedProfile profile;
    std::vector<ProfileBackupEntry> entries;
};

struct ProfileBackupOptions {
    bool include_browsing_activity = true;
};

struct ProfileBackupSummary {
    std::string source_profile;
    std::uint64_t created_ms = 0;
    std::size_t entry_count = 0;
    std::uintmax_t payload_bytes = 0;
};

bool ExportProfileBackup(const std::filesystem::path& root,
                         const SavedProfile& profile,
                         const std::filesystem::path& destination,
                         ProfileBackupOptions options = {},
                         ProfileBackupSummary* summary = nullptr,
                         std::string* error = nullptr);

bool ReadProfileBackup(const std::filesystem::path& source,
                       ProfileBackupPackage& package,
                       ProfileBackupSummary* summary = nullptr,
                       std::string* error = nullptr);

// Restores only WebCom-owned metadata files for a NEW profile key. This never
// restores WebView2 cookies/passwords/site storage/cache, extension binaries or
// downloaded files. Callers append package.profile (renamed to target_profile)
// to AppState only after this function succeeds.
bool RestoreProfileBackupFiles(const std::filesystem::path& root,
                               std::string_view target_profile,
                               const ProfileBackupPackage& package,
                               std::string* error = nullptr);

// Best-effort cleanup used if the caller cannot commit the newly restored
// profile to state.v1 after RestoreProfileBackupFiles succeeds.
void RemoveProfileBackupFiles(const std::filesystem::path& root,
                              std::string_view target_profile);

} // namespace webcom
