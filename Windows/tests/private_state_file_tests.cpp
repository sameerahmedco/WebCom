#include "atomic_file_write.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

namespace {
unsigned checks = 0;
unsigned failures = 0;
void Check(bool ok, const char* message) {
    ++checks;
    if (!ok) { ++failures; std::cerr << "FAIL: " << message << '\n'; }
}
std::string Read(const std::filesystem::path& file) {
    std::ifstream stream(file, std::ios::binary);
    return {std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>()};
}
} // namespace

int main() {
    using webcom::AtomicWritePrivateTextFile;
    const auto root = std::filesystem::temp_directory_path() / "webcom-private-state-file-tests";
    std::error_code ec;
    std::filesystem::remove_all(root, ec);
    std::filesystem::create_directories(root, ec);
    std::string error;
    for (const auto* filename : {"history-profile.tsv", "downloads-profile.tsv", "network-rules.json", "site-config.js"}) {
        const auto target = root / filename;
        Check(AtomicWritePrivateTextFile(target, "previous-state\n", &error, "profile data"), "initial state saved");
        const auto legacy_temp = std::filesystem::path(target.string() + ".tmp");
        { std::ofstream stale(legacy_temp, std::ios::binary); stale << "not-owned"; }
        Check(AtomicWritePrivateTextFile(target, "replacement-state\n", &error, "profile data"), "existing state replaced");
        Check(Read(target) == "replacement-state\n", "replacement has complete contents");
        Check(Read(legacy_temp) == "not-owned", "legacy temporary file untouched");

        std::filesystem::remove(target, ec);
        std::filesystem::create_directory(target, ec);
        Check(!AtomicWritePrivateTextFile(target, "must-not-replace-directory", &error, "profile data"),
              "unwritable destination fails without destructive fallback");
        Check(std::filesystem::is_directory(target), "directory remains after failed commit");
        std::size_t leftovers = 0;
        for (const auto& entry : std::filesystem::directory_iterator(root)) {
            if (entry.path().filename().string().starts_with(std::string(filename) + ".tmp-")) ++leftovers;
        }
        Check(leftovers == 0, "failed write cleans owned temporary only");
        std::filesystem::remove_all(target, ec);
        std::filesystem::remove(legacy_temp, ec);
    }
    const auto oversized = std::string(1024 * 1024 + 1, 'x');
    const auto oversize_target = root / "oversized-state";
    Check(!AtomicWritePrivateTextFile(oversize_target, oversized, &error, "profile data"),
          "oversize state fails closed");
    Check(!std::filesystem::exists(oversize_target), "oversize failure does not create a partial state");
    std::filesystem::remove_all(root, ec);
    std::cout << checks << " checks, " << failures << " failures\n";
    return failures ? 1 : 0;
}
