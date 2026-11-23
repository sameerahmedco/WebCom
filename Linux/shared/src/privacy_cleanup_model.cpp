#include "privacy_cleanup_model.h"

#include <algorithm>
#include <limits>

namespace webcom {
namespace {
constexpr std::uint64_t kHourMs = 60ull * 60ull * 1000ull;
constexpr std::uint64_t kDayMs = 24ull * kHourMs;

std::uint64_t WindowMs(PrivacyCleanupRange range) {
    switch (range) {
    case PrivacyCleanupRange::LastHour: return kHourMs;
    case PrivacyCleanupRange::Last24Hours: return kDayMs;
    case PrivacyCleanupRange::Last7Days: return 7ull * kDayMs;
    case PrivacyCleanupRange::Last4Weeks: return 28ull * kDayMs;
    case PrivacyCleanupRange::AllTime: return std::numeric_limits<std::uint64_t>::max();
    }
    return kHourMs;
}
}

std::wstring_view PrivacyCleanupRangeLabel(PrivacyCleanupRange range) {
    switch (range) {
    case PrivacyCleanupRange::LastHour: return L"Last hour";
    case PrivacyCleanupRange::Last24Hours: return L"Last 24 hours";
    case PrivacyCleanupRange::Last7Days: return L"Last 7 days";
    case PrivacyCleanupRange::Last4Weeks: return L"Last 4 weeks";
    case PrivacyCleanupRange::AllTime: return L"All time";
    }
    return L"Last hour";
}

std::uint64_t PrivacyCleanupStartMs(PrivacyCleanupRange range, std::uint64_t now_ms) {
    if (range == PrivacyCleanupRange::AllTime) return 0;
    const auto window = WindowMs(range);
    return now_ms > window ? now_ms - window : 0;
}

double PrivacyCleanupStartUnixSeconds(PrivacyCleanupRange range, std::uint64_t now_ms) {
    return static_cast<double>(PrivacyCleanupStartMs(range, now_ms)) / 1000.0;
}

double PrivacyCleanupEndUnixSeconds(std::uint64_t now_ms) {
    // WebView2's end timestamp is exclusive. Add one millisecond so data stamped
    // at the host's captured "now" value remains within the requested window.
    return static_cast<double>(now_ms + 1ull) / 1000.0;
}

bool PrivacyCleanupInRange(std::uint64_t timestamp_ms, PrivacyCleanupRange range,
                           std::uint64_t now_ms) {
    if (range == PrivacyCleanupRange::AllTime) return true;
    return timestamp_ms >= PrivacyCleanupStartMs(range, now_ms) && timestamp_ms <= now_ms;
}

bool PrivacyCleanupHasSelection(const PrivacyCleanupSelection& selection) {
    return selection.history || selection.cookies_site_data || selection.cache ||
           selection.download_history || selection.autofill || selection.passwords ||
           selection.recently_closed;
}

std::size_t CountCleanupRecords(const std::vector<CleanupTimestampRecord>& records,
                                PrivacyCleanupRange range, std::uint64_t now_ms) {
    return static_cast<std::size_t>(std::count_if(records.begin(), records.end(), [&](const auto& item) {
        return item.removable && PrivacyCleanupInRange(item.timestamp_ms, range, now_ms);
    }));
}

std::size_t RemoveCleanupRecords(std::vector<CleanupTimestampRecord>& records,
                                 PrivacyCleanupRange range, std::uint64_t now_ms) {
    const auto before = records.size();
    std::erase_if(records, [&](const auto& item) {
        return item.removable && PrivacyCleanupInRange(item.timestamp_ms, range, now_ms);
    });
    return before - records.size();
}

} // namespace webcom
