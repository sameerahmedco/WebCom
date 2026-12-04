#include "linux_storage.h"
#include <QTemporaryDir>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <unistd.h>
#include <sys/stat.h>
#include <vector>

using webcom::HistoryRecord;
using webcom::linuxhost::LoadHistoryFile;
using webcom::linuxhost::SaveHistoryFile;

static bool Equal(const std::vector<HistoryRecord>& lhs,
                  const std::vector<HistoryRecord>& rhs){
    if(lhs.size()!=rhs.size())return false;
    for(std::size_t i=0;i<lhs.size();++i){
        if(lhs[i].url!=rhs[i].url||lhs[i].title!=rhs[i].title||
           lhs[i].visited_ms!=rhs[i].visited_ms)return false;
    }
    return true;
}

int main(){
    QTemporaryDir temp;
    if(!temp.isValid())return 1;
    const std::filesystem::path root(temp.path().toStdString());
    const std::vector<HistoryRecord> first={{L"https://example.org/",L"Original",123}};
    const std::vector<HistoryRecord> second={{L"https://example.org/next",L"Updated",456},
                                            {L"https://example.org/",L"Original",123}};
    if(!SaveHistoryFile(root,"Profile",first)||!Equal(LoadHistoryFile(root,"Profile"),first))return 2;
    if(!SaveHistoryFile(root,"Profile",second)||!Equal(LoadHistoryFile(root,"Profile"),second))return 3;
    // A different profile must be stored independently.
    if(!SaveHistoryFile(root,"Separate",first)||
       !Equal(LoadHistoryFile(root,"Profile"),second)||
       !Equal(LoadHistoryFile(root,"Separate"),first))return 4;
    // A non-directory output path must fail without truncating unrelated data.
    const auto blocked=root/"not-a-directory";
    {std::ofstream sentinel(blocked,std::ios::binary);sentinel<<"existing user data";}
    if(SaveHistoryFile(blocked,"Profile",first))return 5;
    std::ifstream sentinel(blocked,std::ios::binary);
    if(std::string(std::istreambuf_iterator<char>(sentinel),std::istreambuf_iterator<char>())!="existing user data")return 6;
    if(!Equal(LoadHistoryFile(root,"Profile"),second))return 7;
    // On a regular (non-root) CI account, a read-only directory must reject
    // replacement without destroying the previously committed history.
    if(::geteuid()!=0){
        if(::chmod(root.c_str(),0500)!=0)return 9;
        const bool wrote=SaveHistoryFile(root,"Profile",first);
        const int restored=::chmod(root.c_str(),0700);
        if(restored!=0||wrote||!Equal(LoadHistoryFile(root,"Profile"),second))return 10;
    }
    // No predictable .tmp file may be left behind after an atomic commit.
    for(const auto& item:std::filesystem::directory_iterator(root)){
        if(item.path().extension()==".tmp")return 8;
    }
    std::cout<<"WebCom Qt-native history storage regression passed\n";
    return 0;
}
