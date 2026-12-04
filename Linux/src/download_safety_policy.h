#pragma once
// Host-only download hygiene. The web engine must never auto-accept a
// renderer-requested file; this pure policy bounds repeated prompts.
#include <cstdint>
#include <deque>
#include <string_view>

namespace webcom::linuxhost {
constexpr std::size_t kMaxDownloadPromptsPerMinute = 5;
constexpr std::uint64_t kDownloadPromptWindowMs = 60000;
inline bool MayPromptForDownload(std::deque<std::uint64_t>& prompts,
                                 std::uint64_t now_ms) {
    while (!prompts.empty() && (now_ms < prompts.front() ||
            now_ms - prompts.front() >= kDownloadPromptWindowMs))
        prompts.pop_front();
    if (prompts.size() >= kMaxDownloadPromptsPerMinute) return false;
    prompts.push_back(now_ms);
    return true;
}
inline bool IsSafeSuggestedDownloadName(std::string_view name) noexcept {
    if (name.empty() || name.size() > 255 || name == "." || name == "..") return false;
    for (unsigned char c : name) {
        if (c < 32 || c == 127 || c == '/' || c == '\\') return false;
    }
    return true;
}
} // namespace webcom::linuxhost
