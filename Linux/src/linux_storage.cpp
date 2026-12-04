#include "linux_storage.h"
#include "core.h"
#include <QStandardPaths>
#include <QDir>
#include <QSaveFile>
#include <fstream>
#include <sstream>
#include <system_error>
#include <functional>
namespace webcom::linuxhost {
std::string LowerProfileKey(std::string value){for(char& c:value)if(c>='A'&&c<='Z')c=static_cast<char>(c+('a'-'A'));return value;}
std::filesystem::path DataRoot(){
    const auto q=QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
    QDir().mkpath(q);
    return std::filesystem::path(q.toStdString());
}
static std::filesystem::path HistoryPath(const std::filesystem::path& root,const std::string& profile){
    const auto hash=static_cast<unsigned long long>(std::hash<std::string>{}(profile));std::ostringstream n;n<<"history-"<<std::hex<<hash<<".tsv";return root/n.str();
}
std::vector<HistoryRecord> LoadHistoryFile(const std::filesystem::path& root,const std::string& profile){
    std::vector<HistoryRecord> out;std::ifstream in(HistoryPath(root,profile),std::ios::binary);std::string line;
    while(out.size()<500&&std::getline(in,line)){
        const auto a=line.find('\t');const auto b=a==std::string::npos?std::string::npos:line.find('\t',a+1);if(a==std::string::npos||b==std::string::npos)continue;
        std::uint64_t when=0;try{when=std::stoull(line.substr(0,a));}catch(...){continue;}
        const auto url=UnescapeField(std::string_view(line).substr(a+1,b-a-1));const auto title=UnescapeField(std::string_view(line).substr(b+1));
        const auto validated=ResolveAddress(url);if(!validated.allowed||validated.url!=url||(!url.starts_with("https://")&&!url.starts_with("http://")))continue;
        out.push_back({std::wstring(url.begin(),url.end()),std::wstring(title.begin(),title.end()),when});
    }
    return out;
}
bool SaveHistoryFile(const std::filesystem::path& root,const std::string& profile,const std::vector<HistoryRecord>& entries){
    std::error_code ec;
    std::filesystem::create_directories(root,ec);
    if(ec)return false;
    // QSaveFile creates a unique same-directory temporary file and atomically
    // commits it only after every write succeeds. Never remove the old history
    // to work around a failed rename: it must survive failed disk writes.
    const auto path=HistoryPath(root,profile);
    QSaveFile out(QString::fromStdString(path.string()));
    out.setDirectWriteFallback(false);
    if(!out.open(QIODevice::WriteOnly))return false;
    for(const auto& item:entries){
        std::string u(item.url.begin(),item.url.end()),t(item.title.begin(),item.title.end());
        const std::string line=std::to_string(item.visited_ms)+'\t'+EscapeField(u)+'\t'+EscapeField(t)+'\n';
        if(out.write(line.data(),static_cast<qint64>(line.size()))!=static_cast<qint64>(line.size())){
            out.cancelWriting();
            return false;
        }
    }
    return out.commit();
}
}
