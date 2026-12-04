#include "user_export_file.h"
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <string_view>

namespace {
int checks = 0;
int failures = 0;
void Check(bool result, const char* message) {
    ++checks;
    if (!result) { ++failures; std::cerr << "FAIL: " << message << '\n'; }
}
std::string Read(const std::filesystem::path& file) {
    std::ifstream stream(file, std::ios::binary);
    return {std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>()};
}
struct TemporaryRoot {
    std::filesystem::path root;
    TemporaryRoot() {
        const auto unique = std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
        root = std::filesystem::temp_directory_path() / ("webcom-user-export-tests-" + unique);
        if (!std::filesystem::create_directory(root)) throw std::runtime_error("test temp root exists");
    }
    ~TemporaryRoot() { std::error_code ec; std::filesystem::remove_all(root, ec); }
};
}
int main() {
    try {
        TemporaryRoot temporary;
        std::string error = "previous-error";
        for (const auto* filename : {"reader.txt", "reader.html", "reader.md", "recovery.zip", "diagnostics.zip"}) {
            const auto destination = temporary.root / filename;
            Check(webcom::SaveUserExportAtomically(destination, "previous report", &error), "first export succeeds");
            Check(error.empty(), "successful export clears old errors");
            const auto legacy = std::filesystem::path(destination.string() + ".tmp");
            { std::ofstream stale(legacy); stale << "not-ours"; }
            const std::string payload("PK\x03\x04\0\xff\r\n", 8);
            Check(webcom::SaveUserExportAtomically(destination, payload, &error), "binary export replaces existing file");
            Check(Read(destination) == payload, "replacement is byte-for-byte complete");
            Check(Read(legacy) == "not-ours", "pre-existing temporary filename preserved");
            std::error_code ec;
            std::filesystem::remove(destination, ec);
            std::filesystem::create_directory(destination, ec);
            Check(!webcom::SaveUserExportAtomically(destination, "cannot replace a directory", &error),
                  "failed export cannot remove an existing directory");
            Check(std::filesystem::is_directory(destination), "failed export preserves directory");
            bool hasTemporary = false;
            for (const auto& item : std::filesystem::directory_iterator(temporary.root)) {
                if (item.path().filename().string().find(std::string(filename) + ".webcom-export-") == 0)
                    hasTemporary = true;
            }
            Check(!hasTemporary, "failed commit cleans only its own temporary file");
            std::filesystem::remove(destination, ec);
            std::filesystem::remove(legacy, ec);
        }
        const auto destination = temporary.root / "original.txt";
        Check(webcom::SaveUserExportAtomically(destination, "original", &error), "baseline document saved");
        const std::string oversized(32u * 1024u * 1024u + 1u, 'x');
        Check(!webcom::SaveUserExportAtomically(destination, oversized, &error), "oversized export rejected");
        Check(Read(destination) == "original", "size error preserves the existing document");
        Check(!webcom::SaveUserExportAtomically(temporary.root / "missing" / "x.txt", "x", &error),
              "missing destination directory rejected");
        Check(Read(destination) == "original", "invalid-path error preserves the existing document");
        Check(!webcom::SaveUserExportAtomically({}, "x", &error), "empty target rejected");
        std::cout << checks << " checks, " << failures << " failures\n";
        return failures ? 1 : 0;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: exception in export tests: " << e.what() << '\n';
        return 1;
    }
}
