#include "onboarding_model.h"
#include "atomic_file_write.h"

#include <fstream>
#include <system_error>
#include <utility>

namespace webcom {
namespace {
constexpr const char* kHeader = "WEBCOM_ONBOARDING\t1";

}

OnboardingProgress BuildOnboardingProgress(bool default_browser, std::size_t bookmark_count,
                                           std::size_t workspace_count, bool update_checks_enabled) {
    OnboardingProgress progress;
    progress.default_browser = default_browser;
    progress.bookmarks_ready = bookmark_count > 0;
    progress.workspaces_ready = workspace_count > 1;
    progress.updates_ready = update_checks_enabled;
    progress.completed = static_cast<unsigned>(progress.default_browser) +
                         static_cast<unsigned>(progress.bookmarks_ready) +
                         static_cast<unsigned>(progress.workspaces_ready) +
                         static_cast<unsigned>(progress.updates_ready);
    return progress;
}

OnboardingState LoadOnboardingState(const std::filesystem::path& root) {
    std::ifstream input(root / "onboarding.v1", std::ios::binary);
    if (!input) return {};
    std::string header, line, extra;
    if (!std::getline(input, header) || header != kHeader) return {};
    if (!std::getline(input, line)) return {};
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line != "welcome_seen\t0" && line != "welcome_seen\t1") return {};
    if (std::getline(input, extra)) {
        if (!extra.empty() && extra.back() == '\r') extra.pop_back();
        if (!extra.empty()) return {};
    }
    return {line.back() == '1'};
}

bool SaveOnboardingState(const std::filesystem::path& root, const OnboardingState& state,
                         std::string* error) {
    const auto path = root / "onboarding.v1";
    const std::string content = std::string(kHeader) + "\nwelcome_seen\t" +
                                (state.welcome_seen ? "1" : "0") + "\n";
    return AtomicWritePrivateTextFile(path, content, error, "onboarding state");
}

} // namespace webcom
