#include "profile_backup_model.h"
#include "core.h"

#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

namespace {
int checks = 0;
int failures = 0;
void Check(bool value, const char* label) {
    ++checks;
    if (!value) { ++failures; std::cerr << "FAIL: " << label << '\n'; }
}

std::filesystem::path TempRoot() {
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    return std::filesystem::temp_directory_path() / ("webcom-profile-backup-test-" + std::to_string(stamp));
}

void Write(const std::filesystem::path& path, std::string_view bytes) {
    std::error_code ec;
    std::filesystem::create_directories(path.parent_path(), ec);
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
}

std::string Read(const std::filesystem::path& path) {
    std::ifstream in(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

std::filesystem::path HashedFile(const std::filesystem::path& root, std::string_view prefix,
                                 std::string_view profile) {
    const auto hash = static_cast<unsigned long long>(std::hash<std::string>{}(std::string(profile)));
    std::ostringstream name; name << prefix << std::hex << hash << ".tsv";
    return root / name.str();
}
}

int main() {
    using namespace webcom;
    const auto root = TempRoot();
    std::error_code ec;
    std::filesystem::create_directories(root, ec);

    SavedProfile profile{"Work", {{"https://example.com/", "Example", true, false, "Research", "Main"},
                                  {"webcom:history", "History", false, false, "", "Main"}},
                         0, {{"Research", 2, false}}, true, true, {{"Main", 0}}, "Main",
                         false, false, StartupMode::Continue, {}};

    Write(root / "Bookmarks" / "work.v1", "bookmark-payload\n");
    Write(root / "BookmarkFolders" / "work.v1", "folder-payload\n");
    Write(root / "Appearance" / "work.v1", "appearance-payload\n");
    Write(root / "Sessions" / "work.v1", "sessions-payload\n");
    Write(root / "Search" / "work.v1", "WEBCOM_SEARCH_PREFERENCES\t1\nprovider\tduckduckgo\n");
    Write(HashedFile(root, "history-", "Work"), "history-payload\n");
    Write(HashedFile(root, "downloads-", "Work"), "downloads-payload\n");
    Write(root / "ExtensionSources" / "work.v1", "C:/private/source/path\n");
    Write(root / "WebView2" / "Work" / "Cookies", "secret-cookie-value\n");

    const auto backup = root / "work.webcom-backup";
    ProfileBackupSummary summary;
    std::string error;
    Check(ExportProfileBackup(root, profile, backup, {}, &summary, &error), "export profile backup");
    Check(error.empty(), "export leaves no error");
    Check(summary.source_profile == "Work", "summary preserves source profile");
    Check(summary.entry_count >= 7, "summary counts state plus existing metadata");
    Check(summary.payload_bytes > 0, "summary reports payload bytes");
    Check(std::filesystem::exists(backup), "backup file created");

    const auto archive = Read(backup);
    Check(archive.find("secret-cookie-value") == std::string::npos, "WebView2 cookie data excluded");
    Check(archive.find("C:/private/source/path") == std::string::npos, "extension source paths excluded");
    Check(archive.find("bookmark-payload") != std::string::npos, "bookmark metadata included");
    Check(archive.find("history-payload") != std::string::npos, "history metadata included");
    Check(archive.find("WEBCOM_SEARCH_PREFERENCES") != std::string::npos, "search provider preference included");

    const auto light_backup = root / "work-light.webcom-backup";
    ProfileBackupOptions light_options; light_options.include_browsing_activity = false;
    Check(ExportProfileBackup(root, profile, light_backup, light_options, nullptr, &error), "export privacy-light backup");
    const auto light_archive = Read(light_backup);
    Check(light_archive.find("history-payload") == std::string::npos, "privacy-light backup excludes history");
    Check(light_archive.find("downloads-payload") == std::string::npos, "privacy-light backup excludes download history");
    Check(light_archive.find("bookmark-payload") != std::string::npos, "privacy-light backup retains bookmarks");

    ProfileBackupPackage package;
    ProfileBackupSummary inspected;
    Check(ReadProfileBackup(backup, package, &inspected, &error), "read exported backup");
    Check(package.source_profile == "Work", "package source profile parsed");
    Check(package.profile.name == "Work", "saved profile state parsed");
    Check(package.profile.tabs.size() == 2 && package.profile.tabs.front().pinned,
          "saved tabs and pinned state preserved");
    Check(package.profile.groups.size() == 1 && package.profile.groups.front().name == "Research",
          "tab groups preserved");
    Check(inspected.entry_count == package.entries.size(), "inspection count matches package");

    Check(RestoreProfileBackupFiles(root, "Restored", package, &error), "restore metadata into new profile key");
    Check(Read(root / "Bookmarks" / "restored.v1") == "bookmark-payload\n", "bookmarks restored under target key");
    Check(Read(root / "Sessions" / "restored.v1") == "sessions-payload\n", "sessions restored under target key");
    Check(Read(root / "Search" / "restored.v1").find("duckduckgo") != std::string::npos, "search preference restored under target key");
    Check(Read(HashedFile(root, "history-", "Restored")) == "history-payload\n", "history restored to target hash path");
    Check(Read(HashedFile(root, "downloads-", "Restored")) == "downloads-payload\n", "download history restored to target hash path");
    Check(!std::filesystem::exists(root / "ExtensionSources" / "restored.v1"), "extension source metadata not restored");
    Check(!RestoreProfileBackupFiles(root, "Restored", package, &error), "restore refuses to overwrite existing profile metadata");

    RemoveProfileBackupFiles(root, "Restored");
    Check(!std::filesystem::exists(root / "Bookmarks" / "restored.v1"), "cleanup removes restored bookmark metadata");
    Check(!std::filesystem::exists(root / "Search" / "restored.v1"), "cleanup removes restored search preference");
    Check(!std::filesystem::exists(HashedFile(root, "history-", "Restored")), "cleanup removes restored history metadata");

    auto corrupted = archive;
    const auto payload = corrupted.find("bookmark-payload");
    Check(payload != std::string::npos, "corruption test located payload");
    if (payload != std::string::npos) corrupted[payload] = corrupted[payload] == 'b' ? 'B' : 'b';
    const auto corrupted_path = root / "corrupted.webcom-backup";
    Write(corrupted_path, corrupted);
    ProfileBackupPackage bad;
    Check(!ReadProfileBackup(corrupted_path, bad, nullptr, &error), "entry checksum rejects corrupted backup");

    auto trailing = archive + "junk";
    const auto trailing_path = root / "trailing.webcom-backup";
    Write(trailing_path, trailing);
    Check(!ReadProfileBackup(trailing_path, bad, nullptr, &error), "trailing data rejected");

    Check(!RestoreProfileBackupFiles(root, "CON", package, &error), "invalid Windows profile name rejected");

    std::filesystem::remove_all(root, ec);
    std::cout << checks << " profile backup checks, " << failures << " failures\n";
    return failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
