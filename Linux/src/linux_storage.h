#pragma once
#include "history_model.h"
#include <filesystem>
#include <string>
#include <vector>
namespace webcom::linuxhost {
std::filesystem::path DataRoot();
std::vector<HistoryRecord> LoadHistoryFile(const std::filesystem::path& root, const std::string& profile);
bool SaveHistoryFile(const std::filesystem::path& root, const std::string& profile, const std::vector<HistoryRecord>& entries);
std::string LowerProfileKey(std::string value);
}
