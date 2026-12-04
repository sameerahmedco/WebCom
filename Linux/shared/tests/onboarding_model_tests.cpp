#include "onboarding_model.h"

#include <filesystem>
#include <fstream>
#include <iostream>

namespace {
unsigned checks=0,failures=0;
void Check(bool value,const char* label){++checks;if(!value){++failures;std::cerr<<"FAIL: "<<label<<'\n';}}
}

int main(){
    using namespace webcom;
    const auto root=std::filesystem::temp_directory_path()/"webcom-onboarding-tests";
    std::error_code ec;std::filesystem::remove_all(root,ec);
    const auto empty_progress=BuildOnboardingProgress(false,0,1,false);
    Check(empty_progress.completed==0&&empty_progress.total==4,"setup progress starts incomplete");
    const auto partial_progress=BuildOnboardingProgress(true,3,2,false);
    Check(partial_progress.completed==3&&partial_progress.default_browser&&partial_progress.bookmarks_ready&&partial_progress.workspaces_ready&&!partial_progress.updates_ready,"setup progress reflects browser bookmarks and workspaces");
    const auto full_progress=BuildOnboardingProgress(true,1,3,true);
    Check(full_progress.completed==4&&full_progress.updates_ready,"setup progress reaches complete");

    Check(!LoadOnboardingState(root).welcome_seen,"missing onboarding state defaults unseen");
    std::string error;
    Check(SaveOnboardingState(root,{true},&error),"welcome seen state saves");
    Check(LoadOnboardingState(root).welcome_seen,"welcome seen state round trips");
    Check(SaveOnboardingState(root,{false},&error),"welcome unseen state can be saved");
    Check(!LoadOnboardingState(root).welcome_seen,"welcome unseen state round trips");
    {
        std::ofstream bad(root/"onboarding.v1",std::ios::binary|std::ios::trunc);
        bad<<"WEBCOM_ONBOARDING\t99\nwelcome_seen\t1\n";
    }
    Check(!LoadOnboardingState(root).welcome_seen,"unknown onboarding schema fails closed");
    {
        std::ofstream bad(root/"onboarding.v1",std::ios::binary|std::ios::trunc);
        bad<<"WEBCOM_ONBOARDING\t1\nwelcome_seen\t2\n";
    }
    Check(!LoadOnboardingState(root).welcome_seen,"invalid onboarding flag fails closed");
    {
        std::ofstream legacy(root / "onboarding.v1.tmp", std::ios::binary);
        legacy << "sentinel";
    }
    Check(SaveOnboardingState(root,{true},&error),
          "onboarding save avoids legacy predictable temp path");
    {
        std::ifstream legacy(root / "onboarding.v1.tmp", std::ios::binary);
        std::string value;
        Check(static_cast<bool>(std::getline(legacy,value)) && value == "sentinel",
              "legacy onboarding temp is untouched");
    }
    {
        const auto blocked=root / "blocked";
        std::filesystem::create_directories(blocked / "onboarding.v1",ec);
        Check(!SaveOnboardingState(blocked,{true},&error),
              "onboarding save rejects directory as target");
        Check(std::filesystem::is_directory(blocked / "onboarding.v1"),
              "failed onboarding save preserves target directory");
    }
    std::filesystem::remove_all(root,ec);
    std::cout<<checks<<" checks, "<<failures<<" failures\n";
    return failures?1:0;
}
