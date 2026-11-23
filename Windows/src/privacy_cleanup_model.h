#pragma once

#include <cstddef>
#include <cstdint>
#include <string_view>
#include <vector>

namespace webcom {

enum class PrivacyCleanupRange {
    LastHour,
    Last24Hours,
    Last7Days,
    Last4Weeks,
    AllTime
};

struct PrivacyCleanupSelection {
    PrivacyCleanupRange range = PrivacyCleanupRange::LastHour;
    bool history = true;
    bool cookies_site_data = true;
    bool cache = true;
    bool download_history = false;
    bool autofill = false;
    bool passwords = false;
    bool recently_closed = true;
};

struct PrivacyCleanupPreview {
    std::size_t history_entries = 0;
    std::size_t download_entries = 0;
    std::size_t recently_closed_entries = 0;
};

struct CleanupTimestampRecord {
    std::uint64_t timestamp_ms = 0;
    bool removable = true;
};

std::wstring_view PrivacyCleanupRangeLabel(PrivacyCleanupRange range);
std::uint64_t PrivacyCleanupStartMs(PrivacyCleanupRange range, std::uint64_t now_ms);
double PrivacyCleanupStartUnixSeconds(PrivacyCleanupRange range, std::uint64_t now_ms);
double PrivacyCleanupEndUnixSeconds(std::uint64_t now_ms);
bool PrivacyCleanupInRange(std::uint64_t timestamp_ms, PrivacyCleanupRange range,
                           std::uint64_t now_ms);
bool PrivacyCleanupHasSelection(const PrivacyCleanupSelection& selection);
std::size_t CountCleanupRecords(const std::vector<CleanupTimestampRecord>& records,
                                PrivacyCleanupRange range, std::uint64_t now_ms);
std::size_t RemoveCleanupRecords(std::vector<CleanupTimestampRecord>& records,
                                 PrivacyCleanupRange range, std::uint64_t now_ms);

} // namespace webcom
