#include "search_preferences.h"

#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace {
int checks=0,failures=0;
void Check(bool value,const char* label){++checks;if(!value){++failures;std::cerr<<"FAIL: "<<label<<'\n';}}
std::filesystem::path TempRoot(){return std::filesystem::temp_directory_path()/("webcom-search-test-"+std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));}
void Write(const std::filesystem::path& path,std::string_view bytes){std::error_code ec;std::filesystem::create_directories(path.parent_path(),ec);std::ofstream out(path,std::ios::binary|std::ios::trunc);out<<bytes;}
}

int main(){
    using namespace webcom;
    const auto root=TempRoot();std::error_code ec;std::filesystem::create_directories(root,ec);
    SearchPreferences preferences;
    Check(SearchProviderDisplayName(preferences)=="Google","Google is the default provider");
    Check(SearchProviderTemplate(preferences)=="https://www.google.com/search?q={searchTerms}","Google template is fixed");
    auto google=BuildSearchUrl(preferences,"C++ & tea");
    Check(google && *google=="https://www.google.com/search?q=C%2B%2B%20%26%20tea","Google query is percent encoded");
    const auto unreserved=BuildSearchUrl(preferences,"AZaz09-_.~");
    Check(unreserved && *unreserved=="https://www.google.com/search?q=AZaz09-_.~","ASCII unreserved bytes remain literal while all other bytes are encoded");

    std::string error;
    Check(SetBuiltInSearchProvider(preferences,SearchProviderKind::DuckDuckGo,&error),"select DuckDuckGo");
    Check(SearchProviderDisplayName(preferences)=="DuckDuckGo","DuckDuckGo display name");
    auto ddg=BuildSearchUrl(preferences,"privacy browser");
    Check(ddg && *ddg=="https://duckduckgo.com/?q=privacy%20browser","DuckDuckGo query URL");
    Check(SaveSearchPreferences(root,"Work",preferences,&error),"save built-in search preference");
    const auto loaded=LoadSearchPreferences(root,"Work");
    Check(loaded.provider==SearchProviderKind::DuckDuckGo,"load built-in provider");

    Check(!ValidateCustomSearchProvider("Custom","http://search.example/?q={searchTerms}",&error),"custom provider rejects HTTP");
    Check(!ValidateCustomSearchProvider("Custom","https://search.example/?q=test",&error),"custom provider requires token");
    Check(!ValidateCustomSearchProvider("Custom","https://search.example/?q={searchTerms}&again={searchTerms}",&error),"custom provider rejects duplicate token");
    Check(!ValidateCustomSearchProvider("Custom","https://user@example.com/?q={searchTerms}",&error),"custom provider rejects credentials");
    Check(!ValidateCustomSearchProvider("Custom","https://search.example/?q={searchTerms} bad",&error),"custom provider rejects whitespace");
    Check(!ValidateCustomSearchProvider("Custom","https://{searchTerms}.example.com/",&error),"custom provider rejects token in hostname");
    Check(SetCustomSearchProvider(preferences,"My Search","https://search.example/find?term={searchTerms}&src=webcom",&error),"set valid custom provider");
    Check(SearchProviderDisplayName(preferences)=="My Search","custom provider name");
    const auto custom=BuildSearchUrl(preferences,"cafe \xE2\x98\x95");
    Check(custom && *custom=="https://search.example/find?term=cafe%20%E2%98%95&src=webcom","custom query is UTF-8 percent encoded");
    Check(SaveSearchPreferences(root,"Work",preferences,&error),"save custom provider");
    const auto loaded_custom=LoadSearchPreferences(root,"Work");
    Check(loaded_custom.provider==SearchProviderKind::Custom && loaded_custom.custom_name=="My Search","load custom provider");
    Check(loaded_custom.custom_template==preferences.custom_template,"load custom template");

    Write(root/"Search"/"broken.v1","WEBCOM_SEARCH_PREFERENCES\t1\nprovider\tcustom\nname\tBad\ntemplate\thttp%3A%2F%2Finvalid\n");
    const auto broken=LoadSearchPreferences(root,"Broken");
    Check(broken.provider==SearchProviderKind::Google,"corrupt custom provider falls back to Google");
    Check(!SaveSearchPreferences(root,"CON",preferences,&error),"invalid profile name rejected");
    Check(BuiltInSearchProviders().size()==4,"four built-in providers exposed");

    std::filesystem::remove_all(root,ec);
    std::cout<<checks<<" search preference checks, "<<failures<<" failures\n";
    return failures==0?EXIT_SUCCESS:EXIT_FAILURE;
}
