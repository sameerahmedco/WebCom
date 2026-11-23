#pragma once

#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace webcom {

enum class SearchProviderKind { Google, Bing, DuckDuckGo, Brave, Custom };

struct SearchPreferences {
    SearchProviderKind provider = SearchProviderKind::Google;
    std::string custom_name;
    std::string custom_template;
};

struct SearchProviderInfo {
    SearchProviderKind kind = SearchProviderKind::Google;
    std::string id;
    std::string name;
    std::string url_template;
};

const std::vector<SearchProviderInfo>& BuiltInSearchProviders();
std::string_view SearchProviderId(SearchProviderKind kind);
std::string SearchProviderDisplayName(const SearchPreferences& preferences);
std::string SearchProviderTemplate(const SearchPreferences& preferences);
bool ValidateCustomSearchProvider(std::string_view name, std::string_view url_template,
                                  std::string* error = nullptr);
bool SetBuiltInSearchProvider(SearchPreferences& preferences, SearchProviderKind kind,
                              std::string* error = nullptr);
bool SetCustomSearchProvider(SearchPreferences& preferences, std::string name,
                             std::string url_template, std::string* error = nullptr);
std::optional<std::string> BuildSearchUrl(const SearchPreferences& preferences,
                                          std::string_view query,
                                          std::string* error = nullptr);

SearchPreferences LoadSearchPreferences(const std::filesystem::path& root,
                                        std::string_view profile);
bool SaveSearchPreferences(const std::filesystem::path& root, std::string_view profile,
                           const SearchPreferences& preferences,
                           std::string* error = nullptr);

} // namespace webcom
