#include "runtime_log.h"

#include <filesystem>
#include <fstream>
#include <iostream>

namespace { unsigned checks=0,failures=0; void Check(bool v,const char* l){++checks;if(!v){++failures;std::cerr<<"FAIL: "<<l<<'\n';}} }

int main(){
    using namespace webcom;
    const auto root=std::filesystem::temp_directory_path()/"webcom-runtime-log-tests";
    std::error_code ec;std::filesystem::remove_all(root,ec);std::string error;
    bool unclean=false;
    Check(BeginRuntimeSession(root,"2.0.1",&unclean,&error)&&!unclean,"first session starts clean");
    auto state=LoadRuntimeSessionState(root);
    Check(state.running&&state.version=="2.0.1"&&state.sequence==1,"runtime marker records active session");
    Check(AppendRuntimeLog(root,RuntimeLogLevel::Warning,"update.health.retry","see https://example.com/private token\tvalue",&error),"runtime event appends");
    auto text=ReadRuntimeLogBundleText(root);
    Check(text.find("update.health.retry")!=std::string::npos,"runtime bundle contains event");
    Check(text.find("https://example.com/private")==std::string::npos&&text.find("[redacted-url]")!=std::string::npos,"runtime details redact URLs");
    Check(EndRuntimeSession(root,"2.0.1",&error),"clean shutdown marker saves");
    Check(!LoadRuntimeSessionState(root).running,"clean shutdown clears running marker");
    Check(BeginRuntimeSession(root,"2.0.1",&unclean,&error)&&!unclean,"next clean session is not flagged unclean");
    // Simulate a crash by beginning another process/session without ending the current marker.
    Check(BeginRuntimeSession(root,"2.0.1",&unclean,&error)&&unclean,"unclean previous session is detected");
    Check(ReadRuntimeLogBundleText(root).find("session.previous_unclean")!=std::string::npos,"unclean start is logged");
    Check(!AppendRuntimeLog(root,RuntimeLogLevel::Info,"bad event","x",&error),"invalid event name rejected");
    // A leftover predictable .tmp file must not be opened, truncated, or
    // removed during a normal clean-shutdown session marker replacement.
    const auto legacyTemp=root/"Logs"/"session-state.v1.tmp";
    {
        std::ofstream prior(legacyTemp,std::ios::binary);
        prior << "DO NOT TOUCH";
    }
    Check(EndRuntimeSession(root,"2.0.1",&error),"session marker survives existing legacy temporary file");
    {
        std::ifstream prior(legacyTemp,std::ios::binary);
        std::string data;
        std::getline(prior,data);
        Check(data=="DO NOT TOUCH","legacy temporary file is not overwritten");
    }
    // The old delete-before-rename fallback could delete an empty directory
    // occupying the marker path and silently replace it with a regular file.
    const auto blockedRoot=root/"blocked-session";
    std::filesystem::create_directories(blockedRoot/"Logs"/"session-state.v1",ec);
    error.clear();
    Check(!BeginRuntimeSession(blockedRoot,"2.0.1",nullptr,&error),
          "session marker fails closed when destination is a directory");
    Check(std::filesystem::is_directory(blockedRoot/"Logs"/"session-state.v1"),
          "failed session marker replacement preserves destination directory");
    // An occupied previous-log directory must not be deleted during rotation.
    const auto blockedRotation=root/"blocked-rotation";
    std::filesystem::create_directories(blockedRotation/"Logs"/"runtime.previous.log",ec);
    {
        std::ofstream full(blockedRotation/"Logs"/"runtime.log",std::ios::binary);
        full << std::string(256u*1024u, 'R');
    }
    error.clear();
    Check(!AppendRuntimeLog(blockedRotation,RuntimeLogLevel::Info,"test.rotation","trigger",&error),
          "rotation fails closed when previous-log path is a directory");
    Check(std::filesystem::is_directory(blockedRotation/"Logs"/"runtime.previous.log") &&
          std::filesystem::is_regular_file(blockedRotation/"Logs"/"runtime.log"),
          "failed log rotation preserves both existing paths");
    // When the target is an ordinary old log, rotation still replaces it and
    // writes the next event to a fresh current log.
    const auto normalRotation=root/"normal-rotation";
    std::filesystem::create_directories(normalRotation/"Logs",ec);
    {
        std::ofstream previous(normalRotation/"Logs"/"runtime.previous.log",std::ios::binary);
        previous << "old previous log";
        std::ofstream full(normalRotation/"Logs"/"runtime.log",std::ios::binary);
        full << std::string(256u*1024u, 'N');
    }
    error.clear();
    Check(AppendRuntimeLog(normalRotation,RuntimeLogLevel::Info,"test.rotation","next event",&error),
          "successful rotation atomically replaces a previous log file");
    Check(std::filesystem::file_size(normalRotation/"Logs"/"runtime.previous.log",ec)==256u*1024u &&
          ReadRuntimeLogBundleText(normalRotation).find("test.rotation")!=std::string::npos,
          "successful rotation preserves full former current log and new event");
    const auto safe=SanitizeRuntimeLogDetail("file:///C:/secret.html\nhttps://example.test/a");
    Check(safe.find("file:///")==std::string::npos&&safe.find("https://")==std::string::npos,"sanitizer strips file and web URLs");
    std::filesystem::remove_all(root,ec);
    std::cout<<checks<<" checks, "<<failures<<" failures\n";return failures?1:0;
}
