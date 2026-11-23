#include "search_preferences.h"

#include "core.h"

#include <algorithm>
#include <atomic>
#include <cctype>
#include <fstream>
#include <string>
#include <system_error>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <cerrno>
#include <fcntl.h>
#include <unistd.h>
#endif

namespace webcom {
namespace {
constexpr std::string_view kHeader = "WEBCOM_SEARCH_PREFERENCES\t1\n";
constexpr std::string_view kToken = "{searchTerms}";
constexpr std::size_t kMaxBytes = 4096;
constexpr std::size_t kMaxName = 40;
constexpr std::size_t kMaxTemplate = 512;
static std::atomic<unsigned long long> g_sequence{0};

const std::vector<SearchProviderInfo> kBuiltIns{
    {SearchProviderKind::Google, "google", "Google", "https://www.google.com/search?q={searchTerms}"},
    {SearchProviderKind::Bing, "bing", "Bing", "https://www.bing.com/search?q={searchTerms}"},
    {SearchProviderKind::DuckDuckGo, "duckduckgo", "DuckDuckGo", "https://duckduckgo.com/?q={searchTerms}"},
    {SearchProviderKind::Brave, "brave", "Brave Search", "https://search.brave.com/search?q={searchTerms}"}
};

bool Fail(std::string* error, std::string message) {
    if (error) *error = std::move(message);
    return false;
}

std::string LowerAscii(std::string value) {
    for (char& c : value)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c + ('a' - 'A'));
    return value;
}

bool SafeField(std::string_view value, std::size_t maximum) {
    if (value.empty() || value.size() > maximum) return false;
    for (unsigned char c : value)
        if (c == '\t' || c == '\r' || c == '\n' || c == 0 || c == 0x7f) return false;
    return true;
}

bool SafeTemplateCharacters(std::string_view value) {
    for (unsigned char c : value)
        if (c <= 0x20 || c == 0x7f) return false;
    return true;
}

std::filesystem::path PreferenceFile(const std::filesystem::path& root, std::string_view profile) {
    if (!IsValidProfileName(profile)) return {};
    return root / "Search" / (LowerAscii(std::string(profile)) + ".v1");
}

std::optional<SearchProviderKind> KindForId(std::string_view id) {
    for (const auto& provider : kBuiltIns)
        if (provider.id == id) return provider.kind;
    if (id == "custom") return SearchProviderKind::Custom;
    return std::nullopt;
}

std::string PercentEncodeSearch(std::string_view input) {
    static constexpr char hex[] = "0123456789ABCDEF";
    std::string result;
    result.reserve(input.size() * 3);
    for (unsigned char c : input) {
        const bool unreserved = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                                (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.' || c == '~';
        if (unreserved) result.push_back(static_cast<char>(c));
        else {
            result.push_back('%');
            result.push_back(hex[(c >> 4) & 0x0f]);
            result.push_back(hex[c & 0x0f]);
        }
    }
    return result;
}

bool ValidTemplate(std::string_view url_template, std::string* error) {
    if (url_template.empty() || url_template.size() > kMaxTemplate)
        return Fail(error, "Search URL template must be 1 to 512 characters.");
    if (!url_template.starts_with("https://"))
        return Fail(error, "Custom search providers must use https://.");
    if (!SafeTemplateCharacters(url_template))
        return Fail(error, "Search URL template cannot contain spaces or control characters.");
    const auto first = url_template.find(kToken);
    if (first == std::string_view::npos || url_template.find(kToken, first + kToken.size()) != std::string_view::npos)
        return Fail(error, "Search URL template must contain {searchTerms} exactly once.");
    const auto authority_end = url_template.find_first_of("/?#", 8);
    if (authority_end == std::string_view::npos || first <= authority_end)
        return Fail(error, "{searchTerms} must appear after the search provider hostname.");
    std::string sample(url_template);
    sample.replace(first, kToken.size(), "webcom-search-test");
    const auto resolved = ResolveAddress(sample);
    if (!resolved.allowed || resolved.url != sample || !sample.starts_with("https://"))
        return Fail(error, "Search URL template is not a valid HTTPS web address.");
    return true;
}

bool AtomicWrite(const std::filesystem::path& destination, const std::string& content,
                 std::string* error) {
    std::error_code ec;
    std::filesystem::create_directories(destination.parent_path(), ec);
    if (ec) return Fail(error, "Cannot create the search preferences directory.");
#ifdef _WIN32
    const auto temporary = destination.wstring() + L".tmp-" + std::to_wstring(GetCurrentProcessId()) + L"-" +
                           std::to_wstring(GetTickCount64()) + L"-" + std::to_wstring(g_sequence.fetch_add(1));
    HANDLE file = CreateFileW(temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return Fail(error, "Cannot create the search preferences temporary file.");
    DWORD written = 0;
    bool ok = content.size() <= MAXDWORD && WriteFile(file, content.data(), static_cast<DWORD>(content.size()), &written, nullptr) &&
              written == content.size();
    if (ok) ok = FlushFileBuffers(file) != FALSE;
    if (!CloseHandle(file)) ok = false;
    if (ok) ok = MoveFileExW(temporary.c_str(), destination.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != FALSE;
    if (!ok) { DeleteFileW(temporary.c_str()); return Fail(error, "Cannot replace the search preferences file."); }
#else
    const auto temporary = destination.string() + ".tmp-" + std::to_string(getpid()) + "-" + std::to_string(g_sequence.fetch_add(1));
    const int file = open(temporary.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
    if (file < 0) return Fail(error, "Cannot create the search preferences temporary file.");
    std::size_t offset = 0; bool ok = true;
    while (offset < content.size()) {
        const auto count = write(file, content.data() + offset, content.size() - offset);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { ok = false; break; }
        offset += static_cast<std::size_t>(count);
    }
    if (ok) ok = fsync(file) == 0;
    if (close(file) != 0) ok = false;
    if (ok) ok = rename(temporary.c_str(), destination.c_str()) == 0;
    if (!ok) { unlink(temporary.c_str()); return Fail(error, "Cannot replace the search preferences file."); }
#endif
    return true;
}

} // namespace

const std::vector<SearchProviderInfo>& BuiltInSearchProviders() { return kBuiltIns; }

std::string_view SearchProviderId(SearchProviderKind kind) {
    for (const auto& provider : kBuiltIns)
        if (provider.kind == kind) return provider.id;
    return kind == SearchProviderKind::Custom ? std::string_view("custom") : std::string_view("google");
}

std::string SearchProviderDisplayName(const SearchPreferences& preferences) {
    if (preferences.provider == SearchProviderKind::Custom &&
        ValidateCustomSearchProvider(preferences.custom_name, preferences.custom_template, nullptr))
        return preferences.custom_name;
    for (const auto& provider : kBuiltIns)
        if (provider.kind == preferences.provider) return provider.name;
    return "Google";
}

std::string SearchProviderTemplate(const SearchPreferences& preferences) {
    if (preferences.provider == SearchProviderKind::Custom &&
        ValidateCustomSearchProvider(preferences.custom_name, preferences.custom_template, nullptr))
        return preferences.custom_template;
    for (const auto& provider : kBuiltIns)
        if (provider.kind == preferences.provider) return provider.url_template;
    return kBuiltIns.front().url_template;
}

bool ValidateCustomSearchProvider(std::string_view name, std::string_view url_template,
                                  std::string* error) {
    if (error) error->clear();
    if (!SafeField(name, kMaxName)) return Fail(error, "Custom search-provider name must be 1 to 40 characters.");
    if (!ValidTemplate(url_template, error)) return false;
    return true;
}

bool SetBuiltInSearchProvider(SearchPreferences& preferences, SearchProviderKind kind,
                              std::string* error) {
    if (error) error->clear();
    const auto found = std::find_if(kBuiltIns.begin(), kBuiltIns.end(), [&](const auto& item) { return item.kind == kind; });
    if (found == kBuiltIns.end()) return Fail(error, "Choose a supported built-in search provider.");
    preferences.provider = kind;
    preferences.custom_name.clear();
    preferences.custom_template.clear();
    return true;
}

bool SetCustomSearchProvider(SearchPreferences& preferences, std::string name,
                             std::string url_template, std::string* error) {
    if (!ValidateCustomSearchProvider(name, url_template, error)) return false;
    preferences.provider = SearchProviderKind::Custom;
    preferences.custom_name = std::move(name);
    preferences.custom_template = std::move(url_template);
    return true;
}

std::optional<std::string> BuildSearchUrl(const SearchPreferences& preferences,
                                          std::string_view query,
                                          std::string* error) {
    if (error) error->clear();
    const auto url_template = SearchProviderTemplate(preferences);
    if (!ValidTemplate(url_template, error)) return std::nullopt;
    const auto token = url_template.find(kToken);
    std::string url(url_template);
    url.replace(token, kToken.size(), PercentEncodeSearch(query));
    const auto resolved = ResolveAddress(url);
    if (!resolved.allowed || resolved.url != url) {
        Fail(error, "Search provider produced an invalid web address.");
        return std::nullopt;
    }
    return url;
}

SearchPreferences LoadSearchPreferences(const std::filesystem::path& root,
                                        std::string_view profile) {
    SearchPreferences result;
    const auto path = PreferenceFile(root, profile);
    if (path.empty()) return result;
    std::error_code ec;
    const auto size = std::filesystem::file_size(path, ec);
    if (ec || size == 0 || size > kMaxBytes) return result;
    std::ifstream in(path, std::ios::binary);
    if (!in) return result;
    std::string content((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    if (!content.starts_with(kHeader)) return result;
    std::string provider_id;
    std::string custom_name;
    std::string custom_template;
    std::size_t position = kHeader.size();
    while (position < content.size()) {
        const auto end = content.find('\n', position);
        const auto line = content.substr(position, end == std::string::npos ? std::string::npos : end - position);
        position = end == std::string::npos ? content.size() : end + 1;
        const auto tab = line.find('\t');
        if (tab == std::string::npos) continue;
        const auto key = line.substr(0, tab);
        const auto value = line.substr(tab + 1);
        if (key == "provider") provider_id = value;
        else if (key == "name") custom_name = UnescapeField(value);
        else if (key == "template") custom_template = UnescapeField(value);
    }
    const auto kind = KindForId(provider_id);
    if (!kind) return SearchPreferences{};
    if (*kind == SearchProviderKind::Custom) {
        if (!ValidateCustomSearchProvider(custom_name, custom_template, nullptr)) return SearchPreferences{};
        result.provider = *kind;
        result.custom_name = std::move(custom_name);
        result.custom_template = std::move(custom_template);
    } else {
        result.provider = *kind;
    }
    return result;
}

bool SaveSearchPreferences(const std::filesystem::path& root, std::string_view profile,
                           const SearchPreferences& preferences, std::string* error) {
    if (error) error->clear();
    const auto path = PreferenceFile(root, profile);
    if (path.empty()) return Fail(error, "Invalid profile name for search preferences.");
    std::string content(kHeader);
    content += "provider\t" + std::string(SearchProviderId(preferences.provider)) + "\n";
    if (preferences.provider == SearchProviderKind::Custom) {
        if (!ValidateCustomSearchProvider(preferences.custom_name, preferences.custom_template, error)) return false;
        content += "name\t" + EscapeField(preferences.custom_name) + "\n";
        content += "template\t" + EscapeField(preferences.custom_template) + "\n";
    } else {
        const auto supported = std::any_of(kBuiltIns.begin(), kBuiltIns.end(), [&](const auto& item) { return item.kind == preferences.provider; });
        if (!supported) return Fail(error, "Search provider is unsupported.");
    }
    if (content.size() > kMaxBytes) return Fail(error, "Search preferences are too large.");
    return AtomicWrite(path, content, error);
}

} // namespace webcom
